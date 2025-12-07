# Modulos/usuarios.py
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, current_app
from database.conexion import obtener_conexion
from werkzeug.security import generate_password_hash, check_password_hash
import oracledb

usuarios_bp = Blueprint('usuarios', __name__, template_folder='../templates/usuarios')


def _solo_clientes():
    """Comprueba rol de sesión válido para clientes."""
    rol = session.get('rol')
    return rol in ('regular', 'preferente', 'discapacitado')


def _obtener_cliente_db(id_cliente):
    """Helper: devuelve un dict con los datos del cliente desde la BD o None."""
    if not id_cliente:
        return None
    conexion = obtener_conexion()
    if not conexion:
        return None
    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute("""
            SELECT id_cliente, nombre, correo_electronico, telefono, placa_vehiculo, tipo_vehiculo, tipo_cliente, fecha_registro
            FROM clientes
            WHERE id_cliente = :id
        """, {'id': id_cliente})
        row = cursor.fetchone()
        if not row:
            return None
        cliente = {
            'id_cliente': row[0],
            'nombre': row[1],
            'correo_electronico': row[2],
            'telefono': row[3] or '',
            'placa_vehiculo': row[4] or '',
            'tipo_vehiculo': row[5] or 'auto',
            'tipo_cliente': row[6] or 'regular',
            'fecha_registro': row[7].strftime('%d/%m/%Y') if row[7] else ''
        }
        return cliente
    except oracledb.Error as e:
        current_app.logger.error(f"[USUARIOS] Error consultando cliente (helper): {e}")
        return None
    finally:
        try:
            if cursor:
                cursor.close()
            conexion.close()
        except Exception:
            pass


def _sincronizar_sesion_desde_cliente(cliente):
    """Helper: actualiza valores relevantes en session tras cambios.
       NO toca session['rol'] (importante para mantener el tipo de cliente).
    """
    if not cliente:
        return
    session['nombre'] = cliente.get('nombre') or session.get('nombre')
    # opcional: mantener tipo_vehiculo/placa en session si las plantillas las usan
    session['tipo_vehiculo'] = cliente.get('tipo_vehiculo') or session.get('tipo_vehiculo')
    session['placa_vehiculo'] = cliente.get('placa_vehiculo') or session.get('placa_vehiculo')


@usuarios_bp.route('/perfil', methods=['GET'])
def perfil():
    """Muestra la página de datos personales del cliente."""
    if not _solo_clientes():
        flash('Acceso denegado. Inicia sesión como cliente.', 'danger')
        return redirect(url_for('auth.inicio'))

    id_cliente = session.get('id_cliente')
    if not id_cliente:
        flash('Sesión inválida. Inicia sesión de nuevo.', 'danger')
        return redirect(url_for('auth.inicio'))

    cliente = _obtener_cliente_db(id_cliente)
    if cliente is None:
        flash('Error al cargar datos del usuario.', 'danger')
        # mostramos plantilla con cliente None para que no rompa
        return render_template('usuarios/perfil.html', cliente=None)

    # Si necesitas plantilla distinta para preferentes, podrías devolver otra aquí:
    # if session.get('rol') == 'preferente': return render_template('usuarios/perfil_preferente.html', cliente=cliente)

    return render_template('usuarios/perfil.html', cliente=cliente)


@usuarios_bp.route('/perfil/actualizar', methods=['POST'])
def actualizar_datos():
    """
    Actualiza datos personales del cliente (nombre, telefono, placa, tipo_vehiculo).
    NO se modifica tipo_cliente para evitar 'romper' roles.
    """
    if not _solo_clientes():
        flash('Acceso denegado. Inicia sesión como cliente.', 'danger')
        return redirect(url_for('auth.inicio'))

    id_cliente = session.get('id_cliente')
    if not id_cliente:
        flash('Sesión inválida. Inicia sesión de nuevo.', 'danger')
        return redirect(url_for('auth.inicio'))

    nombre = request.form.get('nombre', '').strip()
    telefono = request.form.get('telefono', '').strip()
    placa = request.form.get('placa', '').strip()
    tipo_vehiculo = request.form.get('tipo_vehiculo') or 'auto'
    next_url = request.form.get('next')  # opción para redirección desde formularios embedded

    if not nombre:
        flash('El nombre es obligatorio.', 'danger')
        return redirect(url_for('usuarios.perfil'))

    if tipo_vehiculo not in ('auto', 'moto', 'camion_carga'):
        flash('Tipo de vehículo no válido.', 'danger')
        return redirect(url_for('usuarios.perfil'))

    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión.', 'danger')
        return redirect(url_for('usuarios.perfil'))

    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute("""
            UPDATE clientes
            SET nombre = :nombre,
                telefono = :telefono,
                placa_vehiculo = :placa,
                tipo_vehiculo = :tipo
            WHERE id_cliente = :id
        """, {
            'nombre': nombre,
            'telefono': telefono or None,
            'placa': placa or None,
            'tipo': tipo_vehiculo,
            'id': id_cliente
        })
        conexion.commit()

        # sincronizar sesión con los nuevos valores (sin cambiar role)
        cliente_actualizado = _obtener_cliente_db(id_cliente)
        if cliente_actualizado:
            _sincronizar_sesion_desde_cliente(cliente_actualizado)

        flash('Datos personales actualizados correctamente.', 'success')

    except oracledb.Error as e:
        conexion.rollback()
        current_app.logger.error(f"[USUARIOS] Error actualizando cliente: {e}")
        flash('Error al actualizar datos. Intenta de nuevo.', 'danger')
    finally:
        try:
            if cursor:
                cursor.close()
            conexion.close()
        except Exception:
            pass

    # Redirección inteligente:
    if next_url:
        return redirect(next_url)
    rol = session.get('rol')
    if rol == 'preferente':
        return redirect(url_for('dashboards.dashboard_preferente'))
    return redirect(url_for('usuarios.perfil'))


@usuarios_bp.route('/perfil/actualizar_ajax', methods=['POST'])
def actualizar_datos_ajax():
    """
    Endpoint pensado para llamadas AJAX desde dashboard preferente.
    Devuelve JSON con success:true/false y no rompe roles.
    """
    if not _solo_clientes():
        return jsonify({'success': False, 'message': 'Acceso denegado'}), 403

    id_cliente = session.get('id_cliente')
    if not id_cliente:
        return jsonify({'success': False, 'message': 'Sesión inválida'}), 401

    data = request.get_json() or {}
    nombre = (data.get('nombre') or '').strip()
    telefono = (data.get('telefono') or '').strip()
    placa = (data.get('placa') or '').strip()
    tipo_vehiculo = data.get('tipo_vehiculo') or 'auto'

    if not nombre:
        return jsonify({'success': False, 'message': 'El nombre es obligatorio'}), 400

    if tipo_vehiculo not in ('auto', 'moto', 'camion_carga'):
        return jsonify({'success': False, 'message': 'Tipo de vehículo no válido'}), 400

    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión'}), 500

    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute("""
            UPDATE clientes
            SET nombre = :nombre,
                telefono = :telefono,
                placa_vehiculo = :placa,
                tipo_vehiculo = :tipo
            WHERE id_cliente = :id
        """, {
            'nombre': nombre,
            'telefono': telefono or None,
            'placa': placa or None,
            'tipo': tipo_vehiculo,
            'id': id_cliente
        })
        conexion.commit()

        # actualizar sesión
        cliente_actualizado = _obtener_cliente_db(id_cliente)
        if cliente_actualizado:
            _sincronizar_sesion_desde_cliente(cliente_actualizado)

        return jsonify({'success': True, 'cliente': cliente_actualizado}), 200
    except oracledb.Error as e:
        conexion.rollback()
        current_app.logger.error(f"[USUARIOS] Error actualizando cliente (AJAX): {e}")
        return jsonify({'success': False, 'message': 'Error al actualizar datos'}), 500
    finally:
        try:
            if cursor:
                cursor.close()
            conexion.close()
        except Exception:
            pass


@usuarios_bp.route('/perfil/cambiar_contrasena', methods=['POST'])
def cambiar_contrasena():
    """Permite al usuario cambiar su propia contraseña (verifica contraseña actual)."""
    if not _solo_clientes():
        flash('Acceso denegado. Inicia sesión como cliente.', 'danger')
        return redirect(url_for('auth.inicio'))

    id_cliente = session.get('id_cliente')
    if not id_cliente:
        flash('Sesión inválida. Inicia sesión de nuevo.', 'danger')
        return redirect(url_for('auth.inicio'))

    actual = request.form.get('actual', '')
    nueva = request.form.get('nueva', '')
    confirmar = request.form.get('confirmar', '')
    next_url = request.form.get('next')  # opcional, si viene desde dashboard preferente

    if not all([actual, nueva, confirmar]):
        flash('Todos los campos son obligatorios para cambiar la contraseña.', 'danger')
        return redirect(url_for('usuarios.perfil'))

    if nueva != confirmar:
        flash('La nueva contraseña y la confirmación no coinciden.', 'danger')
        return redirect(url_for('usuarios.perfil'))

    if len(nueva) < 6:
        flash('La contraseña nueva debe tener al menos 6 caracteres.', 'danger')
        return redirect(url_for('usuarios.perfil'))

    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión.', 'danger')
        return redirect(url_for('usuarios.perfil'))

    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute("SELECT contrasena FROM clientes WHERE id_cliente = :id", {'id': id_cliente})
        row = cursor.fetchone()
        if not row:
            flash('Usuario no encontrado.', 'danger')
            return redirect(url_for('auth.inicio'))

        hash_actual = row[0]
        if not hash_actual or not check_password_hash(hash_actual, actual):
            flash('Contraseña actual incorrecta.', 'danger')
            return redirect(url_for('usuarios.perfil'))

        nuevo_hash = generate_password_hash(nueva)
        cursor.execute("UPDATE clientes SET contrasena = :hash WHERE id_cliente = :id", {'hash': nuevo_hash, 'id': id_cliente})
        conexion.commit()

        # Opcional: re-sincronizar sesión con datos del usuario (nombre, etc) por si cambiaron en paralelo
        cliente_actualizado = _obtener_cliente_db(id_cliente)
        if cliente_actualizado:
            _sincronizar_sesion_desde_cliente(cliente_actualizado)

        flash('Contraseña actualizada correctamente.', 'success')
    except oracledb.Error as e:
        conexion.rollback()
        current_app.logger.error(f"[USUARIOS] Error cambiando contraseña: {e}")
        flash('Error al cambiar la contraseña. Intenta de nuevo.', 'danger')
    finally:
        try:
            if cursor:
                cursor.close()
            conexion.close()
        except Exception:
            pass

    # Redirección segura:
    if next_url:
        return redirect(next_url)
    rol = session.get('rol')
    if rol == 'preferente':
        return redirect(url_for('dashboards.dashboard_preferente'))
    return redirect(url_for('usuarios.perfil'))


@usuarios_bp.route('/api/mi_datos', methods=['GET'])
def api_mis_datos():
    """Devuelve en JSON los datos del usuario autenticado (útil para llamadas AJAX)."""
    if not _solo_clientes():
        return jsonify({'success': False, 'message': 'Acceso denegado'}), 403

    id_cliente = session.get('id_cliente')
    if not id_cliente:
        return jsonify({'success': False, 'message': 'Sesión inválida'}), 401

    cliente = _obtener_cliente_db(id_cliente)
    if not cliente:
        return jsonify({'success': False, 'message': 'Usuario no encontrado o error de BD'}), 404

    cliente_json = {
        'id_cliente': cliente['id_cliente'],
        'nombre': cliente['nombre'],
        'correo': cliente['correo_electronico'],
        'telefono': cliente['telefono'],
        'placa': cliente['placa_vehiculo'],
        'tipo_vehiculo': cliente['tipo_vehiculo'],
        'tipo_cliente': cliente['tipo_cliente']
    }
    return jsonify({'success': True, 'cliente': cliente_json}), 200

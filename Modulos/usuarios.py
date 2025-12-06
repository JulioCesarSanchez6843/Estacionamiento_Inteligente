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

    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos.', 'danger')
        return render_template('usuarios/perfil.html', cliente=None)

    cursor = conexion.cursor()
    try:
        cursor.execute("""
            SELECT id_cliente, nombre, correo_electronico, telefono, placa_vehiculo, tipo_vehiculo, tipo_cliente, fecha_registro
            FROM clientes
            WHERE id_cliente = :id
        """, {'id': id_cliente})
        row = cursor.fetchone()
        if not row:
            flash('Usuario no encontrado.', 'danger')
            return redirect(url_for('auth.inicio'))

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

        return render_template('usuarios/perfil.html', cliente=cliente)

    except oracledb.Error as e:
        current_app.logger.error(f"[USUARIOS] Error consultando cliente: {e}")
        flash('Error al cargar datos del usuario.', 'danger')
        return render_template('usuarios/perfil.html', cliente=None)
    finally:
        try:
            cursor.close()
            conexion.close()
        except Exception:
            pass


@usuarios_bp.route('/perfil/actualizar', methods=['POST'])
def actualizar_datos():
    """Actualiza datos personales del cliente (nombre, telefono, placa, tipo_vehiculo)."""
    if not _solo_clientes():
        return redirect(url_for('auth.inicio'))

    id_cliente = session.get('id_cliente')
    if not id_cliente:
        flash('Sesión inválida.', 'danger')
        return redirect(url_for('auth.inicio'))

    nombre = request.form.get('nombre', '').strip()
    telefono = request.form.get('telefono', '').strip()
    placa = request.form.get('placa', '').strip()
    tipo_vehiculo = request.form.get('tipo_vehiculo') or 'auto'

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

    cursor = conexion.cursor()
    try:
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

        # actualizar nombre de sesión
        session['nombre'] = nombre

        flash('Datos personales actualizados correctamente.', 'success')
    except oracledb.Error as e:
        conexion.rollback()
        current_app.logger.error(f"[USUARIOS] Error actualizando cliente: {e}")
        flash('Error al actualizar datos. Intenta de nuevo.', 'danger')
    finally:
        try:
            cursor.close()
            conexion.close()
        except Exception:
            pass

    return redirect(url_for('usuarios.perfil'))


@usuarios_bp.route('/perfil/cambiar_contrasena', methods=['POST'])
def cambiar_contrasena():
    """Permite al usuario cambiar su propia contraseña (verifica contraseña actual)."""
    if not _solo_clientes():
        return redirect(url_for('auth.inicio'))

    id_cliente = session.get('id_cliente')
    if not id_cliente:
        flash('Sesión inválida.', 'danger')
        return redirect(url_for('auth.inicio'))

    actual = request.form.get('actual', '')
    nueva = request.form.get('nueva', '')
    confirmar = request.form.get('confirmar', '')

    if not all([actual, nueva, confirmar]):
        flash('Todos los campos son obligatorios para cambiar la contraseña.', 'danger')
        return redirect(url_for('usuarios.perfil'))

    if nueva != confirmar:
        flash('La nueva contraseña y la confirmación no coinciden.', 'danger')
        return redirect(url_for('usuarios.perfil'))

    # mínima verificación de fortaleza (puedes ajustar)
    if len(nueva) < 6:
        flash('La contraseña nueva debe tener al menos 6 caracteres.', 'danger')
        return redirect(url_for('usuarios.perfil'))

    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión.', 'danger')
        return redirect(url_for('usuarios.perfil'))

    cursor = conexion.cursor()
    try:
        # obtener hash actual
        cursor.execute("SELECT contrasena FROM clientes WHERE id_cliente = :id", {'id': id_cliente})
        row = cursor.fetchone()
        if not row:
            flash('Usuario no encontrado.', 'danger')
            return redirect(url_for('auth.inicio'))

        hash_actual = row[0]
        if not hash_actual or not check_password_hash(hash_actual, actual):
            flash('Contraseña actual incorrecta.', 'danger')
            return redirect(url_for('usuarios.perfil'))

        # actualizar contraseña
        nuevo_hash = generate_password_hash(nueva)
        cursor.execute("UPDATE clientes SET contrasena = :hash WHERE id_cliente = :id", {'hash': nuevo_hash, 'id': id_cliente})
        conexion.commit()
        flash('Contraseña actualizada correctamente.', 'success')
    except oracledb.Error as e:
        conexion.rollback()
        current_app.logger.error(f"[USUARIOS] Error cambiando contraseña: {e}")
        flash('Error al cambiar la contraseña. Intenta de nuevo.', 'danger')
    finally:
        try:
            cursor.close()
            conexion.close()
        except Exception:
            pass

    return redirect(url_for('usuarios.perfil'))


@usuarios_bp.route('/api/mi_datos', methods=['GET'])
def api_mis_datos():
    """Devuelve en JSON los datos del usuario autenticado (útil para llamadas AJAX)."""
    if not _solo_clientes():
        return jsonify({'success': False, 'message': 'Acceso denegado'}), 403

    id_cliente = session.get('id_cliente')
    if not id_cliente:
        return jsonify({'success': False, 'message': 'Sesión inválida'}), 401

    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión'}), 500

    cursor = conexion.cursor()
    try:
        cursor.execute("""
            SELECT id_cliente, nombre, correo_electronico, telefono, placa_vehiculo, tipo_vehiculo, tipo_cliente
            FROM clientes
            WHERE id_cliente = :id
        """, {'id': id_cliente})
        row = cursor.fetchone()
        if not row:
            return jsonify({'success': False, 'message': 'Usuario no encontrado'}), 404

        cliente = {
            'id_cliente': row[0],
            'nombre': row[1],
            'correo': row[2],
            'telefono': row[3],
            'placa': row[4],
            'tipo_vehiculo': row[5],
            'tipo_cliente': row[6]
        }
        return jsonify({'success': True, 'cliente': cliente})
    except oracledb.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        try:
            cursor.close()
            conexion.close()
        except Exception:
            pass

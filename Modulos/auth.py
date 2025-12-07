# Modulos/auth.py
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app
from database.conexion import obtener_conexion
from werkzeug.security import generate_password_hash, check_password_hash
from utils.email_utils import enviar_correo_invitado, get_serializer
from utils.helpers import obtener_id_cliente_sesion
from utils.config import Config
from itsdangerous import SignatureExpired, BadTimeSignature
import oracledb
import secrets
import re
from datetime import datetime

auth_bp = Blueprint('auth', __name__)

def _safe_close(cursor, conexion):
    """Cerrar cursor y conexion cuando existan (seguro)."""
    try:
        if cursor:
            try:
                cursor.close()
            except Exception:
                current_app.logger.debug("No se pudo cerrar el cursor", exc_info=True)
    finally:
        try:
            if conexion:
                conexion.close()
        except Exception:
            current_app.logger.debug("No se pudo cerrar la conexion", exc_info=True)


@auth_bp.route('/')
def inicio():
    return render_template('inicio_sesion.html')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        correo = request.form.get('usuario', '').strip()  # correo o usuario (esperamos correo)
        contrasena = request.form.get('contraseña', '')

        if not correo or not contrasena:
            return render_template('inicio_sesion.html', error='Introduce correo y contraseña.')

        conexion = obtener_conexion()
        cursor = None
        if not conexion:
            return render_template('inicio_sesion.html', error='Error de conexión con la base de datos')

        try:
            cursor = conexion.cursor()
            # 1) Intentamos autenticar como administrador (si existe tabla administradores)
            try:
                cursor.execute("""
                    SELECT id_administrador, nombre, usuario, password_hash
                    FROM administradores 
                    WHERE correo_electronico = :correo AND activo = 'S'
                """, {'correo': correo})
                fila_admin = cursor.fetchone()
            except oracledb.DatabaseError:
                # Si la consulta falla (columna/tabla diferente), no interrumpimos el flujo cliente
                fila_admin = None
                current_app.logger.debug("Consulta administradores falló o columnas distintas", exc_info=True)

            if fila_admin:
                hash_admin = fila_admin[3] if len(fila_admin) > 3 else None
                if hash_admin and check_password_hash(hash_admin, contrasena):
                    # Login administrador OK
                    session.clear()
                    session['rol'] = 'administrador'
                    session['nombre'] = fila_admin[1]
                    session['id_administrador'] = fila_admin[0]
                    session['correo'] = correo
                    flash('¡Bienvenido Administrador!', 'success')
                    return redirect(url_for('dashboards.dashboard_admin'))
                else:
                    # Si existe administrador con ese correo pero la contraseña es incorrecta,
                    # devolvemos error específico para admin y evitamos seguir buscando en clientes.
                    return render_template('inicio_sesion.html', error='Contraseña incorrecta para administrador.')

            # 2) Buscar en clientes por correo
            cursor.execute("""
                SELECT id_cliente, nombre, correo_electronico, contrasena, tipo_cliente
                FROM clientes 
                WHERE correo_electronico = :correo
            """, {'correo': correo})
            fila = cursor.fetchone()

            if fila:
                hash_cliente = fila[3] if len(fila) > 3 else None
                if not hash_cliente:
                    return render_template('inicio_sesion.html', error='Cuenta sin contraseña registrada, contacta al administrador.')

                if check_password_hash(hash_cliente, contrasena):
                    # Normalizar tipo_cliente a minúsculas por seguridad (DB puede guardarlo con mayúsculas)
                    tipo_cliente_raw = fila[4] if len(fila) > 4 and fila[4] is not None else 'regular'
                    tipo_cliente = str(tipo_cliente_raw).strip().lower()

                    # Establecer sesión (no sobrescribimos innecesariamente valores)
                    session.clear()
                    session['rol'] = tipo_cliente
                    session['nombre'] = fila[1] or ''
                    session['id_cliente'] = fila[0]
                    session['correo'] = fila[2] or ''
                    session['tipo_cliente'] = tipo_cliente

                    flash(f'¡Bienvenido {fila[1]}!', 'success')

                    # Redirigir según tipo de cliente
                    if tipo_cliente == 'regular':
                        return redirect(url_for('dashboards.dashboard_cliente'))
                    elif tipo_cliente == 'preferente':
                        return redirect(url_for('dashboards.dashboard_preferente'))
                    elif tipo_cliente == 'discapacitado':
                        # Directo al dashboard de discapacitados
                        return redirect(url_for('dashboards.dashboard_discapacitado'))
                    else:
                        # Tipo desconocido -> dashboard cliente por defecto
                        return redirect(url_for('dashboards.dashboard_cliente'))
                else:
                    return render_template('inicio_sesion.html', error='Contraseña incorrecta para cliente.')
            else:
                # No existe ni admin ni cliente con ese correo
                return render_template('inicio_sesion.html', error='Correo electrónico o contraseña incorrectos.')

        except oracledb.Error as e:
            current_app.logger.error(f"[AUTH] Error en login: {e}", exc_info=True)
            return render_template('inicio_sesion.html', error='Error interno al procesar el inicio de sesión.')
        finally:
            _safe_close(cursor, conexion)

    # GET
    return render_template('inicio_sesion.html')


@auth_bp.route('/registro', methods=['GET', 'POST'])
def registro():
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        correo = request.form.get('correo', '').strip()
        telefono = request.form.get('telefono', '').strip()
        placa = request.form.get('placa', '').strip()
        tipo_vehiculo = request.form.get('tipo_vehiculo', '').strip()
        contrasena = request.form.get('contraseña', '')
        confirmar = request.form.get('confirmar', '')

        # Validaciones básicas
        if not all([nombre, correo, contrasena, confirmar]):
            flash('Nombre, correo y contraseña son obligatorios', 'danger')
            return render_template('registro.html')

        if contrasena != confirmar:
            flash('Las contraseñas no coinciden', 'danger')
            return render_template('registro.html')

        # Validar formato de correo 
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', correo):
            flash('Ingresa un correo electrónico válido', 'danger')
            return render_template('registro.html')

        # Validar tipo de vehículo
        if tipo_vehiculo and tipo_vehiculo not in ['auto', 'moto', 'camion_carga']:
            flash('Tipo de vehículo no válido', 'danger')
            return render_template('registro.html')

        conexion = obtener_conexion()
        cursor = None
        if not conexion:
            flash('Error de conexión a la base de datos', 'danger')
            return render_template('registro.html')

        try:
            cursor = conexion.cursor()

            # Verificar si el correo ya existe en clientes
            cursor.execute("""
                SELECT correo_electronico 
                FROM clientes 
                WHERE correo_electronico = :correo
            """, {'correo': correo})
            if cursor.fetchone():
                flash('El correo electrónico ya está registrado', 'danger')
                return render_template('registro.html')

            # También verificar si el correo existe en administradores
            cursor.execute("""
                SELECT correo_electronico 
                FROM administradores 
                WHERE correo_electronico = :correo
            """, {'correo': correo})
            if cursor.fetchone():
                flash('Este correo ya está registrado como administrador', 'danger')
                return render_template('registro.html')

            # Insertar nuevo cliente (por defecto 'regular'; si quieres permitir registro 'discapacitado'
            # deberías validar y permitirlo explícitamente desde el form y permisos del sistema)
            hashed_password = generate_password_hash(contrasena)
            cursor.execute("""
                INSERT INTO clientes (
                    nombre, 
                    correo_electronico, 
                    contrasena, 
                    tipo_cliente, 
                    telefono, 
                    placa_vehiculo, 
                    tipo_vehiculo
                ) VALUES (
                    :nombre, 
                    :correo, 
                    :contrasena, 
                    'regular', 
                    :telefono, 
                    :placa, 
                    :tipo_vehiculo
                )
            """, {
                'nombre': nombre,
                'correo': correo,
                'contrasena': hashed_password,
                'telefono': telefono or None,
                'placa': placa or None,
                'tipo_vehiculo': tipo_vehiculo or 'auto'
            })

            conexion.commit()

            try:
                from utils.email_utils import enviar_correo_cliente
                enviar_correo_cliente(
                    destinatario=correo,
                    nombre_cliente=nombre,
                    tipo_correo='registro',
                    datos={
                        'tipo_cliente': 'regular',
                        'tipo_vehiculo': tipo_vehiculo or 'auto',
                        'placa_vehiculo': placa
                    }
                )
            except Exception as e:
                current_app.logger.debug(f"Error enviando correo de bienvenida: {e}", exc_info=True)

            flash('¡Registro exitoso! Ahora puedes iniciar sesión.', 'success')
            return redirect(url_for('auth.inicio'))

        except oracledb.Error as e:
            current_app.logger.error(f"[AUTH] Error al registrar: {e}", exc_info=True)
            flash('Error al registrar usuario. Intenta de nuevo más tarde.', 'danger')
            return render_template('registro.html')
        finally:
            _safe_close(cursor, conexion)

    return render_template('registro.html')


@auth_bp.route('/restablecer_contrasena', methods=['GET', 'POST'])
def restablecer_contrasena():
    if request.method == 'POST':
        correo = request.form.get('correo', '').strip()
        if not correo:
            flash('Por favor, introduce tu correo electrónico', 'danger')
            return render_template('restablecer_contrasena.html')

        conexion = obtener_conexion()
        cursor = None
        if not conexion:
            flash('Error de conexión a la base de datos', 'danger')
            return render_template('restablecer_contrasena.html')

        try:
            cursor = conexion.cursor()
            cursor.execute("""
                SELECT id_cliente, nombre FROM clientes 
                WHERE correo_electronico = :correo
            """, {'correo': correo})
            cliente = cursor.fetchone()

            if cliente:
                nueva_contrasena = secrets.token_urlsafe(8)
                hashed_password = generate_password_hash(nueva_contrasena)

                cursor.execute("""
                    UPDATE clientes 
                    SET contrasena = :contrasena 
                    WHERE correo_electronico = :correo
                """, {'contrasena': hashed_password, 'correo': correo})
                conexion.commit()

                # Enviar correo con la nueva contraseña
                try:
                    from utils.email_utils import enviar_correo_cliente
                    enviar_correo_cliente(
                        destinatario=correo,
                        nombre_cliente=cliente[1],
                        tipo_correo='restablecimiento',
                        datos={
                            'nueva_contrasena': nueva_contrasena,
                            'mensaje': f'Tu nueva contraseña es: {nueva_contrasena}. Por favor, cámbiala después de iniciar sesión.'
                        }
                    )
                    flash('Se ha enviado una nueva contraseña a tu correo electrónico.', 'success')
                except Exception as e:
                    current_app.logger.debug(f"No se pudo enviar correo de restablecimiento: {e}", exc_info=True)
                    flash(f'Contraseña restablecida. Nueva contraseña: {nueva_contrasena}. No se pudo enviar el correo.', 'warning')

                return redirect(url_for('auth.inicio'))
            else:
                flash('El correo no está registrado en el sistema', 'danger')
                return render_template('restablecer_contrasena.html')

        except oracledb.Error as e:
            current_app.logger.error(f"[AUTH] Error restablecer contraseña: {e}", exc_info=True)
            flash('Error al restablecer contraseña. Intenta de nuevo más tarde.', 'danger')
            return render_template('restablecer_contrasena.html')
        finally:
            _safe_close(cursor, conexion)

    return render_template('restablecer_contrasena.html')


@auth_bp.route('/invitado')
def invitado():
    return render_template('registro_invitado.html')


@auth_bp.route('/registrar_invitado', methods=['POST'])
def registrar_invitado():
    nombre = request.form.get('nombre', '').strip()
    correo = request.form.get('correo', '').strip()

    if not nombre or not correo:
        flash("Nombre completo y correo electrónico son obligatorios.", "danger")
        return redirect(url_for('auth.invitado'))

    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', correo):
        flash("Por favor, ingresa un correo electrónico válido.", "danger")
        return redirect(url_for('auth.invitado'))

    try:
        conexion = obtener_conexion()
        cursor = None
        if conexion:
            cursor = conexion.cursor()
            cursor.execute("SELECT 1 FROM administradores WHERE correo_electronico = :correo", {'correo': correo})
            if cursor.fetchone():
                flash("Este correo está registrado como administrador. Por favor, inicia sesión.", "warning")
                _safe_close(cursor, conexion)
                return redirect(url_for('auth.invitado'))

            cursor.execute("SELECT 1 FROM clientes WHERE correo_electronico = :correo", {'correo': correo})
            if cursor.fetchone():
                flash("Este correo ya está registrado. Por favor, inicia sesión.", "warning")
                _safe_close(cursor, conexion)
                return redirect(url_for('auth.invitado'))

            _safe_close(cursor, conexion)

        # Generar token y enviar enlace
        payload_data = {'nombre': nombre, 'correo': correo}
        s = get_serializer()
        token_acceso = s.dumps(payload_data)
        link_dashboard = url_for('auth.acceso_invitado_token', token=token_acceso, _external=True)

        if enviar_correo_invitado(correo, nombre, link_dashboard):
            flash("El enlace de acceso temporal ha sido enviado a tu correo. Revísalo.", "success")
            return redirect(url_for('auth.invitado'))
        else:
            flash("Error al enviar el correo. Verifica tu correo electrónico.", "danger")
            return redirect(url_for('auth.invitado'))

    except Exception as e:
        current_app.logger.error(f"ERROR AUTH registrar_invitado: {e}", exc_info=True)
        flash(f"Error al procesar la solicitud: {str(e)}", "danger")
        return redirect(url_for('auth.invitado'))


@auth_bp.route('/acceso_invitado/<token>')
def acceso_invitado_token(token):
    s = get_serializer()
    try:
        payload_data = s.loads(token, max_age=Config.TOKEN_EXPIRATION_SECONDS)
        nombre_invitado = payload_data['nombre']
        correo_invitado = payload_data['correo']

        num_invitado_ficticio = f"INV_{secrets.token_hex(4).upper()}"

        session.clear()
        session['rol'] = 'invitado'
        session['nombre'] = nombre_invitado
        session['correo'] = correo_invitado
        session['id_temporal'] = num_invitado_ficticio

        flash(f"¡Bienvenido, {nombre_invitado}! Acceso temporal concedido por 30 minutos.", "success")
        return redirect(url_for('dashboards.dashboard_invitado'))

    except SignatureExpired:
        current_app.logger.debug("Token de invitado expirado")
        flash("El enlace de acceso ha expirado. Por favor, solicita uno nuevo.", "danger")
        return redirect(url_for('auth.inicio'))
    except BadTimeSignature:
        current_app.logger.debug("Token de invitado inválido")
        flash("El enlace de acceso no es válido o ha sido manipulado.", "danger")
        return redirect(url_for('auth.inicio'))
    except Exception as e:
        current_app.logger.error(f"Error acceso_invitado_token: {e}", exc_info=True)
        flash(f"Error de acceso: {str(e)}", "danger")
        return redirect(url_for('auth.inicio'))


@auth_bp.route('/logout')
def logout():
    session.clear()
    flash('Has cerrado sesión exitosamente', 'success')
    return redirect(url_for('auth.inicio'))

# ===============================================================
# Proyecto - Proyecto Integral de Comunicación de Datos.
# Sistema de estacionamiento (FI - UAEMex).
# Alumnos: Kevin González Gutiérrez y Julio César Sánchez Méndez.
# Fecha: 09/12/25.
# ===============================================================

# -------- Librerias --------
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash, send_file
from database.conexion import obtener_conexion
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
import oracledb
from io import BytesIO
from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
from reportlab.lib import colors
from openpyxl import Workbook
import unicodedata
import secrets
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from itsdangerous import URLSafeTimedSerializer
from itsdangerous import SignatureExpired, BadTimeSignature
import random 

# -------- Configuración SMTP y token --------
EMAIL_USER = "estacionamiento.fiuaemex@gmail.com" 
EMAIL_PASS = "tksbhellvgrhvkjn"
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

TOKEN_EXPIRATION_SECONDS = 1800 
RESERVATION_MINUTES = 1

app = Flask(__name__)
app.secret_key = 'clave_super_secreta' 

SIMULATION_STATE = {}

# -------------------------------------------------------------
# Funciones auxiliares.
# -------------------------------------------------------------

# -------- Serializador de tokens --------
def get_serializer():
    return URLSafeTimedSerializer(app.secret_key)

# -------- Función para enviar el correo --------
def enviar_link_invitado(destinatario, nombre_invitado, token_link):
    try:
        msg = MIMEMultipart()
        msg['From'] = EMAIL_USER
        msg['To'] = destinatario
        msg['Subject'] = "Acceso temporal a dashboard de Estacionamiento FI UAEMex."
        
        cuerpo = f"""
        Hola {nombre_invitado},

        Has solicitado un enlace de acceso temporal al dashboard de invitados del estacionamiento.

        Haz clic en el siguiente enlace para ingresar:
        {token_link}

        IMPORTANTE: Este enlace es válido por {int(TOKEN_EXPIRATION_SECONDS / 60)} minutos y tiene un solo uso. 
        No es necesario registrarse en el sitio web.

        Atentamente,
        Sistema de Estacionamiento FI UAEMex.
        """
        msg.attach(MIMEText(cuerpo, 'plain'))

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_USER, EMAIL_PASS)
            server.sendmail(EMAIL_USER, destinatario, msg.as_string())
        return True
    except Exception as e:
        print(f"Error al enviar correo SMTP: {e}")
        return False

# -------- Formatear fechas para tablas y exportaciones --------
def formatear_fecha(fecha_db, formato='%d/%m/%Y %H:%M'):
    """Convierte un objeto de fecha/hora de DB a string con formato, manejando NULLs."""
    if fecha_db is None:
        return 'N/A'
    
    if isinstance(fecha_db, str):
        try:
            if '.' in fecha_db:
                fecha_obj = datetime.strptime(fecha_db.split('.')[0], '%Y-%m-%d %H:%M:%S')
            else:
                fecha_obj = datetime.strptime(fecha_db, '%Y-%m-%d %H:%M:%S')
            return fecha_obj.strftime(formato)
        except ValueError:
            return str(fecha_db)

    try:
        return fecha_db.strftime(formato)
    except AttributeError:
        return str(fecha_db)

# -------- Obtener lugares de estacionamiento --------
def cargar_estacionamiento():
    global SIMULATION_STATE
    
    conexion = obtener_conexion()
    if not conexion:
        return []
    
    cursor = conexion.cursor()
    now = datetime.now()
    lugares_a_liberar = []
    
    try:
        for num_lugar, release_time in list(SIMULATION_STATE.items()):
            if now >= release_time:
                lugares_a_liberar.append(num_lugar)
                
                cursor.execute("""
                    UPDATE lugares_estacionamiento 
                    SET estado = 'libre' 
                    WHERE numero_lugar = :nl AND estado = 'ocupado'
                """, {'nl': num_lugar})
                
        for num_lugar in lugares_a_liberar:
            if num_lugar in SIMULATION_STATE:
                del SIMULATION_STATE[num_lugar]
        
        conexion.commit()

    except oracledb.Error as e:
        print(f"Error al liberar lugares simulados expirados: {e}")
        conexion.rollback()
    
    cursor.execute("SELECT numero_lugar, estado FROM lugares_estacionamiento ORDER BY numero_lugar")
    datos = [{'numero_lugar': n, 'estado': e.lower()} for n, e in cursor.fetchall()]
    
    lugares_libres_nums = [lugar['numero_lugar'] for lugar in datos if lugar['estado'] == 'libre']
    
    num_simulados_activos = len([lugar for lugar in datos if lugar['estado'] == 'ocupado'])
    
    min_simulacion_activa = 20
    max_simulacion_activa = 70
    
    lugares_a_ocupar_simulado = []
    
    if num_simulados_activos < max_simulacion_activa and lugares_libres_nums:
        
        lugares_faltantes = random.randint(min_simulacion_activa, max_simulacion_activa) - num_simulados_activos
        num_a_ocupar_simulado = min(lugares_faltantes, len(lugares_libres_nums))
        
        if num_a_ocupar_simulado > 0:
            lugares_a_ocupar_simulado = random.sample(lugares_libres_nums, num_a_ocupar_simulado)
            
            try:
                for num_lugar in lugares_a_ocupar_simulado:
                    tiempo_simulacion_segundos = random.randint(30, 180)
                    release_time = now + timedelta(seconds=tiempo_simulacion_segundos)
                    
                    cursor.execute("""
                        UPDATE lugares_estacionamiento 
                        SET estado = 'ocupado' 
                        WHERE numero_lugar = :nl AND estado = 'libre'
                    """, {'nl': num_lugar})
                    
                    SIMULATION_STATE[num_lugar] = release_time
                
                conexion.commit()
                
            except oracledb.Error as e:
                print(f"Error al persistir la ocupación simulada: {e}")
                conexion.rollback()

    cursor.execute("SELECT numero_lugar, estado FROM lugares_estacionamiento ORDER BY numero_lugar")
    datos_finales = [{'numero_lugar': n, 'estado': e.lower()} for n, e in cursor.fetchall()]
    
    cursor.close()
    conexion.close()
            
    return datos_finales

# -------- Obtener ID de usuario de la sesión --------
def obtener_id_usuario_sesion():
    if 'numero_cuenta' in session:
        numero_cuenta = session['numero_cuenta']
    elif 'correo_institucional' in session and session.get('rol') == 'invitado':
        return None 
    else:
        return None 

    conexion = obtener_conexion()
    if not conexion:
        print("Error: Falló la conexión a la BD al obtener ID de usuario.")
        return None
    cursor = conexion.cursor()
    
    try:
        cursor.execute("SELECT id_usuario FROM usuarios WHERE numero_cuenta = :nc", {'nc': numero_cuenta})
        id_usuario = cursor.fetchone()
        return id_usuario[0] if id_usuario else None
    except Exception as e:
        print(f"Error al buscar ID de usuario: {e}")
        return None
    finally:
        cursor.close()
        conexion.close()

# -------- Normalizar correos --------
def normalizar(s):
    return ''.join(
        c for c in unicodedata.normalize('NFD', s)
        if unicodedata.category(c) != 'Mn'
    ).lower()

# -------------------------------------------------------------
# Rutas de autenticación y registro de usuarios fijos.
# -------------------------------------------------------------

# -------- Página principal --------
@app.route('/')
def inicio():
    return render_template('inicio_sesion.html')

# -------- Autenticación de usuarios --------
@app.route('/login', methods=['POST'])
def login():
    usuario = request.form['usuario']
    contrasena = request.form['contraseña']

    conexion = obtener_conexion()
    if not conexion:
        return render_template('inicio_sesion.html', error='Error de conexión con la base de datos')

    cursor = conexion.cursor()
    cursor.execute("""
        SELECT tipo_usuario, contrasena, nombre, numero_cuenta
        FROM usuarios 
        WHERE numero_cuenta = :usuario OR correo_institucional = :usuario
    """, {'usuario': usuario})

    fila = cursor.fetchone()
    cursor.close()
    conexion.close()

    if fila and check_password_hash(fila[1], contrasena):
        tipo = fila[0]
        session['rol'] = tipo
        session['nombre'] = fila[2]
        session['numero_cuenta'] = fila[3]

        if tipo == 'administrativo':
            return redirect(url_for('dashboard_admin'))
        elif tipo == 'invitado':
            return redirect(url_for('dashboard_invitado'))
        elif tipo == 'profesor':
            return redirect(url_for('dashboard_profesor'))
        else:
            return redirect(url_for('dashboard_alumno'))
    else:
        return render_template(
            'inicio_sesion.html',
            error='Número de cuenta, correo institucional o contraseña incorrectos.'
        )

# -------- Registro de usuarios fijos --------
@app.route('/registro', methods=['GET', 'POST'])
def registro():
    if request.method == 'POST':
        nombre = request.form.get('nombre')
        cuenta = request.form.get('cuenta')
        correo = request.form.get('correo')
        contrasena = request.form.get('contraseña')
        confirmar = request.form.get('confirmar')

        if not nombre or not cuenta or not correo or not contrasena or not confirmar:
            error = "Todos los campos son obligatorios."
            return render_template('registro.html', error=error)
        
        if not cuenta.isdigit() or len(cuenta) != 7:
            error = "El número de cuenta no tiene el formato válido."
            return render_template('registro.html', error=error)
        
        if correo.endswith('@administrativo.uaemex.mx'):
            rol = 'administrativo'
        elif correo.endswith('@alumno.uaemex.mx'):
            rol = 'estudiante'
        elif correo.endswith('@profesor.uaemex.mx'):
            rol = 'profesor'
        else:
            error = "El correo institucional no tiene el formato válido."
            return render_template('registro.html', error=error)

        if contrasena != confirmar:
            error = "Las contraseñas no coinciden."
            return render_template('registro.html', error=error)

        fecha_registro = datetime.now()

        try:
            conexion = obtener_conexion()
            cursor = conexion.cursor()

            cursor.execute("SELECT COUNT(*) FROM usuarios WHERE numero_cuenta = :cuenta", {'cuenta': cuenta})
            if cursor.fetchone()[0] > 0:
                error = "El número de cuenta ya está registrado."
                cursor.close()
                conexion.close()
                return render_template('registro.html', error=error)

            cursor.execute("SELECT COUNT(*) FROM usuarios WHERE correo_institucional = :correo", {'correo': correo})
            if cursor.fetchone()[0] > 0:
                error = "El correo institucional ya está registrado."
                cursor.close()
                conexion.close()
                return render_template('registro.html', error=error)

            hashed_password = generate_password_hash(contrasena)

            cursor.execute("""
                INSERT INTO usuarios (numero_cuenta, nombre, correo_institucional, contrasena, tipo_usuario, fecha_registro)
                VALUES (:cuenta, :nombre, :correo, :contrasena, :rol, :fecha)
            """, {
                'cuenta': cuenta,
                'nombre': nombre,
                'correo': correo,
                'contrasena': hashed_password,
                'rol': rol,
                'fecha': fecha_registro
            })

            conexion.commit()
            cursor.close()
            conexion.close()
            flash("Usuario registrado correctamente.", "success")
            return redirect(url_for('inicio'))

        except oracledb.Error as e:
            error = f"Error al registrar usuario: {e}"
            return render_template('registro.html', error=error)

    return render_template('registro.html')

# -------- Reestablecer contraseña --------
@app.route('/restablecer_contrasena', methods=['GET', 'POST'])
def restablecer_contrasena():
    if request.method == 'POST':
        usuario = request.form.get('usuario', '').strip()
        nueva_contrasena = request.form.get('nueva_contrasena', '').strip()
        confirmar_contrasena = request.form.get('confirmar_contrasena', '').strip()

        if not usuario or not nueva_contrasena or not confirmar_contrasena:
            return render_template('restablecer_contrasena.html', error="Todos los campos son obligatorios.")

        if nueva_contrasena != confirmar_contrasena:
            return render_template('restablecer_contrasena.html', error="Las contraseñas no coinciden.")

        if usuario.isdigit():
            if len(usuario) != 7:
                return render_template('restablecer_contrasena.html', error="El número de cuenta no tiene el formato válido.")
        else:
            if not (usuario.endswith('@alumno.uaemex.mx') or 
                    usuario.endswith('@administrativo.uaemex.mx') or 
                    usuario.endswith('@profesor.uaemex.mx')):
                return render_template('restablecer_contrasena.html', error="El correo institucional no tiene un formato válido.")

        try:
            conexion = obtener_conexion()
            cursor = conexion.cursor()

            cursor.execute("""
                SELECT COUNT(*) FROM usuarios
                WHERE numero_cuenta = :usuario OR correo_institucional = :usuario
            """, {'usuario': usuario})
            existe = cursor.fetchone()[0]

            if existe == 0:
                cursor.close()
                conexion.close()
                return render_template('restablecer_contrasena.html', error="Usuario no encontrado. Verifica el número de cuenta o correo institucional.")

            hashed_password = generate_password_hash(nueva_contrasena)

            cursor.execute("""
                UPDATE usuarios
                SET contrasena = :nueva_contrasena
                WHERE numero_cuenta = :usuario OR correo_institucional = :usuario
            """, {
                'nueva_contrasena': hashed_password,
                'usuario': usuario
            })

            conexion.commit()
            cursor.close()
            conexion.close()

            flash("Contraseña actualizada correctamente. Ahora puedes iniciar sesión.", "success")
            return redirect(url_for('inicio'))

        except oracledb.Error as e:
            return render_template('restablecer_contrasena.html', error=f"Error al actualizar la contraseña: {e}")

    return render_template('restablecer_contrasena.html')

# -------------------------------------------------------------
# Flujo de invitados.
# -------------------------------------------------------------

# -------- Página principal invitado --------
@app.route('/invitado')
def invitado():
    return render_template('registro_invitado.html')

# -------- Generación de token y envío de correo --------
@app.route('/registrar_invitado', methods=['POST'])
def registrar_invitado():
    nombre = request.form.get('nombre', '').strip()
    correo = request.form.get('correo', '').strip() 
    
    if not nombre or not correo:
        flash("Nombre completo y correo electrónico son obligatorios.", "error")
        return render_template('registro_invitado.html', error="Nombre y correo son obligatorios.")

    payload_data = {'nombre': nombre, 'correo': correo}
    
    s = get_serializer()
    try:
        token_acceso = s.dumps(payload_data)
    except Exception as e:
        flash(f"Error interno al generar el token: {e}", "error")
        return render_template('registro_invitado.html', error=f"Error interno: {e}")
    
    link_dashboard = url_for('acceso_invitado_token', token=token_acceso, _external=True)

    if enviar_link_invitado(correo, nombre, link_dashboard):
        flash("El enlace de acceso temporal ha sido enviado a tu correo. Revísalo.\n", "success")
        return redirect(url_for('invitado')) 
    else:
        flash("Error al enviar el correo. Verifica tu correo electrónico.", "error")
        return render_template('registro_invitado.html', error="Error en el envío de correo.")

# -------- Acceso con token --------
@app.route('/acceso_invitado/<token>')
def acceso_invitado_token(token):
    s = get_serializer()
    
    try:
        payload_data = s.loads(
            token, 
            max_age=TOKEN_EXPIRATION_SECONDS
        )
        
        nombre_invitado = payload_data['nombre']
        correo_invitado = payload_data['correo']
        
        num_invitado_ficticio = f"INV_TOKEN_{secrets.token_hex(4).upper()}"
        
        session['rol'] = 'invitado'
        session['nombre'] = nombre_invitado
        session['numero_cuenta'] = num_invitado_ficticio 
        session['correo_institucional'] = correo_invitado

        flash(f"Bienvenido, {nombre_invitado}. Acceso temporal concedido.", "success")
        return redirect(url_for('dashboard_invitado'))
        
    except SignatureExpired:
        flash("El enlace de acceso ha expirado. Por favor, solicita uno nuevo.", "danger")
        return redirect(url_for('inicio'))
        
    except BadTimeSignature:
        flash("El enlace de acceso no es válido o ha sido manipulado.", "danger")
        return redirect(url_for('inicio'))
    
    except Exception as e:
        flash(f"Error de acceso: {e}", "danger")
        return redirect(url_for('inicio'))

# -------------------------------------------------------------
# Rutas de reserva temporal.
# -------------------------------------------------------------

# -------- API para reservar un lugar --------
@app.route('/reservar_lugar', methods=['POST'])
def reservar_lugar():
    global SIMULATION_STATE
    
    if 'rol' not in session or session['rol'] not in ['estudiante', 'profesor', 'administrativo', 'invitado']:
        return jsonify({'success': False, 'message': 'Solo usuarios logueados pueden reservar.'}), 403

    numero_lugar = request.json.get('numero_lugar')
    rol_usuario = session.get('rol')
    num_cuenta_sesion = session.get('numero_cuenta')
    nombre_sesion = session.get('nombre')
        
    id_usuario_bd = None
    if rol_usuario != 'invitado':
        id_usuario_bd = obtener_id_usuario_sesion()
    if id_usuario_bd is None and rol_usuario != 'invitado':
        return jsonify({'success': False, 'message': 'No se pudo identificar al usuario fijo. Asegúrate de iniciar sesión correctamente.'}), 400
    
    identificador_reserva = num_cuenta_sesion 

    if not numero_lugar or not identificador_reserva:
        return jsonify({'success': False, 'message': 'Datos de usuario o lugar faltantes.'}), 400

    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500

    cursor = conexion.cursor()
    
    try:
        cursor.execute("SELECT id_lugar, estado FROM lugares_estacionamiento WHERE numero_lugar = :nl", {'nl': numero_lugar})
        lugar_data = cursor.fetchone()

        if not lugar_data:
            return jsonify({'success': False, 'message': 'El lugar no existe.'}), 404
        
        id_lugar, estado_actual = lugar_data[0], lugar_data[1] 

        if estado_actual.lower() != 'libre':
            if estado_actual.lower() == 'ocupado':
                mensaje = "Este lugar está OCUPADO y no puede ser reservado."
            else:
                mensaje = "El lugar ya no está disponible (reservado)."
            return jsonify({'success': False, 'message': mensaje}), 409
        
        consulta_reserva_activa = """
            SELECT COUNT(*) FROM reservas 
            WHERE estado = 'activa' 
            AND (
                (id_usuario = :idu AND :rol != 'invitado')
                OR 
                (id_usuario IS NULL AND comentario_reserva = :identificador AND :rol = 'invitado')
            )
        """
        cursor.execute(consulta_reserva_activa, {
            'idu': id_usuario_bd, 
            'identificador': identificador_reserva,
            'rol': rol_usuario
        })

        if cursor.fetchone()[0] > 0:
            return jsonify({'success': False, 'message': 'Ya tienes una reserva activa. Finalízala antes de reservar otra.'}), 409
        
        cursor.execute("UPDATE lugares_estacionamiento SET estado = 'reservado' WHERE id_lugar = :idl", {'idl': id_lugar})

        fecha_expiracion = datetime.now() + timedelta(minutes=RESERVATION_MINUTES)
        
        insert_params = {
            'idu': id_usuario_bd,
            'idl': id_lugar, 
            'fexp': fecha_expiracion,
            'comentario': identificador_reserva
        }
        
        cursor.execute("""
            INSERT INTO reservas (id_usuario, id_lugar, fecha_hora_entrada, fecha_hora_expiracion, estado, comentario_reserva)
            VALUES (:idu, :idl, CURRENT_TIMESTAMP, :fexp, 'activa', :comentario)
        """, insert_params)

        conexion.commit()

        return jsonify({
            'success': True, 
            'message': f'Lugar {numero_lugar} reservado. Tienes {RESERVATION_MINUTES} minuto para ocuparlo.',
            'lugar_reservado': numero_lugar,
            'expira_en': RESERVATION_MINUTES * 60
        })

    except oracledb.Error as e:
        print(f"Error al procesar la reserva: {e}")
        conexion.rollback()
        return jsonify({'success': False, 'message': f'Error de BD: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()

# -------- Verificar el estado de la reserva --------
@app.route('/verificar_reserva/<int:num_lugar>')
def verificar_reserva(num_lugar):
    if 'rol' not in session or session['rol'] not in ['estudiante', 'profesor', 'administrativo', 'invitado']:
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403
        
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500
        
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            SELECT LE.estado, R.fecha_hora_expiracion, R.id_reserva
            FROM lugares_estacionamiento LE
            LEFT JOIN reservas R 
                ON LE.id_lugar = R.id_lugar AND R.estado = 'activa' 
            WHERE LE.numero_lugar = :nl
        """, {'nl': num_lugar})
        
        resultado = cursor.fetchone()
        
        if not resultado:
            return jsonify({'success': False, 'message': 'Lugar no encontrado.'})

        estado_lugar, fecha_expiracion_db, id_reserva = resultado
        estado_lugar = estado_lugar.lower()
        
        expira_en = 0

        if estado_lugar == 'reservado' and id_reserva:
            cursor.execute("""
                SELECT 
                    CASE WHEN R.fecha_hora_expiracion < CURRENT_TIMESTAMP THEN 1 ELSE 0 END,
                    EXTRACT(DAY FROM (R.fecha_hora_expiracion - CURRENT_TIMESTAMP)) * 86400 +
                    EXTRACT(HOUR FROM (R.fecha_hora_expiracion - CURRENT_TIMESTAMP)) * 3600 +
                    EXTRACT(MINUTE FROM (R.fecha_hora_expiracion - CURRENT_TIMESTAMP)) * 60 +
                    EXTRACT(SECOND FROM (R.fecha_hora_expiracion - CURRENT_TIMESTAMP))
                FROM reservas R
                WHERE R.id_reserva = :idr
            """, {'idr': id_reserva})
            
            expirado, segundos_restantes_float = cursor.fetchone()
            segundos_restantes = int(round(segundos_restantes_float))
            
            if expirado == 1:
                cursor.execute("UPDATE lugares_estacionamiento SET estado = 'libre' WHERE numero_lugar = :nl", {'nl': num_lugar})
                cursor.execute("""
                    UPDATE reservas SET estado = 'finalizada', fecha_hora_salida = CURRENT_TIMESTAMP 
                    WHERE id_reserva = :idr
                """, {'idr': id_reserva})
                
                conexion.commit()
                
                estado_lugar = 'libre'
                expira_en = 0
            else:
                expira_en = max(0, segundos_restantes)
        
        elif estado_lugar == 'ocupado' and id_reserva:
            cursor.execute("""
                UPDATE reservas SET estado = 'finalizada', fecha_hora_salida = CURRENT_TIMESTAMP 
                WHERE id_reserva = :idr
            """, {'idr': id_reserva})
            conexion.commit()
            expira_en = 0
        
        else:
            expira_en = 0

        return jsonify({
            'success': True,
            'estado': estado_lugar,
            'expira_en': expira_en
        })
    except Exception as e:
        print(f"Error al verificar la reserva: {e}")
        conexion.rollback() 
        return jsonify({'success': False, 'message': f'Error interno al verificar estado: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()

# -------------------------------------------------------------
# Rutas de dashboards.
# -------------------------------------------------------------

# -------- Dashboard invitado --------
@app.route('/dashboard_invitado')
def dashboard_invitado():
    if 'rol' in session and session['rol'] == 'invitado':
        nombre = session.get('nombre', 'Invitado')
        numero_cuenta = session.get('numero_cuenta', 'INV0000')
        correo_institucional = session.get('correo_institucional', 'correo_no_asignado@invitado.uaemex.mx')

        todos_lugares = cargar_estacionamiento()

        datos_bloque2 = todos_lugares[:72]
        datos_bloque3 = todos_lugares[72:104] 
        datos_bloque1 = todos_lugares[104:116] 

        return render_template(
            'dashboard_invitado.html',
            nombre=nombre,
            numero_cuenta=numero_cuenta,
            correo_institucional=correo_institucional,
            datos_bloque1=datos_bloque1,
            datos_bloque3=datos_bloque3,
            datos_bloque2=datos_bloque2
        )

    return redirect(url_for('inicio'))

# -------- Dashboard del alumno --------
@app.route('/alumno')
def dashboard_alumno():
    if 'rol' in session and session['rol'] in ['estudiante', 'invitado', 'profesor']:
        todos_lugares = cargar_estacionamiento()

        datos_bloque2 = todos_lugares[:72]
        datos_bloque3 = todos_lugares[72:104] 
        datos_bloque1 = todos_lugares[104:116] 

        nombre = session.get('nombre', 'Usuario')

        return render_template(
            'dashboard_alumno.html',
            nombre=nombre,
            datos_bloque1=datos_bloque1,
            datos_bloque2=datos_bloque2,
            datos_bloque3=datos_bloque3
        )
    return redirect(url_for('inicio'))

# -------- Dashboard del profesor --------
@app.route('/profesor')
def dashboard_profesor():
    if 'rol' in session and session['rol'] == 'profesor':
        todos_lugares = cargar_estacionamiento()

        datos_bloque2 = todos_lugares[:72]
        datos_bloque3 = todos_lugares[72:104] 
        datos_bloque1 = todos_lugares[104:116] 

        nombre = session.get('nombre', 'Profesor')

        return render_template(
            'dashboard_profesor.html',
            nombre=nombre,
            datos_bloque1=datos_bloque1,
            datos_bloque2=datos_bloque2,
            datos_bloque3=datos_bloque3,
            datos=datos_bloque2
        )
    return redirect(url_for('inicio'))

# -------- Dashboard del administrador --------
@app.route('/admin')
def dashboard_admin():
    if 'rol' in session and session['rol'] == 'administrativo':
        todos_lugares = cargar_estacionamiento()

        datos_bloque2 = todos_lugares[:72]
        datos_bloque3 = todos_lugares[72:104] 
        datos_bloque1 = todos_lugares[104:116] 

        nombre = session.get('nombre', 'Administrador')

        return render_template(
            'dashboard_admin.html',
            nombre=nombre,
            datos_bloque1=datos_bloque1,
            datos_bloque2=datos_bloque2,
            datos_bloque3=datos_bloque3
        )
    return redirect(url_for('inicio'))

# -------------------------------------------------------------
# Rutas de administración y exportación.
# -------------------------------------------------------------

# -------- Tabla de reservas --------
@app.route('/tabla_reservas')
def tabla_reservas():
    if 'rol' in session and session['rol'] == 'administrativo':
        conexion = obtener_conexion()
        if not conexion:
            flash("Error de conexión a la base de datos.", "error")
            return redirect(url_for('dashboard_admin'))
            
        cursor = conexion.cursor()
        
        cursor.execute("""
            SELECT 
                R.id_reserva, 
                LE.numero_lugar, 
                U.numero_cuenta, 
                U.nombre, 
                R.fecha_hora_entrada, 
                R.fecha_hora_salida,
                R.fecha_hora_expiracion,
                R.estado,
                R.comentario_reserva
            FROM reservas R
            JOIN lugares_estacionamiento LE ON R.id_lugar = LE.id_lugar
            LEFT JOIN usuarios U ON R.id_usuario = U.id_usuario
            ORDER BY R.fecha_hora_entrada DESC
        """)
        reservas_db = cursor.fetchall()
        cursor.close()
        conexion.close()
        
        reservas_procesadas = []
        for reserva in reservas_db:
            id_reserva, num_lugar, num_cuenta, nombre_usuario, entrada, salida, expiracion, estado, comentario = reserva
            
            identificador = num_cuenta if num_cuenta else comentario
            nombre_display = nombre_usuario if nombre_usuario else 'Invitado (Temporal)'

            reservas_procesadas.append({
                'id_reserva': id_reserva,
                'numero_lugar': num_lugar,
                'identificador': identificador,
                'nombre_usuario': nombre_display,
                'fecha_entrada': formatear_fecha(entrada),
                'fecha_salida': formatear_fecha(salida) if salida else 'En curso/Expirada',
                'fecha_expiracion': formatear_fecha(expiracion) if expiracion else 'N/A',
                'estado': estado.lower()
            })
            
        return render_template('tabla_reservas.html', reservas=reservas_procesadas)
    
    return redirect(url_for('inicio'))

# -------- Eliminar reserva --------
@app.route('/eliminar_reserva/<int:id_reserva>')
def eliminar_reserva(id_reserva):
    if 'rol' not in session or session['rol'] != 'administrativo':
        return redirect(url_for('inicio'))

    conexion = obtener_conexion()
    if not conexion:
        flash("Error de conexión a la base de datos.", "error")
        return redirect(url_for('tabla_reservas'))

    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            SELECT id_lugar, estado FROM reservas WHERE id_reserva = :idr
        """, {'idr': id_reserva})
        reserva_data = cursor.fetchone()

        if reserva_data:
            id_lugar, estado_reserva = reserva_data[0], reserva_data[1]
            
            cursor.execute("DELETE FROM reservas WHERE id_reserva = :idr", {'idr': id_reserva})
            
            if estado_reserva == 'activa':
                cursor.execute("""
                    UPDATE lugares_estacionamiento 
                    SET estado = 'libre' 
                    WHERE id_lugar = :idl
                """, {'idl': id_lugar})

            conexion.commit()
            flash(f"Reserva {id_reserva} eliminada y lugar liberado.", "success")
        else:
            flash(f"Reserva {id_reserva} no encontrada.", "error")

    except oracledb.Error as e:
        print(f"Error al eliminar la reserva: {e}")
        conexion.rollback()
        flash(f"Error de BD al eliminar la reserva: {e}", "error")
    finally:
        cursor.close()
        conexion.close()
        
    return redirect(url_for('tabla_reservas'))

# -------- Tabla de usuarios --------
@app.route('/tabla_usuarios')
def tabla_usuarios():
    if 'rol' in session and session['rol'] == 'administrativo':
        conexion = obtener_conexion()
        cursor = conexion.cursor()
        cursor.execute("""
            SELECT id_usuario, numero_cuenta, nombre, correo_institucional, tipo_usuario, fecha_registro
            FROM usuarios
            ORDER BY id_usuario
        """)
        usuarios = cursor.fetchall()
        cursor.close()
        conexion.close()
        return render_template('tabla_usuarios.html', usuarios=usuarios)
    return redirect(url_for('inicio'))

# -------- Editar usuario --------
@app.route('/editar_usuario/<int:id>', methods=['GET'])
def editar_usuario(id):
    conexion = obtener_conexion()
    if not conexion:
        return "Error al conectar con la base de datos", 500

    try:
        cursor = conexion.cursor()
        cursor.execute("""
            SELECT id_usuario, numero_cuenta, nombre, correo_institucional,
                    tipo_usuario, fecha_registro
            FROM usuarios
            WHERE id_usuario = :id
        """, {'id': id})
        
        usuario = cursor.fetchone()
        cursor.close()
        conexion.close()

        if not usuario:
            return "Usuario no encontrado", 404

        fecha_registro_valor = usuario[5]
        fecha_formateada = ''

        if fecha_registro_valor:
            try:
                fecha_formateada = fecha_registro_valor.strftime('%Y-%m-%d')
            except AttributeError:
                try:
                    clean_date_str = str(fecha_registro_valor).split('.')[0]
                    fecha_obj = datetime.strptime(clean_date_str, '%Y-%m-%d %H:%M:%S')
                    fecha_formateada = fecha_obj.strftime('%Y-%m-%d')
                except ValueError:
                    try:
                        fecha_obj = datetime.strptime(str(fecha_registro_valor), '%Y-%m-%d')
                        fecha_formateada = fecha_obj.strftime('%Y-%m-%d')
                    except ValueError:
                        fecha_formateada = str(fecha_registro_valor)
        
        usuario_dict = {
            'id_usuario': usuario[0],
            'numero_cuenta': usuario[1],
            'nombre': usuario[2],
            'correo_institucional': usuario[3],
            'tipo_usuario': usuario[4],
            'fecha_registro': fecha_formateada
        }

        return render_template('editar_usuario.html', usuario=usuario_dict)

    except oracledb.Error as e:
        print("Error al obtener el usuario:", e)
        return "Error al cargar los datos del usuario", 500

# -------- Actualizar usuario --------   
@app.route('/actualizar_usuario/<int:id>', methods=['POST'])
def actualizar_usuario(id):
    numero_cuenta = request.form['numero_cuenta']
    nombre = request.form['nombre']
    correo = request.form['correo_institucional']
    fecha_registro = request.form['fecha_registro']

    conexion = obtener_conexion()
    if not conexion:
        return "Error al conectar con la base de datos", 500

    try:
        cursor = conexion.cursor()
        cursor.execute("""
            UPDATE usuarios
            SET 
                numero_cuenta = :numero_cuenta,
                nombre = :nombre,
                correo_institucional = :correo,
                fecha_registro = TO_DATE(:fecha_registro, 'YYYY-MM-DD')
            WHERE id_usuario = :id
        """, {
            'numero_cuenta': numero_cuenta,
            'nombre': nombre,
            'correo': correo,
            'fecha_registro': fecha_registro,
            'id': id
        })

        conexion.commit()
        cursor.close()
        conexion.close()

        flash(f"Usuario '{nombre}' actualizado correctamente.", "success")

        return redirect(url_for('tabla_usuarios'))

    except oracledb.Error as e:
        print("Error al actualizar el usuario:", e)
        return "Error al actualizar el usuario", 500

# -------- Eliminar usuario --------
@app.route('/eliminar_usuario/<int:id>')
def eliminar_usuario(id):
    if 'rol' not in session or session['rol'] != 'administrativo':
        flash("No tienes permiso para realizar esta acción.", "error")
        return redirect(url_for('inicio'))

    conexion = obtener_conexion()
    if not conexion:
        flash("Error de conexión a la base de datos.", "error")
        return redirect(url_for('tabla_usuarios'))

    cursor = conexion.cursor()
    try:
        cursor.execute("SELECT nombre FROM usuarios WHERE id_usuario = :id", {'id': id})
        usuario = cursor.fetchone()
        if not usuario:
            flash("Usuario no encontrado.", "error")
        else:
            nombre_usuario = usuario[0]
            cursor.execute("DELETE FROM usuarios WHERE id_usuario = :id", {'id': id})
            conexion.commit()
            flash(f"Usuario '{nombre_usuario}' eliminado correctamente.", "success")
    except oracledb.Error as e:
        conexion.rollback()
        flash(f"Error al eliminar el usuario: {e}", "error")
    finally:
        cursor.close()
        conexion.close()

    return redirect(url_for('tabla_usuarios'))

# -------- Exportar a DOCX --------
@app.route('/exportar_docx')
def exportar_docx():
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT numero_cuenta, nombre, correo_institucional, tipo_usuario, fecha_registro
        FROM usuarios ORDER BY id_usuario
    """)
    usuarios = cursor.fetchall()
    cursor.close()
    conexion.close()

    from docx.shared import Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls
    from docx.shared import RGBColor

    doc = Document()

    titulo = doc.add_heading('', level=1)
    run = titulo.add_run('Estacionamiento - Usuarios registrados - FI UAEMex.')
    run.font.name = 'Bahnschrift Light Condensed'
    run.font.size = Pt(16)
    run.font.color.rgb = RGBColor(0, 0, 0)
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph().add_run().add_break()

    table = doc.add_table(rows=1, cols=5)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True

    hdr_cells = table.rows[0].cells
    encabezados = ['Número de cuenta.', 'Nombre.', 'Correo institucional.', 'Tipo de usuario.', 'Fecha de registro.']

    for i, texto in enumerate(encabezados):
        p = hdr_cells[i].paragraphs[0]
        run = p.add_run(texto)
        run.font.name = 'Bahnschrift Condensed'
        run.font.size = Pt(12)
        run.font.bold = True
        run.font.color.rgb = RGBColor(255, 255, 255)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        hdr_cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        hdr_cells[i]._element.get_or_add_tcPr().append(
            parse_xml(r'<w:shd {} w:fill="004d40"/>'.format(nsdecls('w')))
        )

    for u in usuarios:
        row_cells = table.add_row().cells

        fecha_registro_u = u[4]
        fecha_formateada = ''

        if fecha_registro_u:
            try:
                fecha_formateada = fecha_registro_u.strftime('%d/%m/%Y')
            except AttributeError:
                try:
                    clean_date_str = str(fecha_registro_u).split('.')[0]
                    fecha_obj = datetime.strptime(clean_date_str, '%Y-%m-%d %H:%M:%S')
                    fecha_formateada = fecha_obj.strftime('%d/%m/%Y')
                except ValueError:
                    fecha_formateada = str(fecha_registro_u)

        valores = [str(u[0]), u[1], u[2], u[3], fecha_formateada]

        for i, valor in enumerate(valores):
            p = row_cells[i].paragraphs[0]
            run = p.add_run(valor)
            run.font.name = 'Arial'
            run.font.size = Pt(11)
            run.font.color.rgb = RGBColor(0, 0, 0)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            row_cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    tbl = table._tbl
    for row in tbl.tr_lst:
        for cell in row.tc_lst:
            tcPr = cell.get_or_add_tcPr()
            tcBorders = parse_xml(
                r'<w:tcBorders {}>'
                r'<w:top w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
                r'<w:left w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
                r'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
                r'<w:right w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
                r'</w:tcBorders>'.format(nsdecls('w'))
            )
            tcPr.append(tcBorders)

    doc.add_paragraph().add_run().add_break()

    f = BytesIO()
    doc.save(f)
    f.seek(0)

    return send_file(f, as_attachment=True, download_name="Estacionamiento - Usuarios registrados - FI UAEMex.docx")

# -------- Exportar a PDF --------
@app.route('/exportar_pdf')
def exportar_pdf():
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from io import BytesIO

    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT numero_cuenta, nombre, correo_institucional, tipo_usuario, fecha_registro
        FROM usuarios ORDER BY id_usuario
    """)
    usuarios = cursor.fetchall()
    cursor.close()
    conexion.close()

    f = BytesIO()
    pdf = SimpleDocTemplate(f, pagesize=landscape(letter), rightMargin=20, leftMargin=20, topMargin=30, bottomMargin=30)

    styles = getSampleStyleSheet()
    elementos = []

    titulo = Paragraph("<b>Estacionamiento - Usuarios registrados - FI UAEMex.</b>", styles['Title'])
    elementos.append(titulo)
    elementos.append(Spacer(1, 12))

    data = [['Número de cuenta.', 'Nombre.', 'Correo institucional.', 'Tipo de usuario.', 'Fecha de registro.']]
    for u in usuarios:
        fecha_registro_u = u[4]
        fecha_formateada = ''

        if fecha_registro_u:
            try:
                fecha_formateada = fecha_registro_u.strftime('%d/%m/%Y')
            except AttributeError:
                try:
                    clean_date_str = str(fecha_registro_u).split('.')[0]
                    fecha_obj = datetime.strptime(clean_date_str, '%Y-%m-%d %H:%M:%S')
                    fecha_formateada = fecha_obj.strftime('%d/%m/%Y')
                except ValueError:
                    fecha_formateada = str(fecha_registro_u)

        data.append([str(u[0]), u[1], u[2], u[3], fecha_formateada])

    col_widths = [115, 145, 225, 105, 125]

    table = Table(data, colWidths=col_widths)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#004d40')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.whitesmoke),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 10),
    ]))

    elementos.append(table)
    pdf.build(elementos)
    f.seek(0)

    return send_file(f, as_attachment=True, download_name="Estacionamiento - Usuarios registrados - FI UAEMex.pdf")

# -------- Exportar a XLSX --------
@app.route('/exportar_xlsx')
def exportar_xlsx():
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT numero_cuenta, nombre, correo_institucional, tipo_usuario, fecha_registro
        FROM usuarios ORDER BY id_usuario
    """)
    usuarios = cursor.fetchall()
    cursor.close()
    conexion.close()

    wb = Workbook()
    ws = wb.active
    ws.title = "Usuarios registrados."

    encabezados = ['Número de cuenta.', 'Nombre.', 'Correo institucional.', 'Tipo de usuario.', 'Fecha de registro.']
    ws.append(encabezados)

    for u in usuarios:
        fecha_registro_u = u[4]
        fecha_formateada = ''

        if fecha_registro_u:
            try:
                fecha_formateada = fecha_registro_u.strftime('%d/%m/%Y')
            except AttributeError:
                try:
                    clean_date_str = str(fecha_registro_u).split('.')[0]
                    fecha_obj = datetime.strptime(clean_date_str, '%Y-%m-%d %H:%M:%S')
                    fecha_formateada = fecha_obj.strftime('%d/%m/%Y')
                except ValueError:
                    fecha_formateada = str(fecha_registro_u)

        ws.append([u[0], u[1], u[2], u[3], fecha_formateada])

    for col in ws.columns:
        max_length = 0
        col_letter = col[0].column_letter
        for cell in col:
            if cell.value:
                max_length = max(max_length, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = max_length + 2

    f = BytesIO()
    wb.save(f)
    f.seek(0)

    return send_file(f, as_attachment=True, download_name="Estacionamiento - Usuarios registrados - FI UAEMex.xlsx")

# -------- Página de estadísticas --------
@app.route('/estadisticas')
def estadisticas():
    if 'rol' in session and session['rol'] == 'administrativo':
        conexion = obtener_conexion()
        cursor = conexion.cursor()

        cursor.execute("SELECT COUNT(*) FROM usuarios")
        total_usuarios = cursor.fetchone()[0]

        cursor.execute("SELECT tipo_usuario, COUNT(*) FROM usuarios GROUP BY tipo_usuario")
        tipos = dict(cursor.fetchall())
        estudiantes = tipos.get('estudiante', 0)
        administrativos = tipos.get('administrativo', 0)
        invitados = tipos.get('invitado', 0)

        cursor.execute("SELECT COUNT(*) FROM lugares_estacionamiento WHERE estado='ocupado'")
        ocupados = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM lugares_estacionamiento")
        total_lugares = cursor.fetchone()[0]

        cursor.execute("""
            SELECT AVG(
                EXTRACT(DAY FROM (fecha_hora_salida - fecha_hora_entrada)) * 24 +
                EXTRACT(HOUR FROM (fecha_hora_salida - fecha_hora_entrada)) +
                EXTRACT(MINUTE FROM (fecha_hora_salida - fecha_hora_entrada)) / 60 +
                EXTRACT(SECOND FROM (fecha_hora_salida - fecha_hora_entrada)) / 3600
            )
            FROM reservas
            WHERE fecha_hora_salida IS NOT NULL
        """)
        tiempo_promedio = cursor.fetchone()[0] or 0

        cursor.close()
        conexion.close()

        return render_template(
            'estadisticas.html',
            total_usuarios=total_usuarios,
            estudiantes=estudiantes,
            administrativos=administrativos,
            invitados=invitados,
            ocupados=ocupados,
            total_lugares=total_lugares,
            tiempo_promedio=round(tiempo_promedio, 2)
        )
    return redirect(url_for('inicio'))

# -------- API para obtener los datos en formato JSON --------
@app.route('/api/estacionamiento')
def api_estacionamiento():
    datos = cargar_estacionamiento()
    return jsonify(datos)

# -------- Cerrar sesión --------
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('inicio'))

# -------- Iniciar la aplicación --------
if __name__ == '__main__':
    app.run(debug=True)
# Modulos/auth.py
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from database.conexion import obtener_conexion
from werkzeug.security import generate_password_hash, check_password_hash
from utils.email_utils import enviar_link_invitado, get_serializer
from utils.helpers import obtener_id_usuario_sesion, normalizar
from utils.config import Config
from itsdangerous import SignatureExpired, BadTimeSignature
import oracledb
import secrets
import re
from datetime import datetime

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/')
def inicio():
    return render_template('inicio_sesion.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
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
                return redirect(url_for('dashboards.dashboard_admin'))
            elif tipo == 'invitado':
                return redirect(url_for('dashboards.dashboard_invitado'))
            elif tipo == 'profesor':
                return redirect(url_for('dashboards.dashboard_profesor'))
            else:
                return redirect(url_for('dashboards.dashboard_alumno'))
        else:
            return render_template(
                'inicio_sesion.html',
                error='Número de cuenta, correo institucional o contraseña incorrectos.'
            )
    
    return render_template('inicio_sesion.html')

@auth_bp.route('/registro', methods=['GET', 'POST'])
def registro():
    if request.method == 'POST':
        nombre = request.form.get('nombre')
        cuenta = request.form.get('cuenta')
        correo = request.form.get('correo')
        contrasena = request.form.get('contraseña')
        confirmar = request.form.get('confirmar')
        
        # Validaciones básicas
        if not all([nombre, cuenta, correo, contrasena, confirmar]):
            flash('Todos los campos son obligatorios', 'danger')
            return render_template('registro.html')
        
        if contrasena != confirmar:
            flash('Las contraseñas no coinciden', 'danger')
            return render_template('registro.html')
        
        # Validar formato de cuenta (solo números)
        if not cuenta.isdigit():
            flash('El número de cuenta debe contener solo números', 'danger')
            return render_template('registro.html')
        
        # Validar formato de correo
        if not re.match(r'^[a-zA-Z0-9._%+-]+@uaemex\.mx$', correo):
            flash('El correo debe ser institucional (@uaemex.mx)', 'danger')
            return render_template('registro.html')
        
        conexion = obtener_conexion()
        if not conexion:
            flash('Error de conexión con la base de datos', 'danger')
            return render_template('registro.html')
        
        cursor = conexion.cursor()
        
        try:
            # Verificar si la cuenta o correo ya existen
            cursor.execute("""
                SELECT numero_cuenta, correo_institucional 
                FROM usuarios 
                WHERE numero_cuenta = :cuenta OR correo_institucional = :correo
            """, {'cuenta': cuenta, 'correo': correo})
            
            if cursor.fetchone():
                flash('El número de cuenta o correo ya están registrados', 'danger')
                cursor.close()
                conexion.close()
                return render_template('registro.html')
            
            # Insertar nuevo usuario (tipo 'estudiante' por defecto)
            hashed_password = generate_password_hash(contrasena)
            cursor.execute("""
                INSERT INTO usuarios (numero_cuenta, nombre, correo_institucional, contrasena, tipo_usuario)
                VALUES (:cuenta, :nombre, :correo, :contrasena, 'estudiante')
            """, {
                'cuenta': cuenta,
                'nombre': nombre,
                'correo': correo,
                'contrasena': hashed_password
            })
            
            conexion.commit()
            flash('Registro exitoso. Ahora puedes iniciar sesión.', 'success')
            return redirect(url_for('auth.inicio'))
            
        except oracledb.Error as e:
            flash(f'Error al registrar: {e}', 'danger')
            return render_template('registro.html')
        finally:
            cursor.close()
            conexion.close()
    
    return render_template('registro.html')

@auth_bp.route('/restablecer_contrasena', methods=['GET', 'POST'])
def restablecer_contrasena():
    if request.method == 'POST':
        correo = request.form.get('correo')
        
        if not correo:
            flash('Por favor, introduce tu correo institucional', 'danger')
            return render_template('restablecer_contrasena.html')
        
        conexion = obtener_conexion()
        if not conexion:
            flash('Error de conexión con la base de datos', 'danger')
            return render_template('restablecer_contrasena.html')
        
        cursor = conexion.cursor()
        
        try:
            # Verificar si el correo existe
            cursor.execute("""
                SELECT numero_cuenta FROM usuarios 
                WHERE correo_institucional = :correo
            """, {'correo': correo})
            
            usuario = cursor.fetchone()
            
            if usuario:
                # Generar nueva contraseña temporal
                nueva_contrasena = secrets.token_urlsafe(8)
                hashed_password = generate_password_hash(nueva_contrasena)
                
                # Actualizar contraseña
                cursor.execute("""
                    UPDATE usuarios 
                    SET contrasena = :contrasena 
                    WHERE correo_institucional = :correo
                """, {'contrasena': hashed_password, 'correo': correo})
                
                conexion.commit()
                
                flash('Se ha enviado un correo con la nueva contraseña.', 'success')
                return redirect(url_for('auth.inicio'))
            else:
                flash('El correo no está registrado en el sistema', 'danger')
                return render_template('restablecer_contrasena.html')
                
        except oracledb.Error as e:
            flash(f'Error al restablecer contraseña: {e}', 'danger')
            return render_template('restablecer_contrasena.html')
        finally:
            cursor.close()
            conexion.close()
    
    return render_template('restablecer_contrasena.html')

@auth_bp.route('/invitado')
def invitado():
    return render_template('registro_invitado.html')

@auth_bp.route('/registrar_invitado', methods=['POST'])
def registrar_invitado():
    # USANDO LOS MISMOS NOMBRES QUE EN TU CÓDIGO ORIGINAL
    nombre = request.form.get('nombre', '').strip()
    correo = request.form.get('correo', '').strip()
    
    # DEBUG
    print(f"DEBUG AUTH: Nombre recibido: '{nombre}'")
    print(f"DEBUG AUTH: Correo recibido: '{correo}'")
    
    if not nombre or not correo:
        flash("Nombre completo y correo electrónico son obligatorios.", "danger")
        return redirect(url_for('auth.invitado'))
    
    # Validación de correo
    if '@' not in correo or '.' not in correo:
        flash("Por favor, ingresa un correo electrónico válido.", "danger")
        return redirect(url_for('auth.invitado'))
    
    try:
        # Generar token (igual que en el código original)
        payload_data = {'nombre': nombre, 'correo': correo}
        s = get_serializer()
        token_acceso = s.dumps(payload_data)
        
        # Generar enlace (IMPORTANTE: _external=True para URL completa)
        link_dashboard = url_for('auth.acceso_invitado_token', token=token_acceso, _external=True)
        
        print(f"DEBUG AUTH: Token generado: {token_acceso}")
        print(f"DEBUG AUTH: Enlace generado: {link_dashboard}")
        
        # Enviar correo
        if enviar_link_invitado(correo, nombre, link_dashboard):
            flash("El enlace de acceso temporal ha sido enviado a tu correo. Revísalo.", "success")
            return redirect(url_for('auth.invitado'))
        else:
            flash("Error al enviar el correo. Verifica tu correo electrónico.", "danger")
            return redirect(url_for('auth.invitado'))
            
    except Exception as e:
        print(f"ERROR AUTH en registrar_invitado: {str(e)}")
        flash(f"Error al procesar la solicitud: {str(e)}", "danger")
        return redirect(url_for('auth.invitado'))

@auth_bp.route('/acceso_invitado/<token>')
def acceso_invitado_token(token):
    s = get_serializer()
    
    print(f"DEBUG: Token recibido: {token}")
    
    try:
        payload_data = s.loads(
            token, 
            max_age=Config.TOKEN_EXPIRATION_SECONDS
        )
        
        nombre_invitado = payload_data['nombre']
        correo_invitado = payload_data['correo']
        
        num_invitado_ficticio = f"INV_TOKEN_{secrets.token_hex(4).upper()}"
        
        session['rol'] = 'invitado'
        session['nombre'] = nombre_invitado
        session['numero_cuenta'] = num_invitado_ficticio
        session['correo_institucional'] = correo_invitado

        flash(f"Bienvenido, {nombre_invitado}. Acceso temporal concedido.", "success")
        return redirect(url_for('dashboards.dashboard_invitado'))
        
    except SignatureExpired:
        print("DEBUG: Token expirado")
        flash("El enlace de acceso ha expirado. Por favor, solicita uno nuevo.", "danger")
        return redirect(url_for('auth.inicio'))
        
    except BadTimeSignature:
        print("DEBUG: Token inválido")
        flash("El enlace de acceso no es válido o ha sido manipulado.", "danger")
        return redirect(url_for('auth.inicio'))
    
    except Exception as e:
        print(f"DEBUG: Error al procesar token: {str(e)}")
        flash(f"Error de acceso: {str(e)}", "danger")
        return redirect(url_for('auth.inicio'))

@auth_bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth.inicio'))
# Modulos/auth.py - VERSIÓN CENTRO COMERCIAL "PLAZA MAYOR" - CORREGIDO
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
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

@auth_bp.route('/')
def inicio():
    return render_template('inicio_sesion.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        correo = request.form['usuario']  # Ahora se espera el correo electrónico
        contrasena = request.form['contraseña']

        conexion = obtener_conexion()
        if not conexion:
            return render_template('inicio_sesion.html', error='Error de conexión con la base de datos')

        cursor = conexion.cursor()
        
        # =============================================
        # 1. PRIMERO BUSCAR EN ADMINISTRADORES POR CORREO
        # =============================================
        cursor.execute("""
            SELECT id_administrador, nombre, usuario, password_hash, 'administrador' as tipo
            FROM administradores 
            WHERE correo_electronico = :correo AND activo = 'S'
        """, {'correo': correo})

        fila = cursor.fetchone()
        
        if fila:
            # Es un administrador
            if check_password_hash(fila[3], contrasena):
                session['rol'] = 'administrador'
                session['nombre'] = fila[1]
                session['id_administrador'] = fila[0]
                session['correo'] = correo
                
                cursor.close()
                conexion.close()
                flash('¡Bienvenido Administrador!', 'success')
                return redirect(url_for('dashboards.dashboard_admin'))
            else:
                cursor.close()
                conexion.close()
                return render_template('inicio_sesion.html', 
                                     error='Contraseña incorrecta para administrador.')
        
        # =============================================
        # 2. Si no es administrador, buscar en CLIENTES por correo
        # =============================================
        cursor.execute("""
            SELECT id_cliente, nombre, correo_electronico, contrasena, tipo_cliente
            FROM clientes 
            WHERE correo_electronico = :correo
        """, {'correo': correo})
        
        fila = cursor.fetchone()
        
        if fila:
            if check_password_hash(fila[3], contrasena):
                tipo_cliente = fila[4]
                session['rol'] = tipo_cliente
                session['nombre'] = fila[1]
                session['id_cliente'] = fila[0]
                session['correo'] = fila[2]
                session['tipo_cliente'] = tipo_cliente
                
                cursor.close()
                conexion.close()
                
                flash(f'¡Bienvenido {fila[1]}!', 'success')
                
                # Redirigir según tipo de cliente
                if tipo_cliente == 'regular':
                    return redirect(url_for('dashboards.dashboard_cliente'))
                elif tipo_cliente == 'preferente':
                    return redirect(url_for('dashboards.dashboard_preferente'))
                elif tipo_cliente == 'discapacitado':
                    return redirect(url_for('dashboards.dashboard_discapacitado'))
                else:
                    # Si no reconoce el tipo, ir al dashboard cliente por defecto
                    return redirect(url_for('dashboards.dashboard_cliente'))
            else:
                cursor.close()
                conexion.close()
                return render_template('inicio_sesion.html',
                                     error='Contraseña incorrecta para cliente.')
        
        cursor.close()
        conexion.close()
        
        # =============================================
        # 3. Si no coincide nada
        # =============================================
        return render_template(
            'inicio_sesion.html',
            error='Correo electrónico o contraseña incorrectos.'
        )
    
    return render_template('inicio_sesion.html')

@auth_bp.route('/registro', methods=['GET', 'POST'])
def registro():
    if request.method == 'POST':
        nombre = request.form.get('nombre')
        correo = request.form.get('correo')
        telefono = request.form.get('telefono')
        placa = request.form.get('placa')
        tipo_vehiculo = request.form.get('tipo_vehiculo')
        contrasena = request.form.get('contraseña')
        confirmar = request.form.get('confirmar')
        
        # Validaciones básicas
        if not all([nombre, correo, contrasena, confirmar]):
            flash('Nombre, correo y contraseña son obligatorios', 'danger')
            return render_template('registro.html')
        
        if contrasena != confirmar:
            flash('Las contraseñas no coinciden', 'danger')
            return render_template('registro.html')
        
        # Validar formato de correo (centro comercial acepta cualquier correo)
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', correo):
            flash('Ingresa un correo electrónico válido', 'danger')
            return render_template('registro.html')
        
        # Validar tipo de vehículo
        if tipo_vehiculo and tipo_vehiculo not in ['auto', 'moto', 'camion_carga']:
            flash('Tipo de vehículo no válido', 'danger')
            return render_template('registro.html')
        
        conexion = obtener_conexion()
        if not conexion:
            flash('Error de conexión a la base de datos', 'danger')
            return render_template('registro.html')
        
        cursor = conexion.cursor()
        
        try:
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
            
            # Insertar nuevo cliente (tipo 'regular' por defecto)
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
                'telefono': telefono,
                'placa': placa,
                'tipo_vehiculo': tipo_vehiculo or 'auto'
            })
            
            conexion.commit()
            
            # Enviar correo de bienvenida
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
                print(f"Error enviando correo de bienvenida: {e}")
            
            flash('¡Registro exitoso! Ahora puedes iniciar sesión.', 'success')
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
            flash('Por favor, introduce tu correo electrónico', 'danger')
            return render_template('restablecer_contrasena.html')
        
        conexion = obtener_conexion()
        if not conexion:
            flash('Error de conexión a la base de datos', 'danger')
            return render_template('restablecer_contrasena.html')
        
        cursor = conexion.cursor()
        
        try:
            # Verificar si el correo existe en clientes
            cursor.execute("""
                SELECT id_cliente, nombre FROM clientes 
                WHERE correo_electronico = :correo
            """, {'correo': correo})
            
            cliente = cursor.fetchone()
            
            if cliente:
                # Generar nueva contraseña temporal
                nueva_contrasena = secrets.token_urlsafe(8)
                hashed_password = generate_password_hash(nueva_contrasena)
                
                # Actualizar contraseña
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
                    flash(f'Contraseña restablecida. Nueva contraseña: {nueva_contrasena}. No se pudo enviar el correo.', 'warning')
                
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
    nombre = request.form.get('nombre', '').strip()
    correo = request.form.get('correo', '').strip()
    
    # DEBUG
    print(f"DEBUG AUTH: Nombre recibido: '{nombre}'")
    print(f"DEBUG AUTH: Correo recibido: '{correo}'")
    
    if not nombre or not correo:
        flash("Nombre completo y correo electrónico son obligatorios.", "danger")
        return redirect(url_for('auth.invitado'))
    
    # Validación de correo
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', correo):
        flash("Por favor, ingresa un correo electrónico válido.", "danger")
        return redirect(url_for('auth.invitado'))
    
    try:
        # Verificar que el correo no sea de un administrador o cliente registrado
        conexion = obtener_conexion()
        if conexion:
            cursor = conexion.cursor()
            
            # Verificar en administradores
            cursor.execute("""
                SELECT 1 FROM administradores WHERE correo_electronico = :correo
            """, {'correo': correo})
            
            if cursor.fetchone():
                flash("Este correo está registrado como administrador. Por favor, inicia sesión.", "warning")
                cursor.close()
                conexion.close()
                return redirect(url_for('auth.invitado'))
            
            # Verificar en clientes
            cursor.execute("""
                SELECT 1 FROM clientes WHERE correo_electronico = :correo
            """, {'correo': correo})
            
            if cursor.fetchone():
                flash("Este correo ya está registrado. Por favor, inicia sesión.", "warning")
                cursor.close()
                conexion.close()
                return redirect(url_for('auth.invitado'))
            
            cursor.close()
            conexion.close()
        
        # Generar token
        payload_data = {'nombre': nombre, 'correo': correo}
        s = get_serializer()
        token_acceso = s.dumps(payload_data)
        
        # Generar enlace
        link_dashboard = url_for('auth.acceso_invitado_token', token=token_acceso, _external=True)
        
        print(f"DEBUG AUTH: Token generado: {token_acceso}")
        print(f"DEBUG AUTH: Enlace generado: {link_dashboard}")
        
        # Enviar correo
        if enviar_correo_invitado(correo, nombre, link_dashboard):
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
        
        # Para invitados, crear un ID temporal y rol
        num_invitado_ficticio = f"INV_{secrets.token_hex(4).upper()}"
        
        session['rol'] = 'invitado'
        session['nombre'] = nombre_invitado
        session['correo'] = correo_invitado
        session['id_temporal'] = num_invitado_ficticio

        flash(f"¡Bienvenido, {nombre_invitado}! Acceso temporal concedido por 30 minutos.", "success")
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
    flash('Has cerrado sesión exitosamente', 'success')
    return redirect(url_for('auth.inicio'))
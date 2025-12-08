# Modulos/admin.py
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, jsonify, session, current_app
from database.conexion import obtener_conexion
from utils.helpers import formatear_fecha
from io import BytesIO
import oracledb
from datetime import datetime
from contextlib import contextmanager
from functools import wraps

# para hashing de contraseñas
from werkzeug.security import generate_password_hash, check_password_hash

admin_bp = Blueprint('admin', __name__)

# ---------------------------
# Helpers / utilidades
# ---------------------------
def is_admin_session():
    return session.get('rol') == 'administrador'

def admin_redirect():
    flash('Acceso denegado. Solo administradores pueden ver esta página.', 'danger')
    return redirect(url_for('auth.inicio'))

def log_exc(msg, exc=None):
    if exc:
        current_app.logger.exception(msg)
    else:
        current_app.logger.error(msg)

@contextmanager
def db_ctx():
    """Context manager que abre conexión y cursor, y garantiza cierre."""
    conn = obtener_conexion()
    if not conn:
        yield (None, None)
        return
    cur = conn.cursor()
    try:
        yield (conn, cur)
    finally:
        try:
            cur.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

def format_tarifa_row(f):
    return {
        'id_tarifa': f[0],
        'tipo_vehiculo': f[1],
        'primera_hora': float(f[2]) if f[2] is not None else None,
        'horas_siguientes': float(f[3]) if f[3] is not None else None,
        'maximo_diario': float(f[4]) if f[4] is not None else None,
        'porcentaje_descuento_tienda': float(f[5]) if f[5] is not None else 0.0,
        'vigente_desde': formatear_fecha(f[6]) if f[6] else 'N/A',
        'vigente_hasta': formatear_fecha(f[7]) if f[7] else 'N/A',
        'activo': 'S' if f[8] == 'S' else 'N'
    }

def fetch_registros_summary(cursor, limit=None):
    q = """
        SELECT r.id_registro, c.nombre, l.numero_lugar, r.placa_vehiculo, r.hora_entrada, r.estado, r.monto_pagar, r.metodo_pago
        FROM registros_estacionamiento r
        LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
        JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
        ORDER BY r.hora_entrada DESC
    """
    if limit:
        q += f" FETCH FIRST {int(limit)} ROWS ONLY"
    cursor.execute(q)
    return cursor.fetchall()

# ---------------------------
# Decorador para checar admin
# ---------------------------
def admin_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not is_admin_session():
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
                return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403
            flash('Acceso denegado. Solo administradores pueden ver esta página.', 'danger')
            return redirect(url_for('auth.inicio'))
        return view_func(*args, **kwargs)
    return wrapper

# ---------------------------
# Rutas
# ---------------------------
@admin_bp.route('/tabla_registros')
@admin_required
def tabla_registros():
    with db_ctx() as (conn, cursor):
        if conn is None:
            flash('Error de conexión a la base de datos', 'danger')
            return render_template('administrador/tabla_registros.html', registros=[])
        try:
            cursor.execute("""
                SELECT 
                    r.id_registro,
                    c.nombre as nombre_cliente,
                    c.correo_electronico,
                    c.tipo_cliente,
                    l.numero_lugar,
                    l.tipo_lugar,
                    l.zona,
                    r.placa_vehiculo,
                    r.tipo_vehiculo,
                    r.hora_entrada,
                    r.hora_salida,
                    r.tiempo_total_minutos,
                    r.monto_total,
                    r.monto_descuento,
                    r.monto_pagar,
                    r.metodo_pago,
                    r.tienda_validadora,
                    r.porcentaje_descuento_aplicado,
                    r.estado,
                    r.observaciones
                FROM registros_estacionamiento r
                LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
                JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
                ORDER BY r.hora_entrada DESC
            """)
            regs = cursor.fetchall()
            registros_formateados = []
            for registro in regs:
                registros_formateados.append({
                    'id_registro': registro[0],
                    'nombre_cliente': registro[1] or 'Cliente no registrado',
                    'correo_cliente': registro[2] or 'N/A',
                    'tipo_cliente': registro[3] or 'regular',
                    'numero_lugar': registro[4],
                    'tipo_lugar': registro[5],
                    'zona': registro[6],
                    'placa_vehiculo': registro[7],
                    'tipo_vehiculo': registro[8],
                    'hora_entrada': formatear_fecha(registro[9]) if registro[9] else 'N/A',
                    'hora_salida': formatear_fecha(registro[10]) if registro[10] else 'En curso',
                    'tiempo_total': f"{registro[11]} min" if registro[11] else 'N/A',
                    'monto_total': f"${registro[12]:,.2f}" if registro[12] else '$0.00',
                    'monto_descuento': f"${registro[13]:,.2f}" if registro[13] else '$0.00',
                    'monto_pagar': f"${registro[14]:,.2f}" if registro[14] else '$0.00',
                    'metodo_pago': registro[15] or 'pendiente',
                    'tienda_validadora': registro[16] or 'N/A',
                    'descuento_aplicado': f"{registro[17]*100:.0f}%" if registro[17] else '0%',
                    'estado': registro[18],
                    'observaciones': registro[19] or ''
                })
            return render_template('administrador/tabla_registros.html', registros=registros_formateados)
        except oracledb.Error as e:
            log_exc("Error al obtener registros", e)
            flash(f'Error al obtener registros: {e}', 'danger')
            return render_template('administrador/tabla_registros.html', registros=[])

@admin_bp.route('/eliminar_registro/<int:id_registro>')
@admin_required
def eliminar_registro(id_registro):
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.tabla_registros'))
        try:
            cursor.execute("""
                SELECT l.numero_lugar, r.estado 
                FROM registros_estacionamiento r
                JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
                WHERE r.id_registro = :id
            """, {'id': id_registro})
            resultado = cursor.fetchone()

            if not resultado:
                flash('Registro no encontrado', 'danger')
                return redirect(url_for('admin.tabla_registros'))

            numero_lugar, estado = resultado
            cursor.execute("DELETE FROM registros_estacionamiento WHERE id_registro = :id", {'id': id_registro})
            if estado == 'activo':
                cursor.execute("UPDATE lugares_estacionamiento SET estado = 'libre' WHERE numero_lugar = :num", {'num': numero_lugar})
            conexion.commit()
            flash(f'Registro {id_registro} eliminado correctamente.', 'success')
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error eliminando registro", e)
            flash(f'Error al eliminar registro: {e}', 'danger')
    return redirect(url_for('admin.tabla_registros'))

# ---------------------------
# Clientes
# ---------------------------
@admin_bp.route('/tabla_clientes')
@admin_required
def tabla_clientes():
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return render_template('administrador/tabla_usuarios.html', clientes=[])
        try:
            cursor.execute("""
                SELECT id_cliente, nombre, correo_electronico, tipo_cliente, telefono, placa_vehiculo, tipo_vehiculo, fecha_registro
                FROM clientes
                ORDER BY fecha_registro DESC
            """)
            filas = cursor.fetchall()
            clientes = []
            for c in filas:
                clientes.append({
                    'id_cliente': c[0],
                    'nombre': c[1],
                    'correo_electronico': c[2],
                    'tipo_cliente': c[3],
                    'telefono': c[4] or 'N/A',
                    'placa_vehiculo': c[5] or 'N/A',
                    'tipo_vehiculo': c[6] or 'auto',
                    'fecha_registro': formatear_fecha(c[7]) if c[7] else 'N/A'
                })
            return render_template('administrador/tabla_usuarios.html', clientes=clientes)
        except oracledb.Error as e:
            log_exc("Error al obtener clientes", e)
            flash(f'Error al obtener clientes: {e}', 'danger')
            return render_template('administrador/tabla_usuarios.html', clientes=[])

@admin_bp.route('/editar_cliente/<int:id>', methods=['GET'])
@admin_required
def editar_cliente(id):
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.tabla_clientes'))
        try:
            cursor.execute("""
                SELECT id_cliente, nombre, correo_electronico, tipo_cliente, telefono, placa_vehiculo, tipo_vehiculo
                FROM clientes
                WHERE id_cliente = :id
            """, {'id': id})
            cliente = cursor.fetchone()
            if not cliente:
                flash('Cliente no encontrado', 'danger')
                return redirect(url_for('admin.tabla_clientes'))
            cliente_dict = {
                'id_cliente': cliente[0],
                'nombre': cliente[1],
                'correo_electronico': cliente[2],
                'tipo_cliente': cliente[3],
                'telefono': cliente[4] or '',
                'placa_vehiculo': cliente[5] or '',
                'tipo_vehiculo': cliente[6] or 'auto'
            }
            return render_template('administrador/editar_cliente.html', cliente=cliente_dict)
        except oracledb.Error as e:
            log_exc("Error obteniendo cliente", e)
            flash(f'Error al obtener cliente: {e}', 'danger')
            return redirect(url_for('admin.tabla_clientes'))

@admin_bp.route('/actualizar_cliente/<int:id>', methods=['POST'])
@admin_required
def actualizar_cliente(id):
    nombre = request.form.get('nombre')
    correo = request.form.get('correo')
    tipo_cliente = request.form.get('tipo_cliente')
    telefono = request.form.get('telefono')
    placa = request.form.get('placa')
    tipo_vehiculo = request.form.get('tipo_vehiculo')
    contrasena = request.form.get('contrasena')

    if not all([nombre, correo, tipo_cliente]):
        flash('Nombre, correo y tipo de cliente son obligatorios', 'danger')
        return redirect(url_for('admin.editar_cliente', id=id))

    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.tabla_clientes'))
        try:
            cursor.execute("SELECT id_cliente FROM clientes WHERE correo_electronico = :correo AND id_cliente != :id", {'correo': correo, 'id': id})
            if cursor.fetchone():
                flash('El correo ya está registrado por otro cliente', 'danger')
                return redirect(url_for('admin.editar_cliente', id=id))

            update_query = """
                UPDATE clientes 
                SET nombre = :nombre, 
                    correo_electronico = :correo,
                    tipo_cliente = :tipo_cliente,
                    telefono = :telefono,
                    placa_vehiculo = :placa,
                    tipo_vehiculo = :tipo_vehiculo
            """
            
            params = {
                'nombre': nombre,
                'correo': correo,
                'tipo_cliente': tipo_cliente,
                'telefono': telefono,
                'placa': placa,
                'tipo_vehiculo': tipo_vehiculo or 'auto',
                'id': id
            }
            
            # Si se proporciona una nueva contraseña, actualizarla
            if contrasena and contrasena.strip():
                password_hash = generate_password_hash(contrasena, method='pbkdf2:sha256', salt_length=16)
                update_query += ", contrasena = :contrasena"
                params['contrasena'] = password_hash
            
            update_query += " WHERE id_cliente = :id"
            
            cursor.execute(update_query, params)
            conexion.commit()
            flash('Cliente actualizado exitosamente', 'success')
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error actualizando cliente", e)
            flash(f'Error al actualizar cliente: {e}', 'danger')
    return redirect(url_for('admin.tabla_clientes'))

@admin_bp.route('/eliminar_cliente/<int:id>')
@admin_required
def eliminar_cliente(id):
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.tabla_clientes'))
        try:
            cursor.execute("SELECT nombre FROM clientes WHERE id_cliente = :id", {'id': id})
            cliente = cursor.fetchone()
            if not cliente:
                flash('Cliente no encontrado', 'danger')
                return redirect(url_for('admin.tabla_clientes'))
            nombre_cliente = cliente[0]
            cursor.execute("SELECT COUNT(*) FROM registros_estacionamiento WHERE id_cliente = :id AND estado = 'activo'", {'id': id})
            registros_activos = cursor.fetchone()[0]
            if registros_activos > 0:
                flash(f'No se puede eliminar el cliente {nombre_cliente} porque tiene registros activos', 'danger')
                return redirect(url_for('admin.tabla_clientes'))
            cursor.execute("DELETE FROM clientes WHERE id_cliente = :id", {'id': id})
            conexion.commit()
            flash(f'Cliente {nombre_cliente} eliminado exitosamente', 'success')
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error eliminando cliente", e)
            flash(f'Error al eliminar cliente: {e}', 'danger')
    return redirect(url_for('admin.tabla_clientes'))

# ---------------------------
# Crear clientes por administrador (formulario tradicional)
# ---------------------------
@admin_bp.route('/nuevo_cliente', methods=['GET', 'POST'])
@admin_required
def nuevo_cliente():
    if request.method == 'GET':
        return render_template('administrador/nuevo_cliente.html')

    nombre = request.form.get('nombre', '').strip()
    correo = request.form.get('correo', '').strip().lower()
    contrasena = request.form.get('contrasena')
    tipo_cliente = request.form.get('tipo_cliente', 'regular').strip().lower()
    telefono = request.form.get('telefono', '').strip()
    placa = request.form.get('placa', '').strip()
    tipo_vehiculo = request.form.get('tipo_vehiculo', 'auto').strip().lower()

    # Validaciones
    if not nombre or not correo or not contrasena or tipo_cliente not in ('regular', 'preferente', 'discapacitado'):
        flash('Nombre, correo, contraseña y tipo de cliente válidos son obligatorios.', 'danger')
        return redirect(url_for('admin.nuevo_cliente'))

    # Hashear la contraseña
    password_hash = generate_password_hash(contrasena, method='pbkdf2:sha256', salt_length=16)

    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.tabla_clientes'))
        try:
            # Comprobar correo único
            cursor.execute("SELECT id_cliente FROM clientes WHERE correo_electronico = :correo", {'correo': correo})
            if cursor.fetchone():
                flash('El correo ya está registrado', 'danger')
                return redirect(url_for('admin.nuevo_cliente'))

            # Insertar
            cursor.execute("""
                INSERT INTO clientes (nombre, correo_electronico, contrasena, tipo_cliente, telefono, placa_vehiculo, tipo_vehiculo, fecha_registro)
                VALUES (:nombre, :correo, :contrasena, :tipo_cliente, :telefono, :placa, :tipo_vehiculo, SYSDATE)
            """, {
                'nombre': nombre,
                'correo': correo,
                'contrasena': password_hash,
                'tipo_cliente': tipo_cliente,
                'telefono': telefono or None,
                'placa': placa or None,
                'tipo_vehiculo': tipo_vehiculo or 'auto'
            })
            conexion.commit()
            
            flash(f'Cliente "{nombre}" creado correctamente.', 'success')
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error creando cliente", e)
            flash(f'Error al crear cliente: {e}', 'danger')

    return redirect(url_for('admin.tabla_clientes'))

# ---------------------------
# Crear clientes por API (para AJAX desde tabla_clientes.html)
# ---------------------------
@admin_bp.route('/api/crear_cliente', methods=['POST'])
@admin_required
def api_crear_cliente():
    """Endpoint para crear cliente vía AJAX (para formularios en tabla_clientes)"""
    data = request.get_json()
    
    if not data:
        return jsonify({'success': False, 'message': 'No se recibieron datos'}), 400
    
    nombre = data.get('nombre', '').strip()
    correo = data.get('correo', '').strip().lower()
    contrasena = data.get('contrasena')
    tipo_cliente = data.get('tipo_cliente', 'regular').strip().lower()
    telefono = data.get('telefono', '').strip()
    placa = data.get('placa', '').strip()
    tipo_vehiculo = data.get('tipo_vehiculo', 'auto').strip().lower()
    
    # Validaciones
    if not nombre or not correo or tipo_cliente not in ('regular', 'preferente', 'discapacitado'):
        return jsonify({'success': False, 'message': 'Nombre, correo y tipo de cliente válidos son obligatorios.'}), 400
    
    # Si no se proporciona contraseña, generamos una temporal
    if not contrasena:
        import random
        import string
        contrasena = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
        contraseña_generada = contrasena
    else:
        contraseña_generada = None
    
    # Hashear la contraseña
    password_hash = generate_password_hash(contrasena, method='pbkdf2:sha256', salt_length=16)
    
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            return jsonify({'success': False, 'message': 'Error de conexión a la base de datos'}), 500
        
        try:
            # Comprobar correo único
            cursor.execute("SELECT id_cliente FROM clientes WHERE correo_electronico = :correo", {'correo': correo})
            if cursor.fetchone():
                return jsonify({'success': False, 'message': 'El correo ya está registrado'}), 400
            
            # Comprobar placa única si se proporciona
            if placa:
                cursor.execute("SELECT id_cliente FROM clientes WHERE placa_vehiculo = :placa", {'placa': placa})
                if cursor.fetchone():
                    return jsonify({'success': False, 'message': 'La placa ya está registrada por otro cliente'}), 400
            
            # Insertar
            cursor.execute("""
                INSERT INTO clientes (nombre, correo_electronico, contrasena, tipo_cliente, telefono, placa_vehiculo, tipo_vehiculo, fecha_registro)
                VALUES (:nombre, :correo, :contrasena, :tipo_cliente, :telefono, :placa, :tipo_vehiculo, SYSDATE)
            """, {
                'nombre': nombre,
                'correo': correo,
                'contrasena': password_hash,
                'tipo_cliente': tipo_cliente,
                'telefono': telefono or None,
                'placa': placa or None,
                'tipo_vehiculo': tipo_vehiculo or 'auto'
            })
            conexion.commit()
            
            # Obtener el ID del cliente creado
            cursor.execute("SELECT id_cliente FROM clientes WHERE correo_electronico = :correo", {'correo': correo})
            cliente_creado = cursor.fetchone()
            cliente_id = cliente_creado[0] if cliente_creado else None
            
            response = {
                'success': True, 
                'message': f'Cliente "{nombre}" creado correctamente.',
                'id_cliente': cliente_id
            }
            
            if contraseña_generada:
                response['contrasena_temporal'] = contraseña_generada
            
            return jsonify(response), 201
            
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error creando cliente (API)", e)
            return jsonify({'success': False, 'message': f'Error al crear cliente: {str(e)}'}), 500

# ---------------------------
# Administradores - GESTIÓN COMPLETA (CORREGIDO PARA FORMULARIO EN LA MISMA PÁGINA)
# ---------------------------
@admin_bp.route('/tabla_administradores')
@admin_required
def tabla_administradores():
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return render_template('administrador/tabla_administradores.html', administradores=[])
        try:
            cursor.execute("""
                SELECT id_administrador, nombre, correo_electronico, telefono, fecha_registro, activo
                FROM administradores
                ORDER BY fecha_registro DESC
            """)
            administradores = []
            for admin in cursor.fetchall():
                administradores.append({
                    'id_administrador': admin[0],
                    'nombre': admin[1],
                    'correo_electronico': admin[2],
                    'telefono': admin[3] or 'N/A',
                    'fecha_registro': formatear_fecha(admin[4]) if admin[4] else 'N/A',
                    'activo': 'Sí' if admin[5] == 'S' else 'No'
                })
            return render_template('administrador/tabla_administradores.html', administradores=administradores)
        except oracledb.Error as e:
            log_exc("Error listando administradores", e)
            flash(f'Error al obtener administradores: {e}', 'danger')
            return render_template('administrador/tabla_administradores.html', administradores=[])

# NUEVA FUNCIÓN CORREGIDA - SOLO MANEJA POST DESDE EL FORMULARIO EN tabla_administradores.html
@admin_bp.route('/nuevo_administrador', methods=['POST'])
@admin_required
def nuevo_administrador():
    """Maneja el formulario de creación de administradores desde tabla_administradores.html"""
    
    # Obtener datos del formulario
    nombre = request.form.get('nombre', '').strip()
    correo = request.form.get('correo', '').strip().lower()
    telefono = request.form.get('telefono', '').strip()
    contrasena = request.form.get('contrasena')
    confirmar_contrasena = request.form.get('confirmar_contrasena')
    # NOTA: El campo 'activo' ya no se recibe del formulario, siempre será 'S'
    
    # Validaciones básicas - TODOS los campos obligatorios incluyendo teléfono
    if not all([nombre, correo, telefono, contrasena, confirmar_contrasena]):
        flash('Todos los campos deben ser completados', 'danger')
        return redirect(url_for('admin.tabla_administradores'))
    
    # Validación de correo electrónico
    import re
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(email_pattern, correo):
        flash('Ingrese un correo electrónico válido', 'danger')
        return redirect(url_for('admin.tabla_administradores'))
    
    # Validación de teléfono (formato básico: al menos 8 dígitos)
    phone_pattern = r'^[\d\s\-\+\(\)]{8,20}$'
    if not re.match(phone_pattern, telefono):
        flash('Ingrese un número de teléfono válido (mínimo 8 dígitos)', 'danger')
        return redirect(url_for('admin.tabla_administradores'))
    
    if contrasena != confirmar_contrasena:
        flash('Las contraseñas no coinciden', 'danger')
        return redirect(url_for('admin.tabla_administradores'))
    
    if len(contrasena) < 6:
        flash('La contraseña debe tener al menos 6 caracteres', 'danger')
        return redirect(url_for('admin.tabla_administradores'))
    
    # Hashear la contraseña
    password_hash = generate_password_hash(contrasena, method='pbkdf2:sha256', salt_length=16)
    
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.tabla_administradores'))
        
        try:
            # Verificar que el correo no exista
            cursor.execute("SELECT id_administrador FROM administradores WHERE correo_electronico = :correo", {'correo': correo})
            if cursor.fetchone():
                flash('El correo electrónico ya está registrado', 'danger')
                return redirect(url_for('admin.tabla_administradores'))
            
            # Insertar el nuevo administrador - SIEMPRE ACTIVO ('S')
            cursor.execute("""
                INSERT INTO administradores (nombre, password_hash, correo_electronico, telefono, activo, fecha_registro)
                VALUES (:nombre, :password_hash, :correo, :telefono, 'S', SYSDATE)
            """, {
                'nombre': nombre,
                'password_hash': password_hash,
                'correo': correo,
                'telefono': telefono
            })
            
            conexion.commit()
            
            flash(f'Administrador "{nombre}" creado exitosamente.', 'success')
            
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error creando administrador", e)
            flash(f'Error al crear administrador: {e}', 'danger')
    
    return redirect(url_for('admin.tabla_administradores'))

@admin_bp.route('/editar_administrador/<int:id>', methods=['GET'])
@admin_required
def editar_administrador(id):
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.tabla_administradores'))
        
        try:
            cursor.execute("""
                SELECT id_administrador, nombre, correo_electronico, telefono, activo
                FROM administradores
                WHERE id_administrador = :id
            """, {'id': id})
            
            admin = cursor.fetchone()
            if not admin:
                flash('Administrador no encontrado', 'danger')
                return redirect(url_for('admin.tabla_administradores'))
            
            admin_dict = {
                'id_administrador': admin[0],
                'nombre': admin[1],
                'correo_electronico': admin[2],
                'telefono': admin[3] or '',
                'activo': admin[4]
            }
            
            return render_template('administrador/editar_administrador.html', admin=admin_dict)
            
        except oracledb.Error as e:
            log_exc("Error obteniendo administrador", e)
            flash(f'Error al obtener administrador: {e}', 'danger')
            return redirect(url_for('admin.tabla_administradores'))

@admin_bp.route('/actualizar_administrador/<int:id>', methods=['POST'])
@admin_required
def actualizar_administrador(id):
    nombre = request.form.get('nombre', '').strip()
    correo = request.form.get('correo', '').strip().lower()
    telefono = request.form.get('telefono', '').strip()
    contrasena = request.form.get('contrasena')
    activo = request.form.get('activo', 'S')
    
    # Validación - TODOS los campos obligatorios
    if not all([nombre, correo, telefono]):
        flash('Nombre, correo y teléfono son obligatorios', 'danger')
        return redirect(url_for('admin.editar_administrador', id=id))
    
    # Validación de correo electrónico - CORREGIDO EL PATRÓN
    import re
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(email_pattern, correo):
        flash('Ingrese un correo electrónico válido', 'danger')
        return redirect(url_for('admin.editar_administrador', id=id))
    
    # Validación de teléfono
    phone_pattern = r'^[\d\s\-\+\(\)]{8,20}$'
    if not re.match(phone_pattern, telefono):
        flash('Ingrese un número de teléfono válido (mínimo 8 dígitos)', 'danger')
        return redirect(url_for('admin.editar_administrador', id=id))
    
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.tabla_administradores'))
        
        try:
            # Verificar que el correo no esté en uso por otro administrador
            cursor.execute("""
                SELECT id_administrador FROM administradores 
                WHERE correo_electronico = :correo AND id_administrador != :id
            """, {'correo': correo, 'id': id})
            
            if cursor.fetchone():
                flash('El correo electrónico ya está en uso por otro administrador', 'danger')
                return redirect(url_for('admin.editar_administrador', id=id))
            
            # Construir la consulta de actualización
            update_query = """
                UPDATE administradores 
                SET nombre = :nombre,
                    correo_electronico = :correo,
                    telefono = :telefono,
                    activo = :activo
            """
            
            params = {
                'nombre': nombre,
                'correo': correo,
                'telefono': telefono,
                'activo': activo,
                'id': id
            }
            
            # Si se proporciona una nueva contraseña, actualizarla
            if contrasena and contrasena.strip():
                if len(contrasena) < 6:
                    flash('La contraseña debe tener al menos 6 caracteres', 'danger')
                    return redirect(url_for('admin.editar_administrador', id=id))
                password_hash = generate_password_hash(contrasena, method='pbkdf2:sha256', salt_length=16)
                update_query += ", password_hash = :password_hash"
                params['password_hash'] = password_hash
            
            update_query += " WHERE id_administrador = :id"
            
            cursor.execute(update_query, params)
            conexion.commit()
            
            flash('Administrador actualizado exitosamente', 'success')
            return redirect(url_for('admin.tabla_administradores'))
            
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error actualizando administrador", e)
            flash(f'Error al actualizar administrador: {e}', 'danger')
            return redirect(url_for('admin.editar_administrador', id=id))

@admin_bp.route('/eliminar_administrador/<int:id>')
@admin_required
def eliminar_administrador(id):
    # No permitir eliminar al administrador actual
    if session.get('id_administrador') == id:
        flash('No puedes eliminar tu propia cuenta', 'danger')
        return redirect(url_for('admin.tabla_administradores'))
    
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.tabla_administradores'))
        
        try:
            # Obtener información del administrador (incluyendo su estado activo)
            cursor.execute("SELECT nombre, activo FROM administradores WHERE id_administrador = :id", {'id': id})
            admin = cursor.fetchone()
            
            if not admin:
                flash('Administrador no encontrado', 'danger')
                return redirect(url_for('admin.tabla_administradores'))
            
            nombre_admin, activo = admin
            
            # **CORRECCIÓN: Solo verificar el único administrador activo si el que se elimina está activo**
            if activo == 'S':
                cursor.execute("SELECT COUNT(*) FROM administradores WHERE activo = 'S'")
                admins_activos = cursor.fetchone()[0]
                
                if admins_activos <= 1:
                    flash('No se puede eliminar el único administrador activo', 'danger')
                    return redirect(url_for('admin.tabla_administradores'))
            
            # Eliminar el administrador (tanto activo como inactivo si pasa las validaciones)
            cursor.execute("DELETE FROM administradores WHERE id_administrador = :id", {'id': id})
            conexion.commit()
            
            flash(f'Administrador "{nombre_admin}" eliminado exitosamente', 'success')
            return redirect(url_for('admin.tabla_administradores'))
            
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error eliminando administrador", e)
            flash(f'Error al eliminar administrador: {e}', 'danger')
            return redirect(url_for('admin.tabla_administradores'))

@admin_bp.route('/toggle_administrador/<int:id>')
@admin_required
def toggle_administrador(id):
    # No permitir desactivar al administrador actual
    if session.get('id_administrador') == id:
        return jsonify({'success': False, 'message': 'No puedes desactivar tu propia cuenta'}), 400
    
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            return jsonify({'success': False, 'message': 'Error de conexión'}), 500
        
        try:
            # Obtener estado actual
            cursor.execute("SELECT activo FROM administradores WHERE id_administrador = :id", {'id': id})
            resultado = cursor.fetchone()
            
            if not resultado:
                return jsonify({'success': False, 'message': 'Administrador no encontrado'}), 404
            
            activo_actual = resultado[0]
            nuevo_estado = 'N' if activo_actual == 'S' else 'S'
            
            # Verificar que no se desactive el único administrador activo
            if nuevo_estado == 'N':
                cursor.execute("SELECT COUNT(*) FROM administradores WHERE activo = 'S'")
                admins_activos = cursor.fetchone()[0]
                
                if admins_activos <= 1:
                    return jsonify({'success': False, 'message': 'No se puede desactivar el único administrador activo'}), 400
            
            # Actualizar estado
            cursor.execute("UPDATE administradores SET activo = :activo WHERE id_administrador = :id", 
                          {'activo': nuevo_estado, 'id': id})
            conexion.commit()
            
            return jsonify({
                'success': True, 
                'message': f'Administrador {"activado" if nuevo_estado == "S" else "desactivado"}',
                'activo': nuevo_estado
            })
            
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error cambiando estado administrador", e)
            return jsonify({'success': False, 'message': str(e)}), 500

# ---------------------------
# Lugares - CON RUTA PARA OBSERVACIONES AGREGADA
# ---------------------------
@admin_bp.route('/tabla_lugares')
@admin_required
def tabla_lugares():
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return render_template('administrador/tabla_lugares.html',
                                   lugares=[],
                                   has_editar=False,
                                   has_eliminar=False,
                                   editar_base='',
                                   eliminar_base='')
        try:
            cursor.execute("""
                SELECT id_lugar, numero_lugar, zona, estado, tipo_lugar, tarifa_hora, reservado_para, observaciones
                FROM lugares_estacionamiento
                ORDER BY tipo_lugar, numero_lugar
            """)
            lugares_formateados = []
            for lugar in cursor.fetchall():
                lugares_formateados.append({
                    'id_lugar': lugar[0],
                    'numero_lugar': lugar[1],
                    'zona': lugar[2],
                    'estado': lugar[3],
                    'tipo_lugar': lugar[4],
                    'tarifa_hora': float(lugar[5]) if lugar[5] is not None else 0.0,
                    'reservado_para': lugar[6] or 'No aplica',
                    'observaciones': lugar[7] or ''
                })
            has_editar = 'admin.editar_lugar' in current_app.view_functions
            has_eliminar = 'admin.eliminar_lugar' in current_app.view_functions
            editar_base = url_for('admin.editar_lugar', id=0) if has_editar else ''
            eliminar_base = url_for('admin.eliminar_lugar', id=0) if has_eliminar else ''
            return render_template('administrador/tabla_lugares.html',
                                   lugares=lugares_formateados,
                                   has_editar=has_editar,
                                   has_eliminar=has_eliminar,
                                   editar_base=editar_base,
                                   eliminar_base=eliminar_base)
        except oracledb.Error as e:
            log_exc("Error obteniendo lugares", e)
            flash(f'Error al obtener lugares: {e}', 'danger')
            return render_template('administrador/tabla_lugares.html',
                                   lugares=[],
                                   has_editar=False,
                                   has_eliminar=False,
                                   editar_base='',
                                   eliminar_base='')

@admin_bp.route('/editar_lugar/<int:id>', methods=['GET', 'POST'])
@admin_required
def editar_lugar(id):
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.tabla_lugares'))
        try:
            if request.method == 'GET':
                cursor.execute("""
                    SELECT id_lugar, numero_lugar, zona, estado, tipo_lugar, tarifa_hora, reservado_para, observaciones
                    FROM lugares_estacionamiento
                    WHERE id_lugar = :id
                """, {'id': id})
                lugar = cursor.fetchone()
                if not lugar:
                    flash('Lugar no encontrado', 'danger')
                    return redirect(url_for('admin.tabla_lugares'))
                lugar_dict = {
                    'id_lugar': lugar[0],
                    'numero_lugar': lugar[1],
                    'zona': lugar[2],
                    'estado': lugar[3],
                    'tipo_lugar': lugar[4],
                    'tarifa_hora': float(lugar[5]) if lugar[5] is not None else None,
                    'reservado_para': lugar[6] or '',
                    'observaciones': lugar[7] or ''
                }
                return render_template('administrador/editar_lugar.html', lugar=lugar_dict)

            numero = request.form.get('numero_lugar')
            zona = request.form.get('zona')
            tipo_lugar = request.form.get('tipo_lugar')
            tarifa = request.form.get('tarifa_hora')
            reservado_para = request.form.get('reservado_para')
            observaciones = request.form.get('observaciones')
            estado = request.form.get('estado')

            if not numero or not zona or not tipo_lugar:
                flash('Número, zona y tipo de lugar son obligatorios', 'danger')
                return redirect(url_for('admin.editar_lugar', id=id))

            tarifa_val = None
            if tarifa:
                try:
                    tarifa_val = float(tarifa)
                except ValueError:
                    flash('Tarifa inválida', 'danger')
                    return redirect(url_for('admin.editar_lugar', id=id))

            cursor.execute("""
                UPDATE lugares_estacionamiento
                SET numero_lugar = :numero,
                    zona = :zona,
                    tipo_lugar = :tipo_lugar,
                    tarifa_hora = :tarifa,
                    reservado_para = :reservado,
                    observaciones = :obs,
                    estado = :estado
                WHERE id_lugar = :id
            """, {
                'numero': numero,
                'zona': zona,
                'tipo_lugar': tipo_lugar,
                'tarifa': tarifa_val,
                'reservado': reservado_para,
                'obs': observaciones,
                'estado': estado or 'libre',
                'id': id
            })
            conexion.commit()
            flash('Lugar actualizado exitosamente', 'success')
            return redirect(url_for('admin.tabla_lugares'))
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error editando lugar", e)
            flash(f'Error al editar lugar: {e}', 'danger')
            return redirect(url_for('admin.tabla_lugares'))

@admin_bp.route('/eliminar_lugar/<int:id>')
@admin_required
def eliminar_lugar(id):
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.tabla_lugares'))
        try:
            cursor.execute("SELECT COUNT(*) FROM registros_estacionamiento WHERE id_lugar = :id AND estado = 'activo'", {'id': id})
            cnt = cursor.fetchone()[0]
            if cnt > 0:
                flash('No se puede eliminar el lugar porque tiene registros activos.', 'danger')
                return redirect(url_for('admin.tabla_lugares'))
            cursor.execute("DELETE FROM lugares_estacionamiento WHERE id_lugar = :id", {'id': id})
            conexion.commit()
            flash('Lugar eliminado correctamente', 'success')
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error eliminando lugar", e)
            flash(f'Error al eliminar lugar: {e}', 'danger')
    return redirect(url_for('admin.tabla_lugares'))

# NUEVA RUTA PARA GUARDAR OBSERVACIONES
@admin_bp.route('/guardar_observacion', methods=['POST'])
@admin_required
def guardar_observacion():
    """Actualizar observaciones de un lugar"""
    try:
        id_lugar = request.form.get('id_lugar')
        observacion = request.form.get('observacion', '').strip()
        
        if not id_lugar:
            flash('ID de lugar no proporcionado', 'danger')
            return redirect(url_for('admin.tabla_lugares'))
        
        with db_ctx() as (conexion, cursor):
            if conexion is None:
                flash('Error de conexión a la base de datos', 'danger')
                return redirect(url_for('admin.tabla_lugares'))
            
            # Buscar el lugar
            cursor.execute("""
                SELECT numero_lugar FROM lugares_estacionamiento WHERE id_lugar = :id
            """, {'id': id_lugar})
            lugar = cursor.fetchone()
            
            if not lugar:
                flash('Lugar no encontrado', 'danger')
                return redirect(url_for('admin.tabla_lugares'))
            
            # Actualizar observación
            cursor.execute("""
                UPDATE lugares_estacionamiento 
                SET observaciones = :obs 
                WHERE id_lugar = :id
            """, {'obs': observacion, 'id': id_lugar})
            
            conexion.commit()
            
            flash(f'Observación actualizada para el lugar {lugar[0]}', 'success')
            
    except Exception as e:
        log_exc("Error al guardar observación", e)
        flash(f'Error al guardar observación: {str(e)}', 'danger')
        
    return redirect(url_for('admin.tabla_lugares'))

# ---------------------------
# Exportaciones
# ---------------------------
@admin_bp.route('/exportar_docx')
@admin_required
def exportar_docx():
    try:
        from docx import Document
    except Exception as e:
        log_exc("python-docx no disponible", e)
        flash('Funcionalidad DOCX no disponible en el servidor.', 'danger')
        return redirect(url_for('admin.tabla_registros'))

    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión', 'danger')
            return redirect(url_for('admin.tabla_registros'))
        try:
            registros = fetch_registros_summary(cursor)
            doc = Document()
            doc.add_heading('Reporte de Registros de Estacionamiento - Plaza Mayor', 0)
            table = doc.add_table(rows=1, cols=8)
            hdr = table.rows[0].cells
            cols = ['ID','Cliente','Lugar','Placa','Hora Entrada','Estado','Monto','Método Pago']
            for i, c in enumerate(cols):
                hdr[i].text = c
            for r in registros:
                row = table.add_row().cells
                row[0].text = str(r[0])
                row[1].text = r[1] or 'No registrado'
                row[2].text = str(r[2])
                row[3].text = r[3] or ''
                row[4].text = formatear_fecha(r[4]) if r[4] else 'N/A'
                row[5].text = r[5] or ''
                row[6].text = f"${r[6]:,.2f}" if r[6] else '$0.00'
                row[7].text = r[7] or 'pendiente'
            f = BytesIO()
            doc.save(f)
            f.seek(0)
            return send_file(f, as_attachment=True, download_name='registros_estacionamiento_plaza_mayor.docx',
                             mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
        except Exception as e:
            log_exc("Error exportando DOCX", e)
            flash(f'Error al exportar: {e}', 'danger')
            return redirect(url_for('admin.tabla_registros'))

@admin_bp.route('/exportar_pdf')
@admin_required
def exportar_pdf():
    try:
        from reportlab.lib.pagesizes import letter, landscape
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet
    except Exception as e:
        log_exc("reportlab no disponible", e)
        flash('Funcionalidad PDF no disponible en el servidor.', 'danger')
        return redirect(url_for('admin.tabla_registros'))

    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión', 'danger')
            return redirect(url_for('admin.tabla_registros'))
        try:
            registros = fetch_registros_summary(cursor, limit=50)
            buffer = BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=landscape(letter))
            elements = []
            styles = getSampleStyleSheet()
            elements.append(Paragraph("Reporte de Registros - Plaza Mayor", styles['Title']))
            elements.append(Spacer(1, 12))
            data = [['ID', 'Cliente', 'Lugar', 'Placa', 'Hora Entrada', 'Estado', 'Monto', 'Método Pago']]
            for r in registros:
                fecha = formatear_fecha(r[4]) if r[4] else 'N/A'
                monto = f"${r[6]:,.2f}" if r[6] else '$0.00'
                data.append([str(r[0]), r[1] or 'No registrado', str(r[2]), r[3] or '', fecha, r[5] or '', monto, r[7] or 'pendiente'])
            table = Table(data)
            table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.grey),
                ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
                ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('FONTSIZE', (0,0), (-1,0), 8),
                ('BOTTOMPADDING', (0,0), (-1,0), 8),
                ('BACKGROUND', (0,1), (-1,-1), colors.beige),
                ('GRID', (0,0), (-1,-1), 1, colors.black),
                ('FONTSIZE', (0,1), (-1,-1), 7),
            ]))
            elements.append(table)
            doc.build(elements)
            buffer.seek(0)
            return send_file(buffer, as_attachment=True, download_name='registros_estacionamiento_plaza_mayor.pdf', mimetype='application/pdf')
        except Exception as e:
            log_exc("Error exportando PDF", e)
            flash(f'Error al exportar PDF: {e}', 'danger')
            return redirect(url_for('admin.tabla_registros'))

@admin_bp.route('/exportar_xlsx')
@admin_required
def exportar_xlsx():
    try:
        from openpyxl import Workbook
    except Exception as e:
        log_exc("openpyxl no disponible", e)
        flash('Funcionalidad XLSX no disponible en el servidor.', 'danger')
        return redirect(url_for('admin.tabla_registros'))

    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión', 'danger')
            return redirect(url_for('admin.tabla_registros'))
        try:
            registros = fetch_registros_summary(cursor)
            wb = Workbook()
            ws = wb.active
            ws.title = "Registros"
            ws.append(['ID', 'Cliente', 'Lugar', 'Placa', 'Hora Entrada', 'Estado', 'Monto', 'Método Pago'])
            for r in registros:
                fecha = formatear_fecha(r[4]) if r[4] else 'N/A'
                monto = f"${r[6]:,.2f}" if r[6] else '$0.00'
                ws.append([r[0], r[1] or 'No registrado', r[2], r[3] or '', fecha, r[5] or '', monto, r[7] or 'pendiente'])
            buffer = BytesIO()
            wb.save(buffer)
            buffer.seek(0)
            return send_file(buffer, as_attachment=True, download_name='registros_estacionamiento_plaza_mayor.xlsx', mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        except Exception as e:
            log_exc("Error exportando XLSX", e)
            flash(f'Error al exportar Excel: {e}', 'danger')
            return redirect(url_for('admin.tabla_registros'))

# ---------------------------
# Estadísticas
# ---------------------------
@admin_bp.route('/estadisticas')
@admin_required
def estadisticas():
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return render_template('administrador/estadisticas.html',
                                   clientes_regulares=0, clientes_preferentes=0, clientes_discapacitados=0,
                                   ocupados=0, total_lugares=0, tiempo_promedio=0, total_clientes=0,
                                   ingresos_hoy=0, ingresos_mes=0)

        try:
            cursor.execute("""
                SELECT 
                    SUM(CASE WHEN tipo_cliente = 'regular' THEN 1 ELSE 0 END) as regulares,
                    SUM(CASE WHEN tipo_cliente = 'preferente' THEN 1 ELSE 0 END) as preferentes,
                    SUM(CASE WHEN tipo_cliente = 'discapacitado' THEN 1 ELSE 0 END) as discapacitados,
                    COUNT(*) as total_clientes
                FROM clientes
            """)
            row = cursor.fetchone() or (0,0,0,0)
            clientes_regulares, clientes_preferentes, clientes_discapacitados, total_clientes = row

            cursor.execute("""
                SELECT 
                    COUNT(*) as total_lugares,
                    SUM(CASE WHEN estado = 'ocupado' THEN 1 ELSE 0 END) as ocupados,
                    SUM(CASE WHEN estado = 'libre' THEN 1 ELSE 0 END) as libres,
                    SUM(CASE WHEN estado = 'reservado' THEN 1 ELSE 0 END) as reservados
                FROM lugares_estacionamiento
            """)
            row = cursor.fetchone() or (0, 0, 0, 0)
            total_lugares, ocupados, libres, reservados = row

            cursor.execute("""
                SELECT AVG(tiempo_total_minutos)
                FROM registros_estacionamiento
                WHERE estado = 'finalizado' AND tiempo_total_minutos IS NOT NULL
            """)
            row = cursor.fetchone()
            tiempo_promedio = round(row[0], 1) if row and row[0] is not None else 0

            cursor.execute("""
                SELECT SUM(monto_pagar)
                FROM registros_estacionamiento
                WHERE estado = 'finalizado' AND TRUNC(hora_salida) = TRUNC(SYSDATE)
            """)
            ingresos_hoy = cursor.fetchone()[0] or 0

            cursor.execute("""
                SELECT SUM(monto_pagar)
                FROM registros_estacionamiento
                WHERE estado = 'finalizado' 
                AND EXTRACT(MONTH FROM hora_salida) = EXTRACT(MONTH FROM SYSDATE)
                AND EXTRACT(YEAR FROM hora_salida) = EXTRACT(YEAR FROM SYSDATE)
            """)
            ingresos_mes = cursor.fetchone()[0] or 0

            cursor.execute("""
                SELECT metodo_pago, COUNT(*) as cantidad
                FROM registros_estacionamiento
                WHERE estado = 'finalizado' AND metodo_pago IS NOT NULL
                GROUP BY metodo_pago
                ORDER BY cantidad DESC
            """)
            metodos_pago = cursor.fetchall()

            cursor.execute("""
                SELECT tipo_vehiculo, COUNT(*) as cantidad
                FROM registros_estacionamiento
                WHERE tipo_vehiculo IS NOT NULL
                GROUP BY tipo_vehiculo
                ORDER BY cantidad DESC
            """)
            tipos_vehiculo = cursor.fetchall()

            cursor.execute("""
                SELECT l.numero_lugar, COUNT(r.id_registro) as usos
                FROM registros_estacionamiento r
                JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
                GROUP BY l.numero_lugar
                ORDER BY usos DESC
                FETCH FIRST 10 ROWS ONLY
            """)
            lugares_mas_usados = cursor.fetchall()

            return render_template('administrador/estadisticas.html',
                                   clientes_regulares=clientes_regulares,
                                   clientes_preferentes=clientes_preferentes,
                                   clientes_discapacitados=clientes_discapacitados,
                                   ocupados=ocupados,
                                   libres=libres,
                                   reservados=reservados,
                                   total_lugares=total_lugares,
                                   tiempo_promedio=tiempo_promedio,
                                   total_clientes=total_clientes,
                                   ingresos_hoy=ingresos_hoy,
                                   ingresos_mes=ingresos_mes,
                                   metodos_pago=metodos_pago,
                                   tipos_vehiculo=tipos_vehiculo,
                                   lugares_mas_usados=lugares_mas_usados)
        except oracledb.Error as e:
            log_exc("Error obteniendo estadísticas", e)
            flash(f'Error al obtener estadísticas: {e}', 'danger')
            return render_template('administrador/estadisticas.html',
                                   clientes_regulares=0, clientes_preferentes=0, clientes_discapacitados=0,
                                   ocupados=0, total_lugares=0, tiempo_promedio=0, total_clientes=0,
                                   ingresos_hoy=0, ingresos_mes=0)

# ---------------------------
# Tarifas
# ---------------------------
@admin_bp.route('/admin_tarifas')
@admin_required
def admin_tarifas():
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return render_template('administrador/admin_tarifas.html', tarifas=[])
        try:
            cursor.execute("""
                SELECT id_tarifa, tipo_vehiculo, primera_hora, horas_siguientes, maximo_diario,
                       porcentaje_descuento_tienda, vigente_desde, vigente_hasta, activo
                FROM tarifas
                ORDER BY tipo_vehiculo, vigente_desde DESC
            """)
            filas = cursor.fetchall()
            tarifas = [format_tarifa_row(f) for f in filas]
            return render_template('administrador/admin_tarifas.html', tarifas=tarifas)
        except oracledb.Error as e:
            log_exc("Error obteniendo tarifas", e)
            flash(f'Error al obtener tarifas: {e}', 'danger')
            return render_template('administrador/admin_tarifas.html', tarifas=[])

@admin_bp.route('/admin_tarifas/nuevo', methods=['GET', 'POST'])
@admin_required
def nuevo_tarifa():
    if request.method == 'GET':
        return render_template('administrador/admin_tarifa_nuevo.html')

    tipo_vehiculo = request.form.get('tipo_vehiculo')
    primera_hora = request.form.get('primera_hora')
    horas_siguientes = request.form.get('horas_siguientes')
    maximo_diario = request.form.get('maximo_diario')
    porcentaje_descuento = request.form.get('porcentaje_descuento')
    vigente_desde = request.form.get('vigente_desde')
    vigente_hasta = request.form.get('vigente_hasta')
    activo = request.form.get('activo') or 'S'

    if not tipo_vehiculo or not primera_hora or not horas_siguientes or not vigente_desde:
        flash('Tipo de vehículo, primera hora, horas siguientes y fecha vigente desde son obligatorios', 'danger')
        return redirect(url_for('admin.nuevo_tarifa'))

    try:
        primera_hora_val = float(primera_hora)
        horas_siguientes_val = float(horas_siguientes)
        maximo_diario_val = float(maximo_diario) if maximo_diario else None
        porcentaje_val = float(porcentaje_descuento) if porcentaje_descuento else 0.0
        vd = datetime.strptime(vigente_desde, '%Y-%m-%d').date()
        vh = datetime.strptime(vigente_hasta, '%Y-%m-%d').date() if vigente_hasta else None
    except ValueError:
        flash('Valores numéricos o fechas inválidas', 'danger')
        return redirect(url_for('admin.nuevo_tarifa'))

    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.admin_tarifas'))
        try:
            cursor.execute("""
                INSERT INTO tarifas (tipo_vehiculo, primera_hora, horas_siguientes, maximo_diario,
                                     porcentaje_descuento_tienda, vigente_desde, vigente_hasta, activo)
                VALUES (:tipo, :p1, :ps, :maxd, :pct, :vd, :vh, :act)
            """, {
                'tipo': tipo_vehiculo,
                'p1': primera_hora_val,
                'ps': horas_siguientes_val,
                'maxd': maximo_diario_val,
                'pct': porcentaje_val,
                'vd': vd,
                'vh': vh,
                'act': activo
            })
            conexion.commit()
            flash('Tarifa creada correctamente', 'success')
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error creando tarifa", e)
            flash(f'Error al crear tarifa: {e}', 'danger')

    return redirect(url_for('admin.admin_tarifas'))

@admin_bp.route('/admin_tarifas/editar/<int:id>', methods=['GET', 'POST'])
@admin_required
def editar_tarifa(id):
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
                return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.admin_tarifas'))

        try:
            if request.method == 'GET':
                cursor.execute("""
                    SELECT id_tarifa, tipo_vehiculo, primera_hora, horas_siguientes, maximo_diario,
                           porcentaje_descuento_tienda, vigente_desde, vigente_hasta, activo
                    FROM tarifas
                    WHERE id_tarifa = :id
                """, {'id': id})
                fila = cursor.fetchone()
                if not fila:
                    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
                        return jsonify({'success': False, 'message': 'Tarifa no encontrada'}), 404
                    flash('Tarifa no encontrada', 'danger')
                    return redirect(url_for('admin.admin_tarifas'))

                tarifa = {
                    'id_tarifa': fila[0],
                    'tipo_vehiculo': fila[1],
                    'primera_hora': float(fila[2]) if fila[2] is not None else None,
                    'horas_siguientes': float(fila[3]) if fila[3] is not None else None,
                    'maximo_diario': float(fila[4]) if fila[4] is not None else None,
                    'porcentaje_descuento_tienda': float(fila[5]) if fila[5] is not None else 0.0,
                    'vigente_desde': fila[6].strftime('%Y-%m-%d') if fila[6] else None,
                    'vigente_hasta': fila[7].strftime('%Y-%m-%d') if fila[7] else None,
                    'activo': fila[8]
                }
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
                    return jsonify({'success': True, 'tarifa': tarifa})
                return render_template('administrador/admin_tarifa_editar.html', tarifa=tarifa)

            tipo_vehiculo = request.form.get('tipo_vehiculo')
            primera_hora = request.form.get('primera_hora')
            horas_siguientes = request.form.get('horas_siguientes')
            maximo_diario = request.form.get('maximo_diario')
            porcentaje_descuento = request.form.get('porcentaje_descuento')
            vigente_desde = request.form.get('vigente_desde')
            vigente_hasta = request.form.get('vigente_hasta')
            activo = request.form.get('activo') or 'S'

            if not tipo_vehiculo or not primera_hora or not horas_siguientes or not vigente_desde:
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
                    return jsonify({'success': False, 'message': 'Faltan campos obligatorios.'}), 400
                flash('Tipo de vehículo, primera hora, horas siguientes y fecha vigente desde son obligatorios', 'danger')
                return redirect(url_for('admin.editar_tarifa', id=id))

            try:
                primera_hora_val = float(primera_hora)
                horas_siguientes_val = float(horas_siguientes)
                maximo_diario_val = float(maximo_diario) if maximo_diario else None
                porcentaje_val = float(porcentaje_descuento) if porcentaje_descuento else 0.0
                vd = datetime.strptime(vigente_desde, '%Y-%m-%d').date()
                vh = datetime.strptime(vigente_hasta, '%Y-%m-%d').date() if vigente_hasta else None
            except ValueError:
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
                    return jsonify({'success': False, 'message': 'Valores numéricos o fechas inválidas.'}), 400
                flash('Valores numéricos o fechas inválidas', 'danger')
                return redirect(url_for('admin.editar_tarifa', id=id))

            cursor.execute("""
                UPDATE tarifas
                SET tipo_vehiculo = :tipo,
                    primera_hora = :p1,
                    horas_siguientes = :ps,
                    maximo_diario = :maxd,
                    porcentaje_descuento_tienda = :pct,
                    vigente_desde = :vd,
                    vigente_hasta = :vh,
                    activo = :act
                WHERE id_tarifa = :id
            """, {
                'tipo': tipo_vehiculo,
                'p1': primera_hora_val,
                'ps': horas_siguientes_val,
                'maxd': maximo_diario_val,
                'pct': porcentaje_val,
                'vd': vd,
                'vh': vh,
                'act': activo,
                'id': id
            })
            conexion.commit()
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
                return jsonify({'success': True, 'message': 'Tarifa actualizada correctamente.'})
            flash('Tarifa actualizada correctamente', 'success')
            return redirect(url_for('admin.admin_tarifas'))

        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error editando tarifa", e)
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
                return jsonify({'success': False, 'message': str(e)}), 500
            flash(f'Error al actualizar tarifa: {e}', 'danger')
            return redirect(url_for('admin.editar_tarifa', id=id))

@admin_bp.route('/admin_tarifas/eliminar/<int:id>')
@admin_required
def eliminar_tarifa(id):
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.admin_tarifas'))
        try:
            cursor.execute("DELETE FROM tarifas WHERE id_tarifa = :id", {'id': id})
            conexion.commit()
            flash('Tarifa eliminada correctamente', 'success')
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error eliminando tarifa", e)
            flash(f'Error al eliminar tarifa: {e}', 'danger')
    return redirect(url_for('admin.admin_tarifas'))

@admin_bp.route('/admin_tarifas/toggle/<int:id>')
@admin_required
def toggle_tarifa(id):
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            return jsonify({'success': False, 'message': 'Error de conexión'}), 500
        try:
            cursor.execute("SELECT activo FROM tarifas WHERE id_tarifa = :id", {'id': id})
            fila = cursor.fetchone()
            if not fila:
                return jsonify({'success': False, 'message': 'Tarifa no encontrada'}), 404
            nuevo = 'N' if fila[0] == 'S' else 'S'
            cursor.execute("UPDATE tarifas SET activo = :act WHERE id_tarifa = :id", {'act': nuevo, 'id': id})
            conexion.commit()
            return jsonify({'success': True, 'message': 'Estado actualizado', 'activo': nuevo})
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error toggling tarifa", e)
            return jsonify({'success': False, 'message': str(e)}), 500

# ---------------------------
# Estado de reservas
# ---------------------------
@admin_bp.route('/estado_reservas')
@admin_required
def estado_reservas():
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return render_template('administrador/estado_reservas.html', reservas=[])
        
        try:
            cursor.execute("""
                SELECT 
                    numero_lugar,
                    zona,
                    tipo_lugar,
                    tarifa_hora,
                    reservado_para,
                    fecha_reserva,
                    minutos_reserva,
                    CASE 
                        WHEN fecha_reserva IS NOT NULL AND minutos_reserva IS NOT NULL THEN
                            GREATEST(0, minutos_reserva - 
                                ROUND((SYSTIMESTAMP - fecha_reserva) * 24 * 60, 1))
                        ELSE 0
                    END as tiempo_restante_min
                FROM lugares_estacionamiento
                WHERE estado = 'reservado'
                AND fecha_reserva IS NOT NULL
                ORDER BY fecha_reserva DESC
            """)
            
            reservas = []
            for reserva in cursor.fetchall():
                reservas.append({
                    'numero_lugar': reserva[0],
                    'zona': reserva[1],
                    'tipo_lugar': reserva[2],
                    'tarifa_hora': f"${reserva[3]:,.2f}" if reserva[3] else 'Gratis',
                    'reservado_para': reserva[4],
                    'fecha_reserva': formatear_fecha(reserva[5]) if reserva[5] else 'N/A',
                    'minutos_reserva': reserva[6],
                    'tiempo_restante_min': round(float(reserva[7]), 1)
                })
            
            return render_template('administrador/estado_reservas.html', reservas=reservas)
            
        except oracledb.Error as e:
            log_exc("Error obteniendo reservas", e)
            flash(f'Error al obtener reservas: {e}', 'danger')
            return render_template('administrador/estado_reservas.html', reservas=[])

@admin_bp.route('/simular_cambio_estado/<string:numero_lugar>')
@admin_required
def simular_cambio_estado(numero_lugar):
    with db_ctx() as (conexion, cursor):
        if conexion is None:
            flash('Error de conexión a la base de datos', 'danger')
            return redirect(url_for('admin.estado_reservas'))
        
        try:
            cursor.execute("""
                SELECT estado, reservado_para, fecha_reserva 
                FROM lugares_estacionamiento 
                WHERE numero_lugar = :lugar
            """, {'lugar': numero_lugar})
            
            resultado = cursor.fetchone()
            
            if not resultado:
                flash('Lugar no encontrado', 'danger')
                return redirect(url_for('admin.estado_reservas'))
            
            estado_actual = resultado[0]
            reservado_para = resultado[1]
            fecha_reserva = resultado[2]
            
            if estado_actual == 'libre':
                nuevo_estado = 'ocupado'
                cursor.execute("""
                    UPDATE lugares_estacionamiento 
                    SET estado = :nuevo_estado
                    WHERE numero_lugar = :lugar
                """, {'nuevo_estado': nuevo_estado, 'lugar': numero_lugar})
                
            elif estado_actual == 'ocupado':
                nuevo_estado = 'libre'
                cursor.execute("""
                    UPDATE lugares_estacionamiento 
                    SET estado = :nuevo_estado
                    WHERE numero_lugar = :lugar
                """, {'nuevo_estado': nuevo_estado, 'lugar': numero_lugar})
                
            elif estado_actual == 'reservado':
                nuevo_estado = 'libre'
                cursor.execute("""
                    UPDATE lugares_estacionamiento 
                    SET estado = :nuevo_estado,
                        reservado_para = NULL,
                        fecha_reserva = NULL,
                        minutos_reserva = 5
                    WHERE numero_lugar = :lugar
                """, {'nuevo_estado': nuevo_estado, 'lugar': numero_lugar})
            else:
                nuevo_estado = 'libre'
                cursor.execute("""
                    UPDATE lugares_estacionamiento 
                    SET estado = :nuevo_estado
                    WHERE numero_lugar = :lugar
                """, {'nuevo_estado': nuevo_estado, 'lugar': numero_lugar})
            
            conexion.commit()
            
            flash(f'Lugar {numero_lugar}: {estado_actual} → {nuevo_estado}', 'success')
            if estado_actual == 'reservado':
                flash(f'Reserva de {reservado_para} limpiada', 'info')
                
        except oracledb.Error as e:
            conexion.rollback()
            log_exc("Error simulando cambio de estado", e)
            flash(f'Error al simular cambio: {e}', 'danger')
    
    return redirect(url_for('admin.estado_reservas'))


# --- FIN DEL ARCHIVO ---
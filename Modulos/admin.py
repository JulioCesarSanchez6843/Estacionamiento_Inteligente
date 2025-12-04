# Modulos/admin.py - VERSIÓN CENTRO COMERCIAL (corregido: sección LUGARES)
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, jsonify, session, current_app
from database.conexion import obtener_conexion
from utils.helpers import formatear_fecha, obtener_id_cliente_sesion
from io import BytesIO
from docx import Document
from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from openpyxl import Workbook
import oracledb

admin_bp = Blueprint('admin', __name__)

# =============================================================
# TABLA DE REGISTROS DE ESTACIONAMIENTO (antes tabla_reservas)
# =============================================================
@admin_bp.route('/tabla_registros')
def tabla_registros():
    # Verificar que sea administrador
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado. Solo administradores pueden ver esta página.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return render_template('tabla_registros.html', registros=[])
    
    cursor = conexion.cursor()
    
    try:
        # Consulta para obtener todos los registros de estacionamiento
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
        
        registros = cursor.fetchall()
        
        # Formatear los datos para mostrar
        registros_formateados = []
        for registro in registros:
            registro_dict = {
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
            }
            registros_formateados.append(registro_dict)
        
        return render_template('tabla_registros.html', registros=registros_formateados)
        
    except oracledb.Error as e:
        flash(f'Error al obtener registros: {e}', 'danger')
        return render_template('tabla_registros.html', registros=[])
    finally:
        cursor.close()
        conexion.close()

# =============================================================
# ELIMINAR REGISTRO DE ESTACIONAMIENTO
# =============================================================
@admin_bp.route('/eliminar_registro/<int:id_registro>')
def eliminar_registro(id_registro):
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return redirect(url_for('admin.tabla_registros'))
    
    cursor = conexion.cursor()
    
    try:
        # Obtener información del registro antes de eliminar
        cursor.execute("""
            SELECT l.numero_lugar, r.estado 
            FROM registros_estacionamiento r
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            WHERE r.id_registro = :id
        """, {'id': id_registro})
        
        resultado = cursor.fetchone()
        
        if resultado:
            numero_lugar = resultado[0]
            estado = resultado[1]
            
            # Si el registro está activo, liberar el lugar primero
            if estado == 'activo':
                cursor.execute("""
                    UPDATE lugares_estacionamiento 
                    SET estado = 'libre' 
                    WHERE numero_lugar = :num
                """, {'num': numero_lugar})
                flash(f'Registro {id_registro} eliminado y lugar {numero_lugar} liberado', 'success')
            else:
                flash(f'Registro {id_registro} eliminado', 'success')
            
            # Eliminar el registro
            cursor.execute("DELETE FROM registros_estacionamiento WHERE id_registro = :id", {'id': id_registro})
            
            conexion.commit()
        else:
            flash('Registro no encontrado', 'danger')
            
    except oracledb.Error as e:
        flash(f'Error al eliminar registro: {e}', 'danger')
        conexion.rollback()
    finally:
        cursor.close()
        conexion.close()
    
    return redirect(url_for('admin.tabla_registros'))

# =============================================================
# TABLA DE CLIENTES
# =============================================================
@admin_bp.route('/tabla_clientes')
def tabla_clientes():
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado. Solo administradores pueden ver esta página.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        # Cambiado a tabla_usuarios.html
        return render_template('tabla_usuarios.html', clientes=[])
    
    cursor = conexion.cursor()
    
    try:
        # Obtener todos los clientes
        cursor.execute("""
            SELECT 
                id_cliente,
                nombre,
                correo_electronico,
                tipo_cliente,
                telefono,
                placa_vehiculo,
                tipo_vehiculo,
                fecha_registro
            FROM clientes
            ORDER BY fecha_registro DESC
        """)
        
        clientes = cursor.fetchall()
        
        # Formatear los datos
        clientes_formateados = []
        for cliente in clientes:
            cliente_dict = {
                'id_cliente': cliente[0],
                'nombre': cliente[1],
                'correo_electronico': cliente[2],
                'tipo_cliente': cliente[3],
                'telefono': cliente[4] or 'N/A',
                'placa_vehiculo': cliente[5] or 'N/A',
                'tipo_vehiculo': cliente[6] or 'auto',
                'fecha_registro': formatear_fecha(cliente[7]) if cliente[7] else 'N/A'
            }
            clientes_formateados.append(cliente_dict)
        
        # Cambiado a tabla_usuarios.html
        return render_template('tabla_usuarios.html', clientes=clientes_formateados)
        
    except oracledb.Error as e:
        flash(f'Error al obtener clientes: {e}', 'danger')
        # Cambiado a tabla_usuarios.html
        return render_template('tabla_usuarios.html', clientes=[])
    finally:
        cursor.close()
        conexion.close()

# =============================================================
# EDITAR CLIENTE
# =============================================================
@admin_bp.route('/editar_cliente/<int:id>', methods=['GET'])
def editar_cliente(id):
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return redirect(url_for('admin.tabla_clientes'))
    
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            SELECT id_cliente, nombre, correo_electronico, tipo_cliente, 
                   telefono, placa_vehiculo, tipo_vehiculo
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
        
        return render_template('editar_cliente.html', cliente=cliente_dict)
        
    except oracledb.Error as e:
        flash(f'Error al obtener cliente: {e}', 'danger')
        return redirect(url_for('admin.tabla_clientes'))
    finally:
        cursor.close()
        conexion.close()

# =============================================================
# ACTUALIZAR CLIENTE
# =============================================================
@admin_bp.route('/actualizar_cliente/<int:id>', methods=['POST'])
def actualizar_cliente(id):
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    # Obtener datos del formulario
    nombre = request.form.get('nombre')
    correo = request.form.get('correo')
    tipo_cliente = request.form.get('tipo_cliente')
    telefono = request.form.get('telefono')
    placa = request.form.get('placa')
    tipo_vehiculo = request.form.get('tipo_vehiculo')
    
    if not all([nombre, correo, tipo_cliente]):
        flash('Nombre, correo y tipo de cliente son obligatorios', 'danger')
        return redirect(url_for('admin.editar_cliente', id=id))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return redirect(url_for('admin.tabla_clientes'))
    
    cursor = conexion.cursor()
    
    try:
        # Verificar si el correo ya existe en otro cliente
        cursor.execute("""
            SELECT id_cliente FROM clientes 
            WHERE correo_electronico = :correo AND id_cliente != :id
        """, {'correo': correo, 'id': id})
        
        if cursor.fetchone():
            flash('El correo ya está registrado por otro cliente', 'danger')
            return redirect(url_for('admin.editar_cliente', id=id))
        
        # Actualizar cliente
        cursor.execute("""
            UPDATE clientes 
            SET nombre = :nombre, 
                correo_electronico = :correo,
                tipo_cliente = :tipo_cliente,
                telefono = :telefono,
                placa_vehiculo = :placa,
                tipo_vehiculo = :tipo_vehiculo
            WHERE id_cliente = :id
        """, {
            'nombre': nombre,
            'correo': correo,
            'tipo_cliente': tipo_cliente,
            'telefono': telefono,
            'placa': placa,
            'tipo_vehiculo': tipo_vehiculo or 'auto',
            'id': id
        })
        
        conexion.commit()
        flash('Cliente actualizado exitosamente', 'success')
        
    except oracledb.Error as e:
        flash(f'Error al actualizar cliente: {e}', 'danger')
        conexion.rollback()
    finally:
        cursor.close()
        conexion.close()
    
    return redirect(url_for('admin.tabla_clientes'))

# =============================================================
# ELIMINAR CLIENTE
# =============================================================
@admin_bp.route('/eliminar_cliente/<int:id>')
def eliminar_cliente(id):
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return redirect(url_for('admin.tabla_clientes'))
    
    cursor = conexion.cursor()
    
    try:
        # Obtener información del cliente antes de eliminar
        cursor.execute("""
            SELECT nombre, tipo_cliente FROM clientes 
            WHERE id_cliente = :id
        """, {'id': id})
        
        cliente = cursor.fetchone()
        
        if not cliente:
            flash('Cliente no encontrado', 'danger')
            return redirect(url_for('admin.tabla_clientes'))
        
        nombre_cliente = cliente[0]
        
        # Verificar si el cliente tiene registros activos
        cursor.execute("""
            SELECT COUNT(*) FROM registros_estacionamiento 
            WHERE id_cliente = :id AND estado = 'activo'
        """, {'id': id})
        
        registros_activos = cursor.fetchone()[0]
        
        if registros_activos > 0:
            flash(f'No se puede eliminar el cliente {nombre_cliente} porque tiene registros activos', 'danger')
            return redirect(url_for('admin.tabla_clientes'))
        
        # Eliminar cliente
        cursor.execute("DELETE FROM clientes WHERE id_cliente = :id", {'id': id})
        
        conexion.commit()
        flash(f'Cliente {nombre_cliente} eliminado exitosamente', 'success')
        
    except oracledb.Error as e:
        flash(f'Error al eliminar cliente: {e}', 'danger')
        conexion.rollback()
    finally:
        cursor.close()
        conexion.close()
    
    return redirect(url_for('admin.tabla_clientes'))

# =============================================================
# TABLA DE ADMINISTRADORES
# =============================================================
@admin_bp.route('/tabla_administradores')
def tabla_administradores():
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado. Solo administradores pueden ver esta página.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return render_template('tabla_administradores.html', administradores=[])
    
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            SELECT 
                id_administrador,
                nombre,
                usuario,
                correo_electronico,
                telefono,
                fecha_registro,
                activo
            FROM administradores
            ORDER BY fecha_registro DESC
        """)
        
        administradores = cursor.fetchall()
        
        administradores_formateados = []
        for admin in administradores:
            admin_dict = {
                'id_administrador': admin[0],
                'nombre': admin[1],
                'usuario': admin[2],
                'correo_electronico': admin[3],
                'telefono': admin[4] or 'N/A',
                'fecha_registro': formatear_fecha(admin[5]) if admin[5] else 'N/A',
                'activo': 'Sí' if admin[6] == 'S' else 'No'
            }
            administradores_formateados.append(admin_dict)
        
        return render_template('tabla_administradores.html', administradores=administradores_formateados)
        
    except oracledb.Error as e:
        flash(f'Error al obtener administradores: {e}', 'danger')
        return render_template('tabla_administradores.html', administradores=[])
    finally:
        cursor.close()
        conexion.close()

# =============================================================
# TABLA DE LUGARES DE ESTACIONAMIENTO  (CORREGIDO)
# =============================================================
@admin_bp.route('/tabla_lugares')
def tabla_lugares():
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado. Solo administradores pueden ver esta página.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    # Si no hay conexión, devolver la plantilla con flags a False para evitar errores en Jinja
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return render_template('tabla_lugares.html',
                               lugares=[],
                               has_editar=False,
                               has_eliminar=False,
                               editar_base='',
                               eliminar_base='')
    
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            SELECT 
                id_lugar,
                numero_lugar,
                zona,
                estado,
                tipo_lugar,
                tarifa_hora,
                reservado_para,
                observaciones
            FROM lugares_estacionamiento
            ORDER BY tipo_lugar, numero_lugar
        """)
        
        lugares = cursor.fetchall()
        
        lugares_formateados = []
        for lugar in lugares:
            lugar_dict = {
                'id_lugar': lugar[0],
                'numero_lugar': lugar[1],
                'zona': lugar[2],
                'estado': lugar[3],
                'tipo_lugar': lugar[4],
                'tarifa_hora': f"${lugar[5]:,.2f}" if lugar[5] is not None else 'Gratis',
                'reservado_para': lugar[6] or 'No aplica',
                'observaciones': lugar[7] or ''
            }
            lugares_formateados.append(lugar_dict)
        
        # Comprobamos en el servidor si las rutas existen para evitar BuildError en la plantilla
        has_editar = 'admin.editar_lugar' in current_app.view_functions
        has_eliminar = 'admin.eliminar_lugar' in current_app.view_functions

        editar_base = url_for('admin.editar_lugar', id=0) if has_editar else ''
        eliminar_base = url_for('admin.eliminar_lugar', id=0) if has_eliminar else ''

        return render_template('tabla_lugares.html',
                               lugares=lugares_formateados,
                               has_editar=has_editar,
                               has_eliminar=has_eliminar,
                               editar_base=editar_base,
                               eliminar_base=eliminar_base)
        
    except oracledb.Error as e:
        flash(f'Error al obtener lugares: {e}', 'danger')
        return render_template('tabla_lugares.html',
                               lugares=[],
                               has_editar=False,
                               has_eliminar=False,
                               editar_base='',
                               eliminar_base='')
    finally:
        cursor.close()
        conexion.close()

# =============================================================
# RUTA: EDITAR LUGAR (GET -> mostrar formulario, POST -> actualizar)
# =============================================================
@admin_bp.route('/editar_lugar/<int:id>', methods=['GET', 'POST'])
def editar_lugar(id):
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))

    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return redirect(url_for('admin.tabla_lugares'))
    
    cursor = conexion.cursor()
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
            return render_template('editar_lugar.html', lugar=lugar_dict)
        
        # POST: actualizar
        numero = request.form.get('numero_lugar')
        zona = request.form.get('zona')
        tipo_lugar = request.form.get('tipo_lugar')
        tarifa = request.form.get('tarifa_hora')
        reservado_para = request.form.get('reservado_para')
        observaciones = request.form.get('observaciones')
        estado = request.form.get('estado')

        # Validaciones básicas
        if not numero or not zona or not tipo_lugar:
            flash('Número, zona y tipo de lugar son obligatorios', 'danger')
            return redirect(url_for('admin.editar_lugar', id=id))
        
        # Convertir tarifa a número o NULL si vacío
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
        flash(f'Error al editar lugar: {e}', 'danger')
        conexion.rollback()
        return redirect(url_for('admin.tabla_lugares'))
    finally:
        cursor.close()
        conexion.close()

# =============================================================
# RUTA: ELIMINAR LUGAR
# =============================================================
@admin_bp.route('/eliminar_lugar/<int:id>')
def eliminar_lugar(id):
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))

    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return redirect(url_for('admin.tabla_lugares'))
    
    cursor = conexion.cursor()
    try:
        # Verificar si hay registros activos usando este lugar
        cursor.execute("""
            SELECT COUNT(*) FROM registros_estacionamiento
            WHERE id_lugar = :id AND estado = 'activo'
        """, {'id': id})
        cnt = cursor.fetchone()[0]
        if cnt > 0:
            flash('No se puede eliminar el lugar porque tiene registros activos.', 'danger')
            return redirect(url_for('admin.tabla_lugares'))

        # Eliminar el lugar
        cursor.execute("DELETE FROM lugares_estacionamiento WHERE id_lugar = :id", {'id': id})
        conexion.commit()
        flash('Lugar eliminado correctamente', 'success')
    except oracledb.Error as e:
        flash(f'Error al eliminar lugar: {e}', 'danger')
        conexion.rollback()
    finally:
        cursor.close()
        conexion.close()
    
    return redirect(url_for('admin.tabla_lugares'))

# =============================================================
# EXPORTAR REGISTROS A DOCX
# (resto del archivo se mantiene igual que antes)
# =============================================================
@admin_bp.route('/exportar_docx')
def exportar_docx():
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    try:
        # Crear documento Word
        doc = Document()
        doc.add_heading('Reporte de Registros de Estacionamiento - Plaza Mayor', 0)
        
        conexion = obtener_conexion()
        cursor = conexion.cursor()
        
        # Obtener registros
        cursor.execute("""
            SELECT r.id_registro, c.nombre, l.numero_lugar, 
                   r.placa_vehiculo, r.hora_entrada, r.estado,
                   r.monto_pagar, r.metodo_pago
            FROM registros_estacionamiento r
            LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            ORDER BY r.hora_entrada DESC
        """)
        
        registros = cursor.fetchall()
        
        # Agregar tabla
        table = doc.add_table(rows=1, cols=8)
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = 'ID'
        hdr_cells[1].text = 'Cliente'
        hdr_cells[2].text = 'Lugar'
        hdr_cells[3].text = 'Placa'
        hdr_cells[4].text = 'Hora Entrada'
        hdr_cells[5].text = 'Estado'
        hdr_cells[6].text = 'Monto'
        hdr_cells[7].text = 'Método Pago'
        
        for registro in registros:
            row_cells = table.add_row().cells
            row_cells[0].text = str(registro[0])
            row_cells[1].text = registro[1] or 'No registrado'
            row_cells[2].text = str(registro[2])
            row_cells[3].text = registro[3]
            row_cells[4].text = formatear_fecha(registro[4]) if registro[4] else 'N/A'
            row_cells[5].text = registro[5]
            row_cells[6].text = f"${registro[6]:,.2f}" if registro[6] else '$0.00'
            row_cells[7].text = registro[7] or 'pendiente'
        
        cursor.close()
        conexion.close()
        
        # Guardar en memoria
        f = BytesIO()
        doc.save(f)
        f.seek(0)
        
        return send_file(
            f,
            as_attachment=True,
            download_name='registros_estacionamiento_plaza_mayor.docx',
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )
        
    except Exception as e:
        flash(f'Error al exportar: {e}', 'danger')
        return redirect(url_for('admin.tabla_registros'))

# =============================================================
# EXPORTAR REGISTROS A PDF
# =============================================================
@admin_bp.route('/exportar_pdf')
def exportar_pdf():
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    try:
        # Crear PDF
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(letter))
        elements = []
        
        # Título
        styles = getSampleStyleSheet()
        title = Paragraph("Reporte de Registros - Plaza Mayor", styles['Title'])
        elements.append(title)
        elements.append(Spacer(1, 12))
        
        conexion = obtener_conexion()
        cursor = conexion.cursor()
        
        # Obtener registros
        cursor.execute("""
            SELECT r.id_registro, c.nombre, l.numero_lugar, 
                   r.placa_vehiculo, r.hora_entrada, r.estado,
                   r.monto_pagar, r.metodo_pago
            FROM registros_estacionamiento r
            LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            ORDER BY r.hora_entrada DESC
            FETCH FIRST 50 ROWS ONLY
        """)
        
        registros = cursor.fetchall()
        
        # Crear tabla
        data = [['ID', 'Cliente', 'Lugar', 'Placa', 'Hora Entrada', 'Estado', 'Monto', 'Método Pago']]
        for registro in registros:
            fecha = formatear_fecha(registro[4]) if registro[4] else 'N/A'
            monto = f"${registro[6]:,.2f}" if registro[6] else '$0.00'
            data.append([
                str(registro[0]),
                registro[1] or 'No registrado',
                str(registro[2]),
                registro[3],
                fecha,
                registro[5],
                monto,
                registro[7] or 'pendiente'
            ])
        
        table = Table(data)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 8),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 1), (-1, -1), 7),
        ]))
        
        elements.append(table)
        doc.build(elements)
        
        cursor.close()
        conexion.close()
        
        buffer.seek(0)
        
        return send_file(
            buffer,
            as_attachment=True,
            download_name='registros_estacionamiento_plaza_mayor.pdf',
            mimetype='application/pdf'
        )
        
    except Exception as e:
        flash(f'Error al exportar PDF: {e}', 'danger')
        return redirect(url_for('admin.tabla_registros'))

# =============================================================
# EXPORTAR REGISTROS A EXCEL
# =============================================================
@admin_bp.route('/exportar_xlsx')
def exportar_xlsx():
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    try:
        # Crear archivo Excel
        wb = Workbook()
        ws = wb.active
        ws.title = "Registros"
        
        # Encabezados
        ws.append(['ID', 'Cliente', 'Lugar', 'Placa', 'Hora Entrada', 'Estado', 'Monto', 'Método Pago'])
        
        conexion = obtener_conexion()
        cursor = conexion.cursor()
        
        # Obtener registros
        cursor.execute("""
            SELECT r.id_registro, c.nombre, l.numero_lugar, 
                   r.placa_vehiculo, r.hora_entrada, r.estado,
                   r.monto_pagar, r.metodo_pago
            FROM registros_estacionamiento r
            LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            ORDER BY r.hora_entrada DESC
        """)
        
        registros = cursor.fetchall()
        
        for registro in registros:
            fecha = formatear_fecha(registro[4]) if registro[4] else 'N/A'
            monto = f"${registro[6]:,.2f}" if registro[6] else '$0.00'
            ws.append([
                registro[0],
                registro[1] or 'No registrado',
                registro[2],
                registro[3],
                fecha,
                registro[5],
                monto,
                registro[7] or 'pendiente'
            ])
        
        cursor.close()
        conexion.close()
        
        # Guardar en memoria
        buffer = BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        
        return send_file(
            buffer,
            as_attachment=True,
            download_name='registros_estacionamiento_plaza_mayor.xlsx',
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
    except Exception as e:
        flash(f'Error al exportar Excel: {e}', 'danger')
        return redirect(url_for('admin.tabla_registros'))

# =============================================================
# ESTADÍSTICAS DEL CENTRO COMERCIAL
# =============================================================
@admin_bp.route('/estadisticas')
def estadisticas():
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado. Solo administradores pueden ver esta página.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return render_template('estadisticas.html', 
                               clientes_regulares=0, 
                               clientes_preferentes=0, 
                               clientes_discapacitados=0, 
                               ocupados=0, 
                               total_lugares=0, 
                               tiempo_promedio=0, 
                               total_clientes=0,
                               ingresos_hoy=0,
                               ingresos_mes=0)
    
    cursor = conexion.cursor()
    
    try:
        # 1. Obtener conteo de clientes por tipo
        cursor.execute("""
            SELECT 
                SUM(CASE WHEN tipo_cliente = 'regular' THEN 1 ELSE 0 END) as regulares,
                SUM(CASE WHEN tipo_cliente = 'preferente' THEN 1 ELSE 0 END) as preferentes,
                SUM(CASE WHEN tipo_cliente = 'discapacitado' THEN 1 ELSE 0 END) as discapacitados,
                COUNT(*) as total_clientes
            FROM clientes
        """)
        row = cursor.fetchone()
        clientes_regulares = row[0] if row else 0
        clientes_preferentes = row[1] if row else 0
        clientes_discapacitados = row[2] if row else 0
        total_clientes = row[3] if row else 0
        
        # 2. Obtener total de lugares y ocupados
        cursor.execute("""
            SELECT 
                COUNT(*) as total_lugares,
                SUM(CASE WHEN estado = 'ocupado' THEN 1 ELSE 0 END) as ocupados,
                SUM(CASE WHEN estado = 'libre' THEN 1 ELSE 0 END) as libres,
                SUM(CASE WHEN estado = 'reservado' THEN 1 ELSE 0 END) as reservados
            FROM lugares_estacionamiento
        """)
        row = cursor.fetchone()
        total_lugares = row[0] if row else 0
        ocupados = row[1] if row else 0
        libres = row[2] if row else 0
        reservados = row[3] if row else 0
        
        # 3. Obtener tiempo promedio de uso (en minutos)
        cursor.execute("""
            SELECT AVG(tiempo_total_minutos)
            FROM registros_estacionamiento
            WHERE estado = 'finalizado' AND tiempo_total_minutos IS NOT NULL
        """)
        row = cursor.fetchone()
        tiempo_promedio = round(row[0], 1) if row and row[0] is not None else 0
        
        # 4. Ingresos hoy
        cursor.execute("""
            SELECT SUM(monto_pagar)
            FROM registros_estacionamiento
            WHERE estado = 'finalizado' AND TRUNC(hora_salida) = TRUNC(SYSDATE)
        """)
        row = cursor.fetchone()
        ingresos_hoy = row[0] if row and row[0] is not None else 0
        
        # 5. Ingresos este mes
        cursor.execute("""
            SELECT SUM(monto_pagar)
            FROM registros_estacionamiento
            WHERE estado = 'finalizado' 
            AND EXTRACT(MONTH FROM hora_salida) = EXTRACT(MONTH FROM SYSDATE)
            AND EXTRACT(YEAR FROM hora_salida) = EXTRACT(YEAR FROM SYSDATE)
        """)
        row = cursor.fetchone()
        ingresos_mes = row[0] if row and row[0] is not None else 0
        
        # 6. Métodos de pago más usados
        cursor.execute("""
            SELECT metodo_pago, COUNT(*) as cantidad
            FROM registros_estacionamiento
            WHERE estado = 'finalizado' AND metodo_pago IS NOT NULL
            GROUP BY metodo_pago
            ORDER BY cantidad DESC
        """)
        metodos_pago = cursor.fetchall()
        
        # 7. Tipos de vehículo más comunes
        cursor.execute("""
            SELECT tipo_vehiculo, COUNT(*) as cantidad
            FROM registros_estacionamiento
            WHERE tipo_vehiculo IS NOT NULL
            GROUP BY tipo_vehiculo
            ORDER BY cantidad DESC
        """)
        tipos_vehiculo = cursor.fetchall()
        
        # 8. Lugares más utilizados
        cursor.execute("""
            SELECT l.numero_lugar, COUNT(r.id_registro) as usos
            FROM registros_estacionamiento r
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            GROUP BY l.numero_lugar
            ORDER BY usos DESC
            FETCH FIRST 10 ROWS ONLY
        """)
        lugares_mas_usados = cursor.fetchall()
        
        return render_template('estadisticas.html',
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
        flash(f'Error al obtener estadísticas: {e}', 'danger')
        return render_template('estadisticas.html', 
                               clientes_regulares=0, 
                               clientes_preferentes=0, 
                               clientes_discapacitados=0, 
                               ocupados=0, 
                               total_lugares=0, 
                               tiempo_promedio=0, 
                               total_clientes=0,
                               ingresos_hoy=0,
                               ingresos_mes=0)
    finally:
        cursor.close()
        conexion.close()

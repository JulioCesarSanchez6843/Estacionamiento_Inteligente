# Modulos/admin.py
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, jsonify, session
from database.conexion import obtener_conexion
from utils.helpers import formatear_fecha, obtener_id_usuario_sesion
from io import BytesIO
from docx import Document
from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from openpyxl import Workbook
import oracledb

admin_bp = Blueprint('admin', __name__)

@admin_bp.route('/tabla_reservas')
def tabla_reservas():
    # Verificar que sea administrador
    if 'rol' not in session or session['rol'] != 'administrativo':
        flash('Acceso denegado. Solo administradores pueden ver esta página.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return render_template('tabla_reservas.html', reservas=[])
    
    cursor = conexion.cursor()
    
    try:
        # Consulta para obtener todas las reservas con información de usuario y lugar
        cursor.execute("""
            SELECT 
                r.id_reserva,
                u.nombre as nombre_usuario,
                u.numero_cuenta,
                u.tipo_usuario,
                l.numero_lugar,
                r.fecha_hora_entrada,
                r.fecha_hora_salida,
                r.fecha_hora_expiracion,
                r.estado,
                r.comentario_reserva
            FROM reservas r
            LEFT JOIN usuarios u ON r.id_usuario = u.id_usuario
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            ORDER BY r.fecha_hora_entrada DESC
        """)
        
        reservas = cursor.fetchall()
        
        # Formatear las fechas para mostrar mejor
        reservas_formateadas = []
        for reserva in reservas:
            reserva_dict = {
                'id_reserva': reserva[0],
                'nombre_usuario': reserva[1] or 'Invitado',
                'numero_cuenta': reserva[2] or reserva[9] or 'N/A',  # Si es invitado, usar comentario_reserva
                'tipo_usuario': reserva[3] or 'invitado',
                'numero_lugar': reserva[4],
                'fecha_hora_entrada': formatear_fecha(reserva[5]) if reserva[5] else 'N/A',
                'fecha_hora_salida': formatear_fecha(reserva[6]) if reserva[6] else 'En curso',
                'fecha_hora_expiracion': formatear_fecha(reserva[7]) if reserva[7] else 'N/A',
                'estado': reserva[8],
                'comentario_reserva': reserva[9]
            }
            reservas_formateadas.append(reserva_dict)
        
        return render_template('tabla_reservas.html', reservas=reservas_formateadas)
        
    except oracledb.Error as e:
        flash(f'Error al obtener reservas: {e}', 'danger')
        return render_template('tabla_reservas.html', reservas=[])
    finally:
        cursor.close()
        conexion.close()

@admin_bp.route('/eliminar_reserva/<int:id_reserva>')
def eliminar_reserva(id_reserva):
    if 'rol' not in session or session['rol'] != 'administrativo':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return redirect(url_for('admin.tabla_reservas'))
    
    cursor = conexion.cursor()
    
    try:
        # Obtener información de la reserva antes de eliminar
        cursor.execute("""
            SELECT l.numero_lugar FROM reservas r
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            WHERE r.id_reserva = :id
        """, {'id': id_reserva})
        
        resultado = cursor.fetchone()
        
        if resultado:
            numero_lugar = resultado[0]
            
            # Eliminar la reserva
            cursor.execute("DELETE FROM reservas WHERE id_reserva = :id", {'id': id_reserva})
            
            # Liberar el lugar si estaba reservado
            cursor.execute("""
                UPDATE lugares_estacionamiento 
                SET estado = 'libre' 
                WHERE numero_lugar = :num AND estado = 'reservado'
            """, {'num': numero_lugar})
            
            conexion.commit()
            flash(f'Reserva {id_reserva} eliminada y lugar {numero_lugar} liberado', 'success')
        else:
            flash('Reserva no encontrada', 'danger')
            
    except oracledb.Error as e:
        flash(f'Error al eliminar reserva: {e}', 'danger')
        conexion.rollback()
    finally:
        cursor.close()
        conexion.close()
    
    return redirect(url_for('admin.tabla_reservas'))

@admin_bp.route('/tabla_usuarios')
def tabla_usuarios():
    if 'rol' not in session or session['rol'] != 'administrativo':
        flash('Acceso denegado. Solo administradores pueden ver esta página.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return render_template('tabla_usuarios.html', usuarios=[])
    
    cursor = conexion.cursor()
    
    try:
        # Obtener todos los usuarios
        cursor.execute("""
            SELECT 
                id_usuario,
                numero_cuenta,
                nombre,
                correo_institucional,
                tipo_usuario,
                fecha_registro
            FROM usuarios
            ORDER BY fecha_registro DESC
        """)
        
        usuarios = cursor.fetchall()
        
        # Formatear las fechas
        usuarios_formateados = []
        for usuario in usuarios:
            usuario_dict = {
                'id_usuario': usuario[0],
                'numero_cuenta': usuario[1],
                'nombre': usuario[2],
                'correo_institucional': usuario[3],
                'tipo_usuario': usuario[4],
                'fecha_registro': formatear_fecha(usuario[5]) if usuario[5] else 'N/A'
            }
            usuarios_formateados.append(usuario_dict)
        
        return render_template('tabla_usuarios.html', usuarios=usuarios_formateados)
        
    except oracledb.Error as e:
        flash(f'Error al obtener usuarios: {e}', 'danger')
        return render_template('tabla_usuarios.html', usuarios=[])
    finally:
        cursor.close()
        conexion.close()

@admin_bp.route('/editar_usuario/<int:id>', methods=['GET'])
def editar_usuario(id):
    if 'rol' not in session or session['rol'] != 'administrativo':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return redirect(url_for('admin.tabla_usuarios'))
    
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            SELECT id_usuario, numero_cuenta, nombre, correo_institucional, tipo_usuario
            FROM usuarios
            WHERE id_usuario = :id
        """, {'id': id})
        
        usuario = cursor.fetchone()
        
        if not usuario:
            flash('Usuario no encontrado', 'danger')
            return redirect(url_for('admin.tabla_usuarios'))
        
        usuario_dict = {
            'id_usuario': usuario[0],
            'numero_cuenta': usuario[1],
            'nombre': usuario[2],
            'correo_institucional': usuario[3],
            'tipo_usuario': usuario[4]
        }
        
        return render_template('editar_usuario.html', usuario=usuario_dict)
        
    except oracledb.Error as e:
        flash(f'Error al obtener usuario: {e}', 'danger')
        return redirect(url_for('admin.tabla_usuarios'))
    finally:
        cursor.close()
        conexion.close()

@admin_bp.route('/actualizar_usuario/<int:id>', methods=['POST'])
def actualizar_usuario(id):
    if 'rol' not in session or session['rol'] != 'administrativo':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    # Obtener datos del formulario
    nombre = request.form.get('nombre')
    correo = request.form.get('correo')
    tipo = request.form.get('tipo')
    
    if not all([nombre, correo, tipo]):
        flash('Todos los campos son obligatorios', 'danger')
        return redirect(url_for('admin.editar_usuario', id=id))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return redirect(url_for('admin.tabla_usuarios'))
    
    cursor = conexion.cursor()
    
    try:
        # Verificar si el correo ya existe en otro usuario
        cursor.execute("""
            SELECT id_usuario FROM usuarios 
            WHERE correo_institucional = :correo AND id_usuario != :id
        """, {'correo': correo, 'id': id})
        
        if cursor.fetchone():
            flash('El correo ya está registrado por otro usuario', 'danger')
            return redirect(url_for('admin.editar_usuario', id=id))
        
        # Actualizar usuario
        cursor.execute("""
            UPDATE usuarios 
            SET nombre = :nombre, 
                correo_institucional = :correo,
                tipo_usuario = :tipo
            WHERE id_usuario = :id
        """, {
            'nombre': nombre,
            'correo': correo,
            'tipo': tipo,
            'id': id
        })
        
        conexion.commit()
        flash('Usuario actualizado exitosamente', 'success')
        
    except oracledb.Error as e:
        flash(f'Error al actualizar usuario: {e}', 'danger')
        conexion.rollback()
    finally:
        cursor.close()
        conexion.close()
    
    return redirect(url_for('admin.tabla_usuarios'))

@admin_bp.route('/eliminar_usuario/<int:id>')
def eliminar_usuario(id):
    if 'rol' not in session or session['rol'] != 'administrativo':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return redirect(url_for('admin.tabla_usuarios'))
    
    cursor = conexion.cursor()
    
    try:
        # Obtener información del usuario antes de eliminar
        cursor.execute("""
            SELECT nombre, tipo_usuario FROM usuarios 
            WHERE id_usuario = :id
        """, {'id': id})
        
        usuario = cursor.fetchone()
        
        if not usuario:
            flash('Usuario no encontrado', 'danger')
            return redirect(url_for('admin.tabla_usuarios'))
        
        nombre_usuario = usuario[0]
        tipo_usuario = usuario[1]
        
        # No permitir eliminar administradores si es el único
        if tipo_usuario == 'administrativo':
            cursor.execute("SELECT COUNT(*) FROM usuarios WHERE tipo_usuario = 'administrativo'")
            total_admins = cursor.fetchone()[0]
            
            if total_admins <= 1:
                flash('No se puede eliminar el único administrador', 'danger')
                return redirect(url_for('admin.tabla_usuarios'))
        
        # Eliminar usuario
        cursor.execute("DELETE FROM usuarios WHERE id_usuario = :id", {'id': id})
        
        conexion.commit()
        flash(f'Usuario {nombre_usuario} eliminado exitosamente', 'success')
        
    except oracledb.Error as e:
        flash(f'Error al eliminar usuario: {e}', 'danger')
        conexion.rollback()
    finally:
        cursor.close()
        conexion.close()
    
    return redirect(url_for('admin.tabla_usuarios'))

@admin_bp.route('/exportar_docx')
def exportar_docx():
    if 'rol' not in session or session['rol'] != 'administrativo':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    try:
        # Crear documento Word
        doc = Document()
        doc.add_heading('Reporte de Reservas', 0)
        
        conexion = obtener_conexion()
        cursor = conexion.cursor()
        
        # Obtener reservas
        cursor.execute("""
            SELECT r.id_reserva, u.nombre, l.numero_lugar, 
                   r.fecha_hora_entrada, r.estado
            FROM reservas r
            LEFT JOIN usuarios u ON r.id_usuario = u.id_usuario
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            ORDER BY r.fecha_hora_entrada DESC
        """)
        
        reservas = cursor.fetchall()
        
        # Agregar tabla
        table = doc.add_table(rows=1, cols=5)
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = 'ID'
        hdr_cells[1].text = 'Usuario'
        hdr_cells[2].text = 'Lugar'
        hdr_cells[3].text = 'Fecha Entrada'
        hdr_cells[4].text = 'Estado'
        
        for reserva in reservas:
            row_cells = table.add_row().cells
            row_cells[0].text = str(reserva[0])
            row_cells[1].text = reserva[1] or 'Invitado'
            row_cells[2].text = str(reserva[2])
            row_cells[3].text = formatear_fecha(reserva[3]) if reserva[3] else 'N/A'
            row_cells[4].text = reserva[4]
        
        cursor.close()
        conexion.close()
        
        # Guardar en memoria
        f = BytesIO()
        doc.save(f)
        f.seek(0)
        
        return send_file(
            f,
            as_attachment=True,
            download_name='reservas_estacionamiento.docx',
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )
        
    except Exception as e:
        flash(f'Error al exportar: {e}', 'danger')
        return redirect(url_for('admin.tabla_reservas'))

@admin_bp.route('/exportar_pdf')
def exportar_pdf():
    if 'rol' not in session or session['rol'] != 'administrativo':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    try:
        # Crear PDF
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(letter))
        elements = []
        
        # Título
        styles = getSampleStyleSheet()
        title = Paragraph("Reporte de Reservas - Estacionamiento FI UAEMex", styles['Title'])
        elements.append(title)
        elements.append(Spacer(1, 12))
        
        conexion = obtener_conexion()
        cursor = conexion.cursor()
        
        # Obtener reservas
        cursor.execute("""
            SELECT r.id_reserva, u.nombre, l.numero_lugar, 
                   r.fecha_hora_entrada, r.estado
            FROM reservas r
            LEFT JOIN usuarios u ON r.id_usuario = u.id_usuario
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            ORDER BY r.fecha_hora_entrada DESC
        """)
        
        reservas = cursor.fetchall()
        
        # Crear tabla
        data = [['ID', 'Usuario', 'Lugar', 'Fecha Entrada', 'Estado']]
        for reserva in reservas:
            fecha = formatear_fecha(reserva[3]) if reserva[3] else 'N/A'
            data.append([
                str(reserva[0]),
                reserva[1] or 'Invitado',
                str(reserva[2]),
                fecha,
                reserva[4]
            ])
        
        table = Table(data)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
        ]))
        
        elements.append(table)
        doc.build(elements)
        
        cursor.close()
        conexion.close()
        
        buffer.seek(0)
        
        return send_file(
            buffer,
            as_attachment=True,
            download_name='reservas_estacionamiento.pdf',
            mimetype='application/pdf'
        )
        
    except Exception as e:
        flash(f'Error al exportar PDF: {e}', 'danger')
        return redirect(url_for('admin.tabla_reservas'))

@admin_bp.route('/exportar_xlsx')
def exportar_xlsx():
    if 'rol' not in session or session['rol'] != 'administrativo':
        flash('Acceso denegado.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    try:
        # Crear archivo Excel
        wb = Workbook()
        ws = wb.active
        ws.title = "Reservas"
        
        # Encabezados
        ws.append(['ID', 'Usuario', 'Lugar', 'Fecha Entrada', 'Estado'])
        
        conexion = obtener_conexion()
        cursor = conexion.cursor()
        
        # Obtener reservas
        cursor.execute("""
            SELECT r.id_reserva, u.nombre, l.numero_lugar, 
                   r.fecha_hora_entrada, r.estado
            FROM reservas r
            LEFT JOIN usuarios u ON r.id_usuario = u.id_usuario
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            ORDER BY r.fecha_hora_entrada DESC
        """)
        
        reservas = cursor.fetchall()
        
        for reserva in reservas:
            fecha = formatear_fecha(reserva[3]) if reserva[3] else 'N/A'
            ws.append([
                reserva[0],
                reserva[1] or 'Invitado',
                reserva[2],
                fecha,
                reserva[4]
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
            download_name='reservas_estacionamiento.xlsx',
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
    except Exception as e:
        flash(f'Error al exportar Excel: {e}', 'danger')
        return redirect(url_for('admin.tabla_reservas'))

@admin_bp.route('/estadisticas')
def estadisticas():
    if 'rol' not in session or session['rol'] != 'administrativo':
        flash('Acceso denegado. Solo administradores pueden ver esta página.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        # Pasar las variables que el HTML espera con valores por defecto
        return render_template('estadisticas.html', 
                               estudiantes=0, 
                               administrativos=0, 
                               invitados=0, 
                               ocupados=0, 
                               total_lugares=0, 
                               tiempo_promedio=0, 
                               total_usuarios=0)
    
    cursor = conexion.cursor()
    
    try:
        # 1. Obtener conteo de usuarios por tipo
        cursor.execute("""
            SELECT 
                SUM(CASE WHEN tipo_usuario = 'estudiante' THEN 1 ELSE 0 END) as estudiantes,
                SUM(CASE WHEN tipo_usuario = 'administrativo' THEN 1 ELSE 0 END) as administrativos,
                SUM(CASE WHEN tipo_usuario = 'invitado' THEN 1 ELSE 0 END) as invitados,
                COUNT(*) as total_usuarios
            FROM usuarios
        """)
        row = cursor.fetchone()
        estudiantes = row[0] if row else 0
        administrativos = row[1] if row else 0
        invitados = row[2] if row else 0
        total_usuarios = row[3] if row else 0
        
        # 2. Obtener total de lugares y ocupados
        cursor.execute("""
            SELECT 
                COUNT(*) as total_lugares,
                SUM(CASE WHEN estado = 'ocupado' THEN 1 ELSE 0 END) as ocupados
            FROM lugares_estacionamiento
        """)
        row = cursor.fetchone()
        total_lugares = row[0] if row else 0
        ocupados = row[1] if row else 0
        
        # 3. Obtener tiempo promedio de uso (en horas) - CORREGIDO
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
        row = cursor.fetchone()
        tiempo_promedio = round(row[0], 2) if row and row[0] is not None else 0
        
        # Pasar las variables individuales que el HTML espera
        return render_template('estadisticas.html',
                               estudiantes=estudiantes,
                               administrativos=administrativos,
                               invitados=invitados,
                               ocupados=ocupados,
                               total_lugares=total_lugares,
                               tiempo_promedio=tiempo_promedio,
                               total_usuarios=total_usuarios)
        
    except oracledb.Error as e:
        flash(f'Error al obtener estadísticas: {e}', 'danger')
        return render_template('estadisticas.html', 
                               estudiantes=0, 
                               administrativos=0, 
                               invitados=0, 
                               ocupados=0, 
                               total_lugares=0, 
                               tiempo_promedio=0, 
                               total_usuarios=0)
    finally:
        cursor.close()
        conexion.close()
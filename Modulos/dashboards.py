# Modulos/dashboards.py - VERSIÓN COMPLETA CORREGIDA (ORGANIZADO POR ZONAS)
from flask import Blueprint, render_template, session, redirect, url_for, flash, jsonify, request
from database.conexion import obtener_conexion
from utils.helpers import obtener_estadisticas_rapidas, obtener_info_cliente, verificar_horario_apertura
import oracledb
from datetime import datetime

dashboards_bp = Blueprint('dashboards', __name__)

def cargar_lugares_por_zona():
    """Función para cargar todos los lugares del estacionamiento agrupados por zona"""
    conexion = obtener_conexion()
    if not conexion:
        return {}
    
    cursor = conexion.cursor()
    
    try:
        # Obtener TODOS los lugares ordenados por zona y número
        cursor.execute("""
            SELECT 
                numero_lugar,
                estado,
                tipo_lugar,
                zona,
                tarifa_hora,
                reservado_para
            FROM lugares_estacionamiento 
            ORDER BY 
                CASE zona 
                    WHEN 'General' THEN 1
                    WHEN 'Discapacitados' THEN 2
                    WHEN 'Motos' THEN 3
                    WHEN 'Preferente' THEN 4
                    WHEN 'Camiones Carga' THEN 5
                    ELSE 6
                END,
                numero_lugar
        """)
        
        # Agrupar por zona
        lugares_por_zona = {}
        
        for row in cursor.fetchall():
            lugar = {
                'numero': row[0],
                'estado': row[1].lower() if row[1] else 'libre',
                'tipo': row[2],
                'zona': row[3],
                'tarifa': float(row[4]) if row[4] else 0.0,
                'reservado_para': row[5] or ''
            }
            
            zona = row[3]
            if zona not in lugares_por_zona:
                lugares_por_zona[zona] = []
            lugares_por_zona[zona].append(lugar)
        
        return lugares_por_zona
        
    except Exception as e:
        print(f"Error cargando estacionamiento: {e}")
        return {}
    finally:
        cursor.close()
        conexion.close()

def organizar_en_filas(lugares, lugares_por_fila=10):
    """Organizar los lugares en filas para mejor visualización"""
    if not lugares:
        return []
    
    resultado = []
    fila_actual = []
    
    for i, lugar in enumerate(lugares):
        fila_actual.append(lugar)
        
        # Si la fila está llena o es el último lugar
        if len(fila_actual) == lugares_por_fila or i == len(lugares) - 1:
            resultado.append(fila_actual.copy())
            fila_actual = []
    
    return resultado

def calcular_estadisticas_zonas(zonas_organizadas):
    """Calcular estadísticas de cada zona"""
    estadisticas_zonas = {}
    
    for zona, filas in zonas_organizadas.items():
        total = 0
        libres = 0
        ocupados = 0
        reservados = 0
        
        for fila in filas:
            total += len(fila)
            for lugar in fila:
                if lugar['estado'] == 'libre':
                    libres += 1
                elif lugar['estado'] == 'ocupado':
                    ocupados += 1
                elif lugar['estado'] == 'reservado':
                    reservados += 1
        
        estadisticas_zonas[zona] = {
            'total': total,
            'libres': libres,
            'ocupados': ocupados,
            'reservados': reservados
        }
    
    return estadisticas_zonas

@dashboards_bp.route('/dashboard_admin')
def dashboard_admin():
    """Dashboard para administradores del centro comercial"""
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado. Solo administradores pueden acceder.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    # Obtener estadísticas rápidas
    estadisticas = obtener_estadisticas_rapidas()
    
    # Asegurarse de que ingresos_hoy tenga un valor por defecto
    if 'ingresos_hoy' not in estadisticas:
        estadisticas['ingresos_hoy'] = 0.0
    else:
        # Convertir a float si es None o string
        if estadisticas['ingresos_hoy'] is None:
            estadisticas['ingresos_hoy'] = 0.0
        elif isinstance(estadisticas['ingresos_hoy'], str):
            try:
                estadisticas['ingresos_hoy'] = float(estadisticas['ingresos_hoy'])
            except:
                estadisticas['ingresos_hoy'] = 0.0
    
    # Cargar lugares agrupados por zona
    lugares_por_zona = cargar_lugares_por_zona()
    
    # Si no hay lugares en la BD, crear datos de ejemplo según las zonas
    if not lugares_por_zona:
        lugares_por_zona = {
            'General': [],
            'Discapacitados': [],
            'Motos': [],
            'Preferente': [],
            'Camiones Carga': []
        }
        
        # Crear 70 lugares GENERALES
        for i in range(1, 71):
            estado = 'libre' if i % 7 != 0 else 'ocupado'
            lugares_por_zona['General'].append({
                'numero': f'G-{i:03d}',
                'estado': estado,
                'tipo': 'general',
                'zona': 'General',
                'tarifa': 25.00,
                'reservado_para': ''
            })
        
        # Crear 10 lugares DISCAPACITADOS
        for i in range(1, 11):
            estado = 'libre' if i % 3 != 0 else 'ocupado'
            lugares_por_zona['Discapacitados'].append({
                'numero': f'D-{i:03d}',
                'estado': estado,
                'tipo': 'discapacitado',
                'zona': 'Discapacitados',
                'tarifa': 0.00,
                'reservado_para': ''
            })
        
        # Crear 12 lugares MOTOS
        for i in range(1, 13):
            estado = 'libre' if i % 4 != 0 else 'ocupado'
            lugares_por_zona['Motos'].append({
                'numero': f'M-{i:03d}',
                'estado': estado,
                'tipo': 'motos',
                'zona': 'Motos',
                'tarifa': 15.00,
                'reservado_para': ''
            })
        
        # Crear 20 lugares PREFERENTES
        for i in range(1, 21):
            estado = 'libre' if i % 5 != 0 else 'ocupado'
            lugares_por_zona['Preferente'].append({
                'numero': f'P-{i:03d}',
                'estado': estado,
                'tipo': 'preferente',
                'zona': 'Preferente',
                'tarifa': 10.00,
                'reservado_para': 'Reservado para proveedores/empleados'
            })
        
        # Crear 5 lugares CAMIONES
        for i in range(1, 6):
            estado = 'libre' if i != 2 else 'ocupado'
            lugares_por_zona['Camiones Carga'].append({
                'numero': f'C-{i:03d}',
                'estado': estado,
                'tipo': 'camion_carga',
                'zona': 'Camiones Carga',
                'tarifa': 0.00,
                'reservado_para': 'Reservado para camiones de carga'
            })
    
    # Organizar cada zona en filas para la visualización
    zonas_organizadas = {}
    for zona, lugares in lugares_por_zona.items():
        # Organizar en filas de 10 lugares cada una (o menos dependiendo de la zona)
        lugares_por_fila = 10
        if zona == 'Discapacitados':
            lugares_por_fila = 5
        elif zona == 'Camiones Carga':
            lugares_por_fila = 5
        elif zona == 'Motos':
            lugares_por_fila = 6
        
        zonas_organizadas[zona] = organizar_en_filas(lugares, lugares_por_fila)
    
    # Calcular estadísticas por zona
    estadisticas_zonas = calcular_estadisticas_zonas(zonas_organizadas)
    
    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return render_template('dashboard_admin.html', 
                             estadisticas=estadisticas,
                             registros_activos=[],
                             lugares_totales=0,
                             lugares_disponibles=0,
                             horario_abierto=False,
                             nombre_admin=session.get('nombre', 'Administrador'),
                             zonas_organizadas=zonas_organizadas,
                             estadisticas_zonas=estadisticas_zonas)
    
    cursor = conexion.cursor()
    
    try:
        # Obtener registros de estacionamiento activos
        cursor.execute("""
            SELECT r.id_registro, c.nombre, c.correo_electronico, 
                   r.placa_vehiculo, r.tipo_vehiculo, 
                   l.numero_lugar, l.zona, l.tipo_lugar, l.tarifa_hora,
                   TO_CHAR(r.hora_entrada, 'DD/MM/YYYY HH24:MI') as hora_entrada,
                   r.estado, r.observaciones
            FROM registros_estacionamiento r
            LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            WHERE r.estado = 'activo'
            ORDER BY r.hora_entrada DESC
        """)
        
        registros_activos = []
        for row in cursor.fetchall():
            registros_activos.append({
                'id_registro': row[0],
                'nombre_cliente': row[1] or 'Invitado',
                'correo': row[2] or 'No especificado',
                'placa': row[3],
                'tipo_vehiculo': row[4],
                'numero_lugar': row[5],
                'zona': row[6],
                'tipo_lugar': row[7],
                'tarifa_hora': float(row[8]) if row[8] else 0.0,
                'hora_entrada': row[9],
                'estado': row[10],
                'observaciones': row[11] or ''
            })
        
        # Obtener conteo de lugares
        cursor.execute("""
            SELECT COUNT(*) as total,
                   SUM(CASE WHEN estado = 'libre' THEN 1 ELSE 0 END) as libres,
                   SUM(CASE WHEN estado = 'ocupado' THEN 1 ELSE 0 END) as ocupados,
                   SUM(CASE WHEN estado = 'reservado' THEN 1 ELSE 0 END) as reservados
            FROM lugares_estacionamiento
        """)
        
        lugares_data = cursor.fetchone()
        lugares_totales = lugares_data[0] if lugares_data else 0
        lugares_disponibles = lugares_data[1] if lugares_data else 0
        
        # Verificar horario
        horario_abierto = verificar_horario_apertura()
        
        # Actualizar estadísticas con datos reales
        if estadisticas:
            estadisticas['libres'] = lugares_disponibles
            estadisticas['ocupados'] = lugares_data[2] if lugares_data else 0
            estadisticas['reservados'] = lugares_data[3] if lugares_data else 0
            estadisticas['total_lugares'] = lugares_totales
        
        return render_template(
            'dashboard_admin.html',
            estadisticas=estadisticas,
            registros_activos=registros_activos,
            lugares_totales=lugares_totales,
            lugares_disponibles=lugares_disponibles,
            horario_abierto=horario_abierto,
            nombre_admin=session.get('nombre', 'Administrador'),
            zonas_organizadas=zonas_organizadas,
            estadisticas_zonas=estadisticas_zonas
        )
        
    except Exception as e:
        print(f"Error en dashboard_admin: {e}")
        flash(f'Error al cargar datos: {e}', 'danger')
        return render_template('dashboard_admin.html', 
                             estadisticas=estadisticas,
                             registros_activos=[],
                             lugares_totales=0,
                             lugares_disponibles=0,
                             horario_abierto=False,
                             nombre_admin=session.get('nombre', 'Administrador'),
                             zonas_organizadas=zonas_organizadas,
                             estadisticas_zonas=estadisticas_zonas)
    finally:
        cursor.close()
        conexion.close()

@dashboards_bp.route('/dashboard_cliente')
def dashboard_cliente():
    """Dashboard para clientes regulares"""
    if 'rol' not in session or session['rol'] != 'regular':
        flash('Acceso denegado. Solo clientes regulares pueden acceder.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    # Obtener información del cliente
    id_cliente = session.get('id_cliente')
    nombre_cliente = session.get('nombre', 'Cliente')
    info_cliente = obtener_info_cliente(id_cliente)
    
    # Verificar si la información del cliente existe
    if not info_cliente:
        # Crear información por defecto si no existe
        info_cliente = {
            'tipo_cliente': 'regular',
            'placa': 'No registrada',
            'tipo_vehiculo': 'Auto'
        }
    else:
        # Asegurarse de que todas las claves existan
        info_cliente.setdefault('tipo_cliente', 'regular')
        info_cliente.setdefault('placa', 'No registrada')
        info_cliente.setdefault('tipo_vehiculo', 'Auto')
    
    # Cargar lugares por zona
    lugares_por_zona = cargar_lugares_por_zona()
    
    # Si no hay lugares en la BD, crear datos de ejemplo
    if not lugares_por_zona:
        lugares_por_zona = {
            'General': [],
            'Discapacitados': [],
            'Motos': [],
            'Preferente': [],
            'Camiones Carga': []
        }
        
        # Crear 70 lugares GENERALES
        for i in range(1, 71):
            estado = 'libre' if i % 7 != 0 else 'ocupado'
            lugares_por_zona['General'].append({
                'numero': f'{i}',
                'estado': estado,
                'tipo': 'general',
                'zona': 'General',
                'tarifa': 25.00,
                'reservado_para': ''
            })
        
        # Crear 10 lugares DISCAPACITADOS
        for i in range(1, 11):
            estado = 'libre' if i % 3 != 0 else 'ocupado'
            lugares_por_zona['Discapacitados'].append({
                'numero': f'{i+100}',
                'estado': estado,
                'tipo': 'discapacitado',
                'zona': 'Discapacitados',
                'tarifa': 0.00,
                'reservado_para': ''
            })
        
        # Crear 12 lugares MOTOS
        for i in range(1, 13):
            estado = 'libre' if i % 4 != 0 else 'ocupado'
            lugares_por_zona['Motos'].append({
                'numero': f'{i+200}',
                'estado': estado,
                'tipo': 'motos',
                'zona': 'Motos',
                'tarifa': 15.00,
                'reservado_para': ''
            })
        
        # Crear 20 lugares PREFERENTES
        for i in range(1, 21):
            estado = 'libre' if i % 5 != 0 else 'ocupado'
            lugares_por_zona['Preferente'].append({
                'numero': f'{i+300}',
                'estado': estado,
                'tipo': 'preferente',
                'zona': 'Preferente',
                'tarifa': 10.00,
                'reservado_para': 'Reservado para proveedores/empleados'
            })
        
        # Crear 5 lugares CAMIONES
        for i in range(1, 6):
            estado = 'libre' if i != 2 else 'ocupado'
            lugares_por_zona['Camiones Carga'].append({
                'numero': f'{i+400}',
                'estado': estado,
                'tipo': 'camion_carga',
                'zona': 'Camiones Carga',
                'tarifa': 0.00,
                'reservado_para': 'Reservado para camiones de carga'
            })
    
    # Preparar datos para cada zona
    datos_generales = []
    datos_discapacitados = []
    datos_motos = []
    datos_preferentes = []
    datos_camiones = []
    
    # Verificar si el cliente tiene reserva activa
    reserva_activa = obtener_reserva_activa_cliente(id_cliente)
    lugar_reservado = reserva_activa['numero_lugar'] if reserva_activa else None
    
    # Función para formatear lugar
    def formatear_lugar(lugar_dict, es_mi_reserva=False):
        return {
            'numero': lugar_dict['numero'],
            'estado': lugar_dict['estado'],
            'tipo': lugar_dict['tipo'],
            'zona': lugar_dict['zona'],
            'tarifa': lugar_dict['tarifa'],
            'es_mi_reserva': es_mi_reserva,
            'tiempo_restante': 15 if es_mi_reserva else 0
        }
    
    # Procesar lugares generales
    if 'General' in lugares_por_zona:
        for lugar in lugares_por_zona['General']:
            es_mi_reserva = (lugar['numero'] == lugar_reservado)
            datos_generales.append(formatear_lugar(lugar, es_mi_reserva))
    
    # Procesar lugares discapacitados
    if 'Discapacitados' in lugares_por_zona:
        for lugar in lugares_por_zona['Discapacitados']:
            es_mi_reserva = (lugar['numero'] == lugar_reservado)
            datos_discapacitados.append(formatear_lugar(lugar, es_mi_reserva))
    
    # Procesar lugares motos
    if 'Motos' in lugares_por_zona:
        for lugar in lugares_por_zona['Motos']:
            es_mi_reserva = (lugar['numero'] == lugar_reservado)
            datos_motos.append(formatear_lugar(lugar, es_mi_reserva))
    
    # Procesar lugares preferentes
    if 'Preferente' in lugares_por_zona:
        for lugar in lugares_por_zona['Preferente']:
            es_mi_reserva = (lugar['numero'] == lugar_reservado)
            datos_preferentes.append(formatear_lugar(lugar, es_mi_reserva))
    
    # Procesar lugares camiones
    if 'Camiones Carga' in lugares_por_zona:
        for lugar in lugares_por_zona['Camiones Carga']:
            es_mi_reserva = (lugar['numero'] == lugar_reservado)
            datos_camiones.append(formatear_lugar(lugar, es_mi_reserva))
    
    # Verificar horario
    horario_abierto = verificar_horario_apertura()
    
    return render_template(
        'dashboard_cliente.html',
        nombre=nombre_cliente,
        cliente_info=info_cliente,
        datos_generales=datos_generales,
        datos_discapacitados=datos_discapacitados,
        datos_motos=datos_motos,
        datos_preferentes=datos_preferentes,
        datos_camiones=datos_camiones,
        horario_abierto=horario_abierto
    )

def obtener_reserva_activa_cliente(id_cliente):
    """Obtener la reserva activa de un cliente"""
    if not id_cliente:
        return None
    
    conexion = obtener_conexion()
    if not conexion:
        return None
    
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            SELECT r.id_reserva, r.id_lugar, l.numero_lugar, l.zona, l.tarifa_hora,
                   r.fecha_reserva, r.hora_expiracion, r.estado
            FROM reservas r
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            WHERE r.id_cliente = :id_cliente 
            AND r.estado = 'activa'
            AND r.hora_expiracion > SYSDATE
        """, {'id_cliente': id_cliente})
        
        row = cursor.fetchone()
        if row:
            return {
                'id_reserva': row[0],
                'id_lugar': row[1],
                'numero_lugar': row[2],
                'zona': row[3],
                'tarifa': float(row[4]) if row[4] else 0.0,
                'fecha_reserva': row[5],
                'hora_expiracion': row[6],
                'estado': row[7]
            }
        return None
        
    except Exception as e:
        print(f"Error obteniendo reserva activa: {e}")
        return None
    finally:
        cursor.close()
        conexion.close()

@dashboards_bp.route('/dashboard_preferente')
def dashboard_preferente():
    """Dashboard para clientes preferentes"""
    if 'rol' not in session or session['rol'] != 'preferente':
        flash('Acceso denegado. Solo clientes preferentes pueden acceder.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    # Obtener información del cliente
    id_cliente = session.get('id_cliente')
    nombre_cliente = session.get('nombre', 'Cliente Preferente')
    info_cliente = obtener_info_cliente(id_cliente)
    
    # Verificar si la información del cliente existe
    if not info_cliente:
        info_cliente = {
            'tipo_cliente': 'preferente',
            'placa': 'No registrada',
            'tipo_vehiculo': 'Auto'
        }
    else:
        info_cliente.setdefault('tipo_cliente', 'preferente')
        info_cliente.setdefault('placa', 'No registrada')
        info_cliente.setdefault('tipo_vehiculo', 'Auto')
    
    # Cargar lugares por zona
    lugares_por_zona = cargar_lugares_por_zona()
    
    # Si no hay lugares en la BD, crear datos de ejemplo
    if not lugares_por_zona:
        lugares_por_zona = {
            'General': [],
            'Discapacitados': [],
            'Motos': [],
            'Preferente': [],
            'Camiones Carga': []
        }
        
        # Crear 70 lugares GENERALES
        for i in range(1, 71):
            estado = 'libre' if i % 7 != 0 else 'ocupado'
            lugares_por_zona['General'].append({
                'numero': f'{i}',
                'estado': estado,
                'tipo': 'general',
                'zona': 'General',
                'tarifa': 25.00,
                'reservado_para': ''
            })
        
        # Crear 10 lugares DISCAPACITADOS
        for i in range(1, 11):
            estado = 'libre' if i % 3 != 0 else 'ocupado'
            lugares_por_zona['Discapacitados'].append({
                'numero': f'{i+100}',
                'estado': estado,
                'tipo': 'discapacitado',
                'zona': 'Discapacitados',
                'tarifa': 0.00,
                'reservado_para': ''
            })
        
        # Crear 12 lugares MOTOS
        for i in range(1, 13):
            estado = 'libre' if i % 4 != 0 else 'ocupado'
            lugares_por_zona['Motos'].append({
                'numero': f'{i+200}',
                'estado': estado,
                'tipo': 'motos',
                'zona': 'Motos',
                'tarifa': 15.00,
                'reservado_para': ''
            })
        
        # Crear 20 lugares PREFERENTES
        for i in range(1, 21):
            estado = 'libre' if i % 5 != 0 else 'ocupado'
            lugares_por_zona['Preferente'].append({
                'numero': f'{i+300}',
                'estado': estado,
                'tipo': 'preferente',
                'zona': 'Preferente',
                'tarifa': 10.00,
                'reservado_para': 'Reservado para proveedores/empleados'
            })
        
        # Crear 5 lugares CAMIONES
        for i in range(1, 6):
            estado = 'libre' if i != 2 else 'ocupado'
            lugares_por_zona['Camiones Carga'].append({
                'numero': f'{i+400}',
                'estado': estado,
                'tipo': 'camion_carga',
                'zona': 'Camiones Carga',
                'tarifa': 0.00,
                'reservado_para': 'Reservado para camiones de carga'
            })
    
    # Preparar datos para cada zona
    datos_generales = []
    datos_discapacitados = []
    datos_motos = []
    datos_preferentes = []
    datos_camiones = []
    
    # Verificar si el cliente tiene reserva activa
    reserva_activa = obtener_reserva_activa_cliente(id_cliente)
    lugar_reservado = reserva_activa['numero_lugar'] if reserva_activa else None
    
    # Función para formatear lugar
    def formatear_lugar(lugar_dict, es_mi_reserva=False):
        return {
            'numero': lugar_dict['numero'],
            'estado': lugar_dict['estado'],
            'tipo': lugar_dict['tipo'],
            'zona': lugar_dict['zona'],
            'tarifa': lugar_dict['tarifa'],
            'es_mi_reserva': es_mi_reserva,
            'tiempo_restante': 15 if es_mi_reserva else 0
        }
    
    # Procesar lugares preferentes (prioridad para clientes preferentes)
    if 'Preferente' in lugares_por_zona:
        for lugar in lugares_por_zona['Preferente']:
            es_mi_reserva = (lugar['numero'] == lugar_reservado)
            datos_preferentes.append(formatear_lugar(lugar, es_mi_reserva))
    
    # Procesar lugares generales (también disponibles para preferentes)
    if 'General' in lugares_por_zona:
        for lugar in lugares_por_zona['General']:
            es_mi_reserva = (lugar['numero'] == lugar_reservado)
            datos_generales.append(formatear_lugar(lugar, es_mi_reserva))
    
    # Procesar otras zonas (solo para mostrar)
    if 'Discapacitados' in lugares_por_zona:
        for lugar in lugares_por_zona['Discapacitados']:
            datos_discapacitados.append(formatear_lugar(lugar))
    
    if 'Motos' in lugares_por_zona:
        for lugar in lugares_por_zona['Motos']:
            datos_motos.append(formatear_lugar(lugar))
    
    if 'Camiones Carga' in lugares_por_zona:
        for lugar in lugares_por_zona['Camiones Carga']:
            datos_camiones.append(formatear_lugar(lugar))
    
    # Verificar horario
    horario_abierto = verificar_horario_apertura()
    
    return render_template(
        'dashboard_preferente.html',
        nombre=nombre_cliente,
        cliente_info=info_cliente,
        datos_generales=datos_generales,
        datos_discapacitados=datos_discapacitados,
        datos_motos=datos_motos,
        datos_preferentes=datos_preferentes,
        datos_camiones=datos_camiones,
        horario_abierto=horario_abierto
    )

@dashboards_bp.route('/dashboard_discapacitado')
def dashboard_discapacitado():
    """Dashboard para clientes discapacitados"""
    if 'rol' not in session or session['rol'] != 'discapacitado':
        flash('Acceso denegado. Solo clientes discapacitados pueden acceder.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    # Obtener información del cliente
    id_cliente = session.get('id_cliente')
    nombre_cliente = session.get('nombre', 'Cliente Discapacitado')
    info_cliente = obtener_info_cliente(id_cliente)
    
    # Verificar si la información del cliente existe
    if not info_cliente:
        info_cliente = {
            'tipo_cliente': 'discapacitado',
            'placa': 'No registrada',
            'tipo_vehiculo': 'Auto'
        }
    else:
        info_cliente.setdefault('tipo_cliente', 'discapacitado')
        info_cliente.setdefault('placa', 'No registrada')
        info_cliente.setdefault('tipo_vehiculo', 'Auto')
    
    # Cargar lugares por zona
    lugares_por_zona = cargar_lugares_por_zona()
    
    # Si no hay lugares en la BD, crear datos de ejemplo
    if not lugares_por_zona:
        lugares_por_zona = {
            'General': [],
            'Discapacitados': [],
            'Motos': [],
            'Preferente': [],
            'Camiones Carga': []
        }
        
        # Crear 70 lugares GENERALES
        for i in range(1, 71):
            estado = 'libre' if i % 7 != 0 else 'ocupado'
            lugares_por_zona['General'].append({
                'numero': f'{i}',
                'estado': estado,
                'tipo': 'general',
                'zona': 'General',
                'tarifa': 25.00,
                'reservado_para': ''
            })
        
        # Crear 10 lugares DISCAPACITADOS
        for i in range(1, 11):
            estado = 'libre' if i % 3 != 0 else 'ocupado'
            lugares_por_zona['Discapacitados'].append({
                'numero': f'{i+100}',
                'estado': estado,
                'tipo': 'discapacitado',
                'zona': 'Discapacitados',
                'tarifa': 0.00,
                'reservado_para': ''
            })
        
        # Crear 12 lugares MOTOS
        for i in range(1, 13):
            estado = 'libre' if i % 4 != 0 else 'ocupado'
            lugares_por_zona['Motos'].append({
                'numero': f'{i+200}',
                'estado': estado,
                'tipo': 'motos',
                'zona': 'Motos',
                'tarifa': 15.00,
                'reservado_para': ''
            })
        
        # Crear 20 lugares PREFERENTES
        for i in range(1, 21):
            estado = 'libre' if i % 5 != 0 else 'ocupado'
            lugares_por_zona['Preferente'].append({
                'numero': f'{i+300}',
                'estado': estado,
                'tipo': 'preferente',
                'zona': 'Preferente',
                'tarifa': 10.00,
                'reservado_para': 'Reservado para proveedores/empleados'
            })
        
        # Crear 5 lugares CAMIONES
        for i in range(1, 6):
            estado = 'libre' if i != 2 else 'ocupado'
            lugares_por_zona['Camiones Carga'].append({
                'numero': f'{i+400}',
                'estado': estado,
                'tipo': 'camion_carga',
                'zona': 'Camiones Carga',
                'tarifa': 0.00,
                'reservado_para': 'Reservado para camiones de carga'
            })
    
    # Preparar datos para cada zona
    datos_generales = []
    datos_discapacitados = []
    datos_motos = []
    datos_preferentes = []
    datos_camiones = []
    
    # Verificar si el cliente tiene reserva activa
    reserva_activa = obtener_reserva_activa_cliente(id_cliente)
    lugar_reservado = reserva_activa['numero_lugar'] if reserva_activa else None
    
    # Función para formatear lugar
    def formatear_lugar(lugar_dict, es_mi_reserva=False):
        return {
            'numero': lugar_dict['numero'],
            'estado': lugar_dict['estado'],
            'tipo': lugar_dict['tipo'],
            'zona': lugar_dict['zona'],
            'tarifa': lugar_dict['tarifa'],
            'es_mi_reserva': es_mi_reserva,
            'tiempo_restante': 15 if es_mi_reserva else 0
        }
    
    # Procesar lugares discapacitados (prioridad)
    if 'Discapacitados' in lugares_por_zona:
        for lugar in lugares_por_zona['Discapacitados']:
            es_mi_reserva = (lugar['numero'] == lugar_reservado)
            datos_discapacitados.append(formatear_lugar(lugar, es_mi_reserva))
    
    # Procesar lugares generales (también disponibles)
    if 'General' in lugares_por_zona:
        for lugar in lugares_por_zona['General']:
            es_mi_reserva = (lugar['numero'] == lugar_reservado)
            datos_generales.append(formatear_lugar(lugar, es_mi_reserva))
    
    # Procesar otras zonas (solo para mostrar)
    if 'Motos' in lugares_por_zona:
        for lugar in lugares_por_zona['Motos']:
            datos_motos.append(formatear_lugar(lugar))
    
    if 'Preferente' in lugares_por_zona:
        for lugar in lugares_por_zona['Preferente']:
            datos_preferentes.append(formatear_lugar(lugar))
    
    if 'Camiones Carga' in lugares_por_zona:
        for lugar in lugares_por_zona['Camiones Carga']:
            datos_camiones.append(formatear_lugar(lugar))
    
    # Verificar horario
    horario_abierto = verificar_horario_apertura()
    
    return render_template(
        'dashboard_discapacitado.html',
        nombre=nombre_cliente,
        cliente_info=info_cliente,
        datos_generales=datos_generales,
        datos_discapacitados=datos_discapacitados,
        datos_motos=datos_motos,
        datos_preferentes=datos_preferentes,
        datos_camiones=datos_camiones,
        horario_abierto=horario_abierto
    )

@dashboards_bp.route('/dashboard_invitado')
def dashboard_invitado():
    """Dashboard para invitados temporales"""
    if 'rol' not in session or session['rol'] != 'invitado':
        flash('Acceso denegado. Solo invitados pueden acceder.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    # Obtener información del invitado
    nombre_invitado = session.get('nombre', 'Invitado')
    correo_invitado = session.get('correo', 'No especificado')
    
    # Cargar lugares por zona
    lugares_por_zona = cargar_lugares_por_zona()
    
    # Si no hay lugares en la BD, crear datos de ejemplo
    if not lugares_por_zona:
        lugares_por_zona = {
            'General': [],
            'Discapacitados': [],
            'Motos': [],
            'Preferente': [],
            'Camiones Carga': []
        }
        
        # Crear 70 lugares GENERALES
        for i in range(1, 71):
            estado = 'libre' if i % 7 != 0 else 'ocupado'
            lugares_por_zona['General'].append({
                'numero': f'{i}',
                'estado': estado,
                'tipo': 'general',
                'zona': 'General',
                'tarifa': 25.00,
                'reservado_para': ''
            })
        
        # Crear 10 lugares DISCAPACITADOS
        for i in range(1, 11):
            estado = 'libre' if i % 3 != 0 else 'ocupado'
            lugares_por_zona['Discapacitados'].append({
                'numero': f'{i+100}',
                'estado': estado,
                'tipo': 'discapacitado',
                'zona': 'Discapacitados',
                'tarifa': 0.00,
                'reservado_para': ''
            })
        
        # Crear 12 lugares MOTOS
        for i in range(1, 13):
            estado = 'libre' if i % 4 != 0 else 'ocupado'
            lugares_por_zona['Motos'].append({
                'numero': f'{i+200}',
                'estado': estado,
                'tipo': 'motos',
                'zona': 'Motos',
                'tarifa': 15.00,
                'reservado_para': ''
            })
        
        # Crear 20 lugares PREFERENTES
        for i in range(1, 21):
            estado = 'libre' if i % 5 != 0 else 'ocupado'
            lugares_por_zona['Preferente'].append({
                'numero': f'{i+300}',
                'estado': estado,
                'tipo': 'preferente',
                'zona': 'Preferente',
                'tarifa': 10.00,
                'reservado_para': 'Reservado para proveedores/empleados'
            })
        
        # Crear 5 lugares CAMIONES
        for i in range(1, 6):
            estado = 'libre' if i != 2 else 'ocupado'
            lugares_por_zona['Camiones Carga'].append({
                'numero': f'{i+400}',
                'estado': estado,
                'tipo': 'camion_carga',
                'zona': 'Camiones Carga',
                'tarifa': 0.00,
                'reservado_para': 'Reservado para camiones de carga'
            })
    
    # Preparar datos para cada zona
    datos_generales = []
    datos_discapacitados = []
    datos_motos = []
    datos_preferentes = []
    datos_camiones = []
    
    # Función para formatear lugar
    def formatear_lugar(lugar_dict):
        return {
            'numero': lugar_dict['numero'],
            'estado': lugar_dict['estado'],
            'tipo': lugar_dict['tipo'],
            'zona': lugar_dict['zona'],
            'tarifa': lugar_dict['tarifa'],
            'es_mi_reserva': False,  # Invitados no pueden tener reservas
            'tiempo_restante': 0
        }
    
    # Procesar todas las zonas (invitados pueden ver todas pero solo reservar en general)
    if 'General' in lugares_por_zona:
        for lugar in lugares_por_zona['General']:
            datos_generales.append(formatear_lugar(lugar))
    
    if 'Discapacitados' in lugares_por_zona:
        for lugar in lugares_por_zona['Discapacitados']:
            datos_discapacitados.append(formatear_lugar(lugar))
    
    if 'Motos' in lugares_por_zona:
        for lugar in lugares_por_zona['Motos']:
            datos_motos.append(formatear_lugar(lugar))
    
    if 'Preferente' in lugares_por_zona:
        for lugar in lugares_por_zona['Preferente']:
            datos_preferentes.append(formatear_lugar(lugar))
    
    if 'Camiones Carga' in lugares_por_zona:
        for lugar in lugares_por_zona['Camiones Carga']:
            datos_camiones.append(formatear_lugar(lugar))
    
    # Verificar horario
    horario_abierto = verificar_horario_apertura()
    
    return render_template(
        'dashboard_invitado.html',
        nombre=nombre_invitado,
        correo=correo_invitado,
        datos_generales=datos_generales,
        datos_discapacitados=datos_discapacitados,
        datos_motos=datos_motos,
        datos_preferentes=datos_preferentes,
        datos_camiones=datos_camiones,
        horario_abierto=horario_abierto
    )

@dashboards_bp.route('/dashboard_motos')
def dashboard_motos():
    """Dashboard para motos"""
    if 'rol' not in session or session['rol'] != 'motos':
        flash('Acceso denegado. Solo motos pueden acceder.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    # Obtener información del cliente
    id_cliente = session.get('id_cliente')
    nombre_cliente = session.get('nombre', 'Cliente Moto')
    info_cliente = obtener_info_cliente(id_cliente)
    
    # Verificar si la información del cliente existe
    if not info_cliente:
        info_cliente = {
            'tipo_cliente': 'motos',
            'placa': 'No registrada',
            'tipo_vehiculo': 'Moto'
        }
    else:
        info_cliente.setdefault('tipo_cliente', 'motos')
        info_cliente.setdefault('placa', 'No registrada')
        info_cliente.setdefault('tipo_vehiculo', 'Moto')
    
    # Cargar lugares por zona
    lugares_por_zona = cargar_lugares_por_zona()
    
    # Si no hay lugares en la BD, crear datos de ejemplo
    if not lugares_por_zona:
        lugares_por_zona = {
            'General': [],
            'Discapacitados': [],
            'Motos': [],
            'Preferente': [],
            'Camiones Carga': []
        }
        
        # Crear 70 lugares GENERALES
        for i in range(1, 71):
            estado = 'libre' if i % 7 != 0 else 'ocupado'
            lugares_por_zona['General'].append({
                'numero': f'{i}',
                'estado': estado,
                'tipo': 'general',
                'zona': 'General',
                'tarifa': 25.00,
                'reservado_para': ''
            })
        
        # Crear 10 lugares DISCAPACITADOS
        for i in range(1, 11):
            estado = 'libre' if i % 3 != 0 else 'ocupado'
            lugares_por_zona['Discapacitados'].append({
                'numero': f'{i+100}',
                'estado': estado,
                'tipo': 'discapacitado',
                'zona': 'Discapacitados',
                'tarifa': 0.00,
                'reservado_para': ''
            })
        
        # Crear 12 lugares MOTOS
        for i in range(1, 13):
            estado = 'libre' if i % 4 != 0 else 'ocupado'
            lugares_por_zona['Motos'].append({
                'numero': f'{i+200}',
                'estado': estado,
                'tipo': 'motos',
                'zona': 'Motos',
                'tarifa': 15.00,
                'reservado_para': ''
            })
        
        # Crear 20 lugares PREFERENTES
        for i in range(1, 21):
            estado = 'libre' if i % 5 != 0 else 'ocupado'
            lugares_por_zona['Preferente'].append({
                'numero': f'{i+300}',
                'estado': estado,
                'tipo': 'preferente',
                'zona': 'Preferente',
                'tarifa': 10.00,
                'reservado_para': 'Reservado para proveedores/empleados'
            })
        
        # Crear 5 lugares CAMIONES
        for i in range(1, 6):
            estado = 'libre' if i != 2 else 'ocupado'
            lugares_por_zona['Camiones Carga'].append({
                'numero': f'{i+400}',
                'estado': estado,
                'tipo': 'camion_carga',
                'zona': 'Camiones Carga',
                'tarifa': 0.00,
                'reservado_para': 'Reservado para camiones de carga'
            })
    
    # Preparar datos para cada zona
    datos_generales = []
    datos_discapacitados = []
    datos_motos = []
    datos_preferentes = []
    datos_camiones = []
    
    # Verificar si el cliente tiene reserva activa
    reserva_activa = obtener_reserva_activa_cliente(id_cliente)
    lugar_reservado = reserva_activa['numero_lugar'] if reserva_activa else None
    
    # Función para formatear lugar
    def formatear_lugar(lugar_dict, es_mi_reserva=False):
        return {
            'numero': lugar_dict['numero'],
            'estado': lugar_dict['estado'],
            'tipo': lugar_dict['tipo'],
            'zona': lugar_dict['zona'],
            'tarifa': lugar_dict['tarifa'],
            'es_mi_reserva': es_mi_reserva,
            'tiempo_restante': 15 if es_mi_reserva else 0
        }
    
    # Procesar lugares motos (prioridad)
    if 'Motos' in lugares_por_zona:
        for lugar in lugares_por_zona['Motos']:
            es_mi_reserva = (lugar['numero'] == lugar_reservado)
            datos_motos.append(formatear_lugar(lugar, es_mi_reserva))
    
    # Procesar lugares generales (también disponibles)
    if 'General' in lugares_por_zona:
        for lugar in lugares_por_zona['General']:
            es_mi_reserva = (lugar['numero'] == lugar_reservado)
            datos_generales.append(formatear_lugar(lugar, es_mi_reserva))
    
    # Procesar otras zonas (solo para mostrar)
    if 'Discapacitados' in lugares_por_zona:
        for lugar in lugares_por_zona['Discapacitados']:
            datos_discapacitados.append(formatear_lugar(lugar))
    
    if 'Preferente' in lugares_por_zona:
        for lugar in lugares_por_zona['Preferente']:
            datos_preferentes.append(formatear_lugar(lugar))
    
    if 'Camiones Carga' in lugares_por_zona:
        for lugar in lugares_por_zona['Camiones Carga']:
            datos_camiones.append(formatear_lugar(lugar))
    
    # Verificar horario
    horario_abierto = verificar_horario_apertura()
    
    return render_template(
        'dashboard_motos.html',
        nombre=nombre_cliente,
        cliente_info=info_cliente,
        datos_generales=datos_generales,
        datos_discapacitados=datos_discapacitados,
        datos_motos=datos_motos,
        datos_preferentes=datos_preferentes,
        datos_camiones=datos_camiones,
        horario_abierto=horario_abierto
    )

@dashboards_bp.route('/dashboard_camiones')
def dashboard_camiones():
    """Dashboard para camiones de carga"""
    if 'rol' not in session or session['rol'] != 'camiones':
        flash('Acceso denegado. Solo camiones pueden acceder.', 'danger')
        return redirect(url_for('auth.inicio'))
    
    # Obtener información del conductor
    nombre_conductor = session.get('nombre', 'Conductor')
    empresa = session.get('empresa', 'No especificada')
    
    # Crear info_cliente para el template
    info_conductor = {
        'tipo_cliente': 'camiones',
        'placa': session.get('placa', 'No registrada'),
        'tipo_vehiculo': 'Camión',
        'empresa': empresa
    }
    
    # Cargar lugares por zona
    lugares_por_zona = cargar_lugares_por_zona()
    
    # Si no hay lugares en la BD, crear datos de ejemplo
    if not lugares_por_zona:
        lugares_por_zona = {
            'General': [],
            'Discapacitados': [],
            'Motos': [],
            'Preferente': [],
            'Camiones Carga': []
        }
        
        # Crear 70 lugares GENERALES
        for i in range(1, 71):
            estado = 'libre' if i % 7 != 0 else 'ocupado'
            lugares_por_zona['General'].append({
                'numero': f'{i}',
                'estado': estado,
                'tipo': 'general',
                'zona': 'General',
                'tarifa': 25.00,
                'reservado_para': ''
            })
        
        # Crear 10 lugares DISCAPACITADOS
        for i in range(1, 11):
            estado = 'libre' if i % 3 != 0 else 'ocupado'
            lugares_por_zona['Discapacitados'].append({
                'numero': f'{i+100}',
                'estado': estado,
                'tipo': 'discapacitado',
                'zona': 'Discapacitados',
                'tarifa': 0.00,
                'reservado_para': ''
            })
        
        # Crear 12 lugares MOTOS
        for i in range(1, 13):
            estado = 'libre' if i % 4 != 0 else 'ocupado'
            lugares_por_zona['Motos'].append({
                'numero': f'{i+200}',
                'estado': estado,
                'tipo': 'motos',
                'zona': 'Motos',
                'tarifa': 15.00,
                'reservado_para': ''
            })
        
        # Crear 20 lugares PREFERENTES
        for i in range(1, 21):
            estado = 'libre' if i % 5 != 0 else 'ocupado'
            lugares_por_zona['Preferente'].append({
                'numero': f'{i+300}',
                'estado': estado,
                'tipo': 'preferente',
                'zona': 'Preferente',
                'tarifa': 10.00,
                'reservado_para': 'Reservado para proveedores/empleados'
            })
        
        # Crear 5 lugares CAMIONES
        for i in range(1, 6):
            estado = 'libre' if i != 2 else 'ocupado'
            lugares_por_zona['Camiones Carga'].append({
                'numero': f'{i+400}',
                'estado': estado,
                'tipo': 'camion_carga',
                'zona': 'Camiones Carga',
                'tarifa': 0.00,
                'reservado_para': 'Reservado para camiones de carga'
            })
    
    # Preparar datos para cada zona
    datos_generales = []
    datos_discapacitados = []
    datos_motos = []
    datos_preferentes = []
    datos_camiones = []
    
    # Función para formatear lugar
    def formatear_lugar(lugar_dict):
        return {
            'numero': lugar_dict['numero'],
            'estado': lugar_dict['estado'],
            'tipo': lugar_dict['tipo'],
            'zona': lugar_dict['zona'],
            'tarifa': lugar_dict['tarifa'],
            'es_mi_reserva': False,
            'tiempo_restante': 0
        }
    
    # Procesar todas las zonas
    if 'General' in lugares_por_zona:
        for lugar in lugares_por_zona['General']:
            datos_generales.append(formatear_lugar(lugar))
    
    if 'Discapacitados' in lugares_por_zona:
        for lugar in lugares_por_zona['Discapacitados']:
            datos_discapacitados.append(formatear_lugar(lugar))
    
    if 'Motos' in lugares_por_zona:
        for lugar in lugares_por_zona['Motos']:
            datos_motos.append(formatear_lugar(lugar))
    
    if 'Preferente' in lugares_por_zona:
        for lugar in lugares_por_zona['Preferente']:
            datos_preferentes.append(formatear_lugar(lugar))
    
    if 'Camiones Carga' in lugares_por_zona:
        for lugar in lugares_por_zona['Camiones Carga']:
            datos_camiones.append(formatear_lugar(lugar))
    
    # Verificar horario
    horario_abierto = verificar_horario_apertura()
    
    return render_template(
        'dashboard_camiones.html',
        nombre=nombre_conductor,
        empresa=empresa,
        cliente_info=info_conductor,
        datos_generales=datos_generales,
        datos_discapacitados=datos_discapacitados,
        datos_motos=datos_motos,
        datos_preferentes=datos_preferentes,
        datos_camiones=datos_camiones,
        horario_abierto=horario_abierto
    )

@dashboards_bp.route('/actualizar_estado_lugar/<numero_lugar>/<estado>')
def actualizar_estado_lugar(numero_lugar, estado):
    """Endpoint para actualizar el estado de un lugar (solo administradores)"""
    if 'rol' not in session or session['rol'] != 'administrador':
        return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
    
    if estado not in ['libre', 'ocupado', 'reservado']:
        return jsonify({'success': False, 'error': 'Estado inválido'}), 400
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'error': 'Error de conexión'}), 500
    
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            UPDATE lugares_estacionamiento 
            SET estado = :estado
            WHERE numero_lugar = :numero_lugar
        """, {'estado': estado.upper(), 'numero_lugar': numero_lugar})
        
        conexion.commit()
        
        return jsonify({'success': True, 'message': f'Estado actualizado a {estado}'})
        
    except Exception as e:
        print(f"Error actualizando estado: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        cursor.close()
        conexion.close()

@dashboards_bp.route('/obtener_info_lugar/<numero_lugar>')
def obtener_info_lugar(numero_lugar):
    """Obtener información detallada de un lugar específico"""
    if 'rol' not in session:
        return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'error': 'Error de conexión'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Obtener información del lugar
        cursor.execute("""
            SELECT 
                numero_lugar,
                estado,
                tipo_lugar,
                zona,
                tarifa_hora,
                reservado_para
            FROM lugares_estacionamiento 
            WHERE numero_lugar = :numero_lugar
        """, {'numero_lugar': numero_lugar})
        
        lugar = cursor.fetchone()
        
        if not lugar:
            return jsonify({'success': False, 'error': 'Lugar no encontrado'}), 404
        
        # Si hay un registro activo en este lugar, obtener información
        cursor.execute("""
            SELECT 
                r.placa_vehiculo,
                r.tipo_vehiculo,
                c.nombre,
                c.correo_electronico,
                TO_CHAR(r.hora_entrada, 'DD/MM/YYYY HH24:MI'),
                r.observaciones
            FROM registros_estacionamiento r
            LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
            WHERE r.estado = 'activo' 
            AND r.id_lugar = (SELECT id_lugar FROM lugares_estacionamiento WHERE numero_lugar = :numero_lugar)
        """, {'numero_lugar': numero_lugar})
        
        registro = cursor.fetchone()
        
        info_lugar = {
            'numero': lugar[0],
            'estado': lugar[1].lower() if lugar[1] else 'libre',
            'tipo': lugar[2],
            'zona': lugar[3],
            'tarifa': float(lugar[4]) if lugar[4] else 0.0,
            'reservado_para': lugar[5] or '',
            'ocupado_por': None
        }
        
        if registro:
            info_lugar['ocupado_por'] = {
                'placa': registro[0],
                'tipo_vehiculo': registro[1],
                'nombre': registro[2] or 'Invitado',
                'correo': registro[3] or 'No especificado',
                'hora_entrada': registro[4],
                'observaciones': registro[5] or ''
            }
        
        return jsonify({'success': True, 'lugar': info_lugar})
        
    except Exception as e:
        print(f"Error obteniendo información: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        cursor.close()
        conexion.close()

@dashboards_bp.route('/obtener_estadisticas_tiempo_real')
def obtener_estadisticas_tiempo_real():
    """Obtener estadísticas en tiempo real para actualización automática"""
    if 'rol' not in session:
        return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'error': 'Error de conexión'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Obtener conteo de lugares
        cursor.execute("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN estado = 'libre' THEN 1 ELSE 0 END) as libres,
                SUM(CASE WHEN estado = 'ocupado' THEN 1 ELSE 0 END) as ocupados,
                SUM(CASE WHEN estado = 'reservado' THEN 1 ELSE 0 END) as reservados
            FROM lugares_estacionamiento
        """)
        
        lugares_data = cursor.fetchone()
        
        # Obtener ingresos de hoy
        cursor.execute("""
            SELECT COALESCE(SUM(monto_total), 0)
            FROM pagos
            WHERE TRUNC(fecha_pago) = TRUNC(SYSDATE)
        """)
        
        ingresos_hoy = float(cursor.fetchone()[0] or 0)
        
        # Obtener vehículos activos
        cursor.execute("""
            SELECT COUNT(*)
            FROM registros_estacionamiento
            WHERE estado = 'activo'
        """)
        
        vehiculos_activos = cursor.fetchone()[0] or 0
        
        estadisticas = {
            'total_lugares': lugares_data[0] if lugares_data else 0,
            'libres': lugares_data[1] if lugares_data else 0,
            'ocupados': lugares_data[2] if lugares_data else 0,
            'reservados': lugares_data[3] if lugares_data else 0,
            'ingresos_hoy': ingresos_hoy,
            'vehiculos_activos': vehiculos_activos,
            'timestamp': datetime.now().strftime('%H:%M:%S')
        }
        
        return jsonify({'success': True, 'estadisticas': estadisticas})
        
    except Exception as e:
        print(f"Error obteniendo estadísticas: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        cursor.close()
        conexion.close()
# Modulos/dashboards.py
from flask import Blueprint, render_template, session, redirect, url_for, flash, jsonify, request, current_app
from database.conexion import obtener_conexion
from utils.helpers import obtener_estadisticas_rapidas, obtener_info_cliente, verificar_horario_apertura
import oracledb
from datetime import datetime

dashboards_bp = Blueprint('dashboards', __name__)


def _generate_sample_lugares():
    """Genera datos de ejemplo cuando la BD está vacía (reutilizable)."""
    lugares_por_zona = {
        'General': [],
        'Discapacitados': [],
        'Motos': [],
        'Preferente': [],
        'Camiones Carga': []
    }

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

    return lugares_por_zona


def cargar_lugares_por_zona():
    """Carga lugares desde la BD y los agrupa por zona. Devuelve {} si no hay conexion o BD vacía."""
    conexion = obtener_conexion()
    if not conexion:
        return {}

    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute("""
            SELECT numero_lugar, estado, tipo_lugar, zona, tarifa_hora, reservado_para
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
        rows = cursor.fetchall()
        if not rows:
            return {}

        lugares_por_zona = {}
        for row in rows:
            numero, estado, tipo_lugar, zona, tarifa_hora, reservado_para = row
            lugar = {
                'numero': str(numero),
                'estado': (estado or 'libre').lower(),
                'tipo': tipo_lugar,
                'zona': zona,
                'tarifa': float(tarifa_hora) if tarifa_hora is not None else 0.0,
                'reservado_para': reservado_para or ''
            }
            lugares_por_zona.setdefault(zona, []).append(lugar)

        return lugares_por_zona

    except oracledb.Error as e:
        try:
            current_app.logger.error(f"[DASHBOARDS] Error cargando estacionamiento desde BD: {e}")
        except Exception:
            print(f"[DASHBOARDS] Error cargando estacionamiento desde BD: {e}")
        return {}
    finally:
        try:
            if cursor:
                cursor.close()
            conexion.close()
        except Exception:
            pass


def organizar_en_filas(lugares, lugares_por_fila=10):
    """Organiza una lista de lugares en filas (listas de listas)."""
    if not lugares:
        return []
    resultado = []
    fila_actual = []
    for i, lugar in enumerate(lugares):
        fila_actual.append(lugar)
        if len(fila_actual) == lugares_por_fila or i == len(lugares) - 1:
            resultado.append(fila_actual.copy())
            fila_actual = []
    return resultado


def calcular_estadisticas_zonas(zonas_organizadas):
    """Calcula totales/libres/ocupados/reservados por zona a partir de las filas."""
    estadisticas_zonas = {}
    for zona, filas in zonas_organizadas.items():
        total = libres = ocupados = reservados = 0
        for fila in filas:
            total += len(fila)
            for lugar in fila:
                estado = (lugar.get('estado') or '').lower()
                if estado == 'libre':
                    libres += 1
                elif estado == 'ocupado':
                    ocupados += 1
                elif estado == 'reservado':
                    reservados += 1
        estadisticas_zonas[zona] = {
            'total': total,
            'libres': libres,
            'ocupados': ocupados,
            'reservados': reservados
        }
    return estadisticas_zonas


def obtener_reserva_activa_cliente(id_cliente):
    """Obtener la reserva activa (si hay) de un cliente."""
    if not id_cliente:
        return None
    conexion = obtener_conexion()
    if not conexion:
        return None
    cursor = None
    try:
        cursor = conexion.cursor()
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
                'numero_lugar': str(row[2]),
                'zona': row[3],
                'tarifa': float(row[4]) if row[4] else 0.0,
                'fecha_reserva': row[5],
                'hora_expiracion': row[6],
                'estado': row[7]
            }
        return None
    except oracledb.Error as e:
        try:
            current_app.logger.error(f"[DASHBOARDS] Error obteniendo reserva activa: {e}")
        except Exception:
            print(f"Error obteniendo reserva activa: {e}")
        return None
    finally:
        try:
            if cursor:
                cursor.close()
            conexion.close()
        except Exception:
            pass


# ---------------- Routes ----------------

@dashboards_bp.route('/dashboard_admin')
def dashboard_admin():
    """Dashboard para administradores."""
    if 'rol' not in session or session['rol'] != 'administrador':
        flash('Acceso denegado. Solo administradores pueden acceder.', 'danger')
        return redirect(url_for('auth.inicio'))

    estadisticas = obtener_estadisticas_rapidas() or {}
    estadisticas.setdefault('ingresos_hoy', 0.0)

    lugares_por_zona = cargar_lugares_por_zona()
    if not lugares_por_zona:
        lugares_por_zona = _generate_sample_lugares()

    zonas_organizadas = {}
    for zona, lugares in lugares_por_zona.items():
        filas_por = 10
        if zona in ('Discapacitados', 'Camiones Carga'):
            filas_por = 5
        elif zona == 'Motos':
            filas_por = 6
        zonas_organizadas[zona] = organizar_en_filas(lugares, filas_por)

    estadisticas_zonas = calcular_estadisticas_zonas(zonas_organizadas)

    conexion = obtener_conexion()
    if not conexion:
        flash('Error de conexión a la base de datos', 'danger')
        return render_template('administrador/dashboard_admin.html',
                               estadisticas=estadisticas,
                               registros_activos=[],
                               lugares_totales=0,
                               lugares_disponibles=0,
                               horario_abierto=False,
                               nombre_admin=session.get('nombre', 'Administrador'),
                               zonas_organizadas=zonas_organizadas,
                               estadisticas_zonas=estadisticas_zonas)

    cursor = None
    try:
        cursor = conexion.cursor()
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
                'numero_lugar': str(row[5]),
                'zona': row[6],
                'tipo_lugar': row[7],
                'tarifa_hora': float(row[8]) if row[8] else 0.0,
                'hora_entrada': row[9],
                'estado': row[10],
                'observaciones': row[11] or ''
            })

        cursor.execute("""
            SELECT COUNT(*),
                   SUM(CASE WHEN estado = 'libre' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN estado = 'ocupado' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN estado = 'reservado' THEN 1 ELSE 0 END)
            FROM lugares_estacionamiento
        """)
        lugares_data = cursor.fetchone() or (0, 0, 0, 0)
        lugares_totales = int(lugares_data[0])
        lugares_disponibles = int(lugares_data[1])

        horario_abierto = verificar_horario_apertura()

        estadisticas.update({
            'libres': lugares_disponibles,
            'ocupados': int(lugares_data[2]),
            'reservados': int(lugares_data[3]),
            'total_lugares': lugares_totales
        })

        return render_template('administrador/dashboard_admin.html',
                               estadisticas=estadisticas,
                               registros_activos=registros_activos,
                               lugares_totales=lugares_totales,
                               lugares_disponibles=lugares_disponibles,
                               horario_abierto=horario_abierto,
                               nombre_admin=session.get('nombre', 'Administrador'),
                               zonas_organizadas=zonas_organizadas,
                               estadisticas_zonas=estadisticas_zonas)

    except Exception as e:
        current_app.logger.error(f"Error en dashboard_admin: {e}")
        flash(f'Error al cargar datos: {e}', 'danger')
        return render_template('administrador/dashboard_admin.html',
                               estadisticas=estadisticas,
                               registros_activos=[],
                               lugares_totales=0,
                               lugares_disponibles=0,
                               horario_abierto=False,
                               nombre_admin=session.get('nombre', 'Administrador'),
                               zonas_organizadas=zonas_organizadas,
                               estadisticas_zonas=estadisticas_zonas)
    finally:
        try:
            if cursor:
                cursor.close()
            conexion.close()
        except Exception:
            pass


@dashboards_bp.route('/dashboard_cliente')
def dashboard_cliente():
    """Dashboard para clientes regulares (incluye Zona Motos)."""
    if 'rol' not in session or session['rol'] != 'regular':
        flash('Acceso denegado. Solo clientes regulares pueden acceder.', 'danger')
        return redirect(url_for('auth.inicio'))

    id_cliente = session.get('id_cliente')
    nombre_cliente = session.get('nombre', 'Cliente')
    info_cliente = obtener_info_cliente(id_cliente) or {'tipo_cliente': 'regular', 'placa': 'No registrada', 'tipo_vehiculo': 'Auto'}

    # Construimos un objeto cliente que las plantillas esperan
    cliente = {
        'id_cliente': id_cliente,
        'nombre': nombre_cliente,
        'correo_electronico': info_cliente.get('correo') or info_cliente.get('correo_electronico', ''),
        'telefono': info_cliente.get('telefono', ''),
        'placa_vehiculo': info_cliente.get('placa') or info_cliente.get('placa_vehiculo', ''),
        'tipo_vehiculo': info_cliente.get('tipo_vehiculo', 'auto'),
        'tipo_cliente': info_cliente.get('tipo_cliente', 'regular'),
        'fecha_registro': info_cliente.get('fecha_registro', '')
    }

    lugares_por_zona = cargar_lugares_por_zona()
    if not lugares_por_zona:
        lugares_por_zona = _generate_sample_lugares()

    datos_generales = []
    datos_discapacitados = []
    datos_motos = []
    datos_preferentes = []
    datos_camiones = []

    reserva_activa = obtener_reserva_activa_cliente(id_cliente)
    lugar_reservado = reserva_activa['numero_lugar'] if reserva_activa else None

    def formatear_lugar(lugar_dict, es_mi_reserva=False, allow_reserve=True):
        return {
            'numero': lugar_dict['numero'],
            'estado': lugar_dict['estado'],
            'tipo': lugar_dict['tipo'],
            'zona': lugar_dict['zona'],
            'tarifa': lugar_dict['tarifa'],
            'es_mi_reserva': es_mi_reserva if allow_reserve else False,
            'tiempo_restante': 15 if (es_mi_reserva and allow_reserve) else 0
        }

    if 'General' in lugares_por_zona:
        for lugar in lugares_por_zona['General']:
            es_mi_reserva = (str(lugar['numero']) == str(lugar_reservado))
            datos_generales.append(formatear_lugar(lugar, es_mi_reserva, allow_reserve=True))

    if 'Discapacitados' in lugares_por_zona:
        for lugar in lugares_por_zona['Discapacitados']:
            datos_discapacitados.append(formatear_lugar(lugar, False, allow_reserve=False))

    if 'Motos' in lugares_por_zona:
        for lugar in lugares_por_zona['Motos']:
            es_mi_reserva = (str(lugar['numero']) == str(lugar_reservado))
            datos_motos.append(formatear_lugar(lugar, es_mi_reserva, allow_reserve=True))

    if 'Preferente' in lugares_por_zona:
        for lugar in lugares_por_zona['Preferente']:
            datos_preferentes.append(formatear_lugar(lugar, False, allow_reserve=False))

    if 'Camiones Carga' in lugares_por_zona:
        for lugar in lugares_por_zona['Camiones Carga']:
            datos_camiones.append(formatear_lugar(lugar, False, allow_reserve=False))

    horario_abierto = verificar_horario_apertura()

    return render_template(
        'usuarios/dashboard_cliente.html',
        nombre=nombre_cliente,
        cliente=cliente,
        cliente_info=info_cliente,
        datos_generales=datos_generales,
        datos_discapacitados=datos_discapacitados,
        datos_motos=datos_motos,
        datos_preferentes=datos_preferentes,
        datos_camiones=datos_camiones,
        horario_abierto=horario_abierto
    )


@dashboards_bp.route('/dashboard_preferente')
def dashboard_preferente():
    """Dashboard para clientes preferentes (solo Preferente y Camiones si están autorizados)."""
    if 'rol' not in session or session['rol'] != 'preferente':
        flash('Acceso denegado. Solo clientes preferentes pueden acceder.', 'danger')
        return redirect(url_for('auth.inicio'))

    id_cliente = session.get('id_cliente')
    nombre_cliente = session.get('nombre', 'Cliente Preferente')

    info_cliente = obtener_info_cliente(id_cliente) or {'tipo_cliente': 'preferente', 'placa': 'No registrada', 'tipo_vehiculo': 'Auto'}
    autoriza_camiones = bool(info_cliente.get('autoriza_camiones', False))

    # Construir objeto cliente completo para la plantilla
    cliente = {
        'id_cliente': id_cliente,
        'nombre': nombre_cliente,
        'correo_electronico': info_cliente.get('correo') or info_cliente.get('correo_electronico', ''),
        'telefono': info_cliente.get('telefono', ''),
        'placa_vehiculo': info_cliente.get('placa') or info_cliente.get('placa_vehiculo', ''),
        'tipo_vehiculo': info_cliente.get('tipo_vehiculo', 'auto'),
        'tipo_cliente': info_cliente.get('tipo_cliente', 'preferente'),
        'fecha_registro': info_cliente.get('fecha_registro', ''),
        'autoriza_camiones': autoriza_camiones
    }

    lugares_por_zona = cargar_lugares_por_zona()
    if not lugares_por_zona:
        lugares_por_zona = _generate_sample_lugares()

    datos_preferentes = []
    datos_camiones = []

    reserva_activa = obtener_reserva_activa_cliente(id_cliente)
    lugar_reservado = reserva_activa['numero_lugar'] if reserva_activa else None

    def formatear_lugar(lugar_dict, es_mi_reserva=False, allow_reserve=True):
        return {
            'numero': lugar_dict['numero'],
            'estado': lugar_dict['estado'],
            'tipo': lugar_dict['tipo'],
            'zona': lugar_dict['zona'],
            'tarifa': lugar_dict['tarifa'],
            'es_mi_reserva': es_mi_reserva if allow_reserve else False,
            'tiempo_restante': 15 if (es_mi_reserva and allow_reserve) else 0
        }

    if 'Preferente' in lugares_por_zona:
        for lugar in lugares_por_zona['Preferente']:
            es_mi_reserva = (str(lugar['numero']) == str(lugar_reservado))
            datos_preferentes.append(formatear_lugar(lugar, es_mi_reserva, allow_reserve=True))

    if 'Camiones Carga' in lugares_por_zona:
        for lugar in lugares_por_zona['Camiones Carga']:
            es_mi_reserva = (str(lugar['numero']) == str(lugar_reservado))
            datos_camiones.append(formatear_lugar(lugar, es_mi_reserva, allow_reserve=autoriza_camiones))

    horario_abierto = verificar_horario_apertura()

    return render_template(
        'usuarios/dashboard_preferente.html',
        nombre=nombre_cliente,
        cliente=cliente,
        cliente_info=info_cliente,
        datos_preferentes=datos_preferentes,
        datos_camiones=datos_camiones,
        autoriza_camiones=autoriza_camiones,
        horario_abierto=horario_abierto
    )


@dashboards_bp.route('/dashboard_discapacitado')
def dashboard_discapacitado():
    """Dashboard específico para clientes con discapacidad — sólo muestra los cajones Discapacitados."""
    if 'rol' not in session or session['rol'] != 'discapacitado':
        flash('Acceso denegado. Solo clientes con discapacidad pueden acceder.', 'danger')
        return redirect(url_for('auth.inicio'))

    id_cliente = session.get('id_cliente')
    nombre_cliente = session.get('nombre', 'Cliente Discapacitado')

    info_cliente = obtener_info_cliente(id_cliente) or {'tipo_cliente': 'discapacitado', 'placa': 'No registrada', 'tipo_vehiculo': 'Auto'}

    # Construir objeto cliente completo para la plantilla
    cliente = {
        'id_cliente': id_cliente,
        'nombre': nombre_cliente,
        'correo_electronico': info_cliente.get('correo') or info_cliente.get('correo_electronico', ''),
        'telefono': info_cliente.get('telefono', ''),
        'placa_vehiculo': info_cliente.get('placa') or info_cliente.get('placa_vehiculo', ''),
        'tipo_vehiculo': info_cliente.get('tipo_vehiculo', 'auto'),
        'tipo_cliente': info_cliente.get('tipo_cliente', 'discapacitado'),
        'fecha_registro': info_cliente.get('fecha_registro', '')
    }

    lugares_por_zona = cargar_lugares_por_zona()
    if not lugares_por_zona:
        lugares_por_zona = _generate_sample_lugares()

    datos_discapacitados = []

    reserva_activa = obtener_reserva_activa_cliente(id_cliente)
    lugar_reservado = reserva_activa['numero_lugar'] if reserva_activa else None

    def formatear_lugar(lugar_dict, es_mi_reserva=False, allow_reserve=True):
        return {
            'numero': lugar_dict['numero'],
            'estado': lugar_dict['estado'],
            'tipo': lugar_dict['tipo'],
            'zona': lugar_dict['zona'],
            'tarifa': lugar_dict['tarifa'],
            'es_mi_reserva': es_mi_reserva if allow_reserve else False,
            'tiempo_restante': 15 if (es_mi_reserva and allow_reserve) else 0
        }

    if 'Discapacitados' in lugares_por_zona:
        for lugar in lugares_por_zona['Discapacitados']:
            es_mi_reserva = (str(lugar['numero']) == str(lugar_reservado))
            # Para discapacitados permitimos reservar (allow_reserve=True)
            datos_discapacitados.append(formatear_lugar(lugar, es_mi_reserva, allow_reserve=True))

    horario_abierto = verificar_horario_apertura()

    return render_template(
        'usuarios/dashboard_discapacitado.html',
        nombre=nombre_cliente,
        cliente=cliente,
        cliente_info=info_cliente,
        datos_discapacitados=datos_discapacitados,
        horario_abierto=horario_abierto
    )


@dashboards_bp.route('/dashboard_invitado')
def dashboard_invitado():
    """Dashboard para invitados temporales."""
    if 'rol' not in session or session['rol'] != 'invitado':
        flash('Acceso denegado. Solo invitados pueden acceder.', 'danger')
        return redirect(url_for('auth.inicio'))

    nombre_invitado = session.get('nombre', 'Invitado')
    correo_invitado = session.get('correo', 'No especificado')

    lugares_por_zona = cargar_lugares_por_zona()
    if not lugares_por_zona:
        lugares_por_zona = _generate_sample_lugares()

    datos_generales = []
    datos_discapacitados = []
    datos_motos = []
    datos_preferentes = []
    datos_camiones = []

    def formatear_lugar_invitado(lugar_dict):
        return {
            'numero': lugar_dict['numero'],
            'estado': lugar_dict['estado'],
            'tipo': lugar_dict['tipo'],
            'zona': lugar_dict['zona'],
            'tarifa': lugar_dict['tarifa'],
            'es_mi_reserva': False,
            'tiempo_restante': 0
        }

    if 'General' in lugares_por_zona:
        for lugar in lugares_por_zona['General']:
            datos_generales.append(formatear_lugar_invitado(lugar))

    if 'Discapacitados' in lugares_por_zona:
        for lugar in lugares_por_zona['Discapacitados']:
            datos_discapacitados.append(formatear_lugar_invitado(lugar))

    if 'Motos' in lugares_por_zona:
        for lugar in lugares_por_zona['Motos']:
            datos_motos.append(formatear_lugar_invitado(lugar))

    if 'Preferente' in lugares_por_zona:
        for lugar in lugares_por_zona['Preferente']:
            datos_preferentes.append(formatear_lugar_invitado(lugar))

    if 'Camiones Carga' in lugares_por_zona:
        for lugar in lugares_por_zona['Camiones Carga']:
            datos_camiones.append(formatear_lugar_invitado(lugar))

    horario_abierto = verificar_horario_apertura()

    return render_template(
        'usuarios/dashboard_invitado.html',
        nombre=nombre_invitado,
        correo=correo_invitado,
        datos_generales=datos_generales,
        datos_discapacitados=datos_discapacitados,
        datos_motos=datos_motos,
        datos_preferentes=datos_preferentes,
        datos_camiones=datos_camiones,
        horario_abierto=horario_abierto
    )


# ---------------- API endpoints ----------------

@dashboards_bp.route('/actualizar_estado_lugar/<numero_lugar>/<estado>')
def actualizar_estado_lugar(numero_lugar, estado):
    """Endpoint para actualizar el estado de un lugar (solo administradores)."""
    if 'rol' not in session or session['rol'] != 'administrador':
        return jsonify({'success': False, 'error': 'Acceso denegado'}), 403

    if estado.lower() not in ['libre', 'ocupado', 'reservado']:
        return jsonify({'success': False, 'error': 'Estado inválido'}), 400

    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'error': 'Error de conexión'}), 500

    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute("""
            UPDATE lugares_estacionamiento
            SET estado = :estado
            WHERE numero_lugar = :numero_lugar
        """, {'estado': estado.upper(), 'numero_lugar': numero_lugar})
        conexion.commit()
        return jsonify({'success': True, 'message': f'Estado actualizado a {estado}'}), 200
    except Exception as e:
        try:
            conexion.rollback()
        except Exception:
            pass
        current_app.logger.error(f"Error actualizando estado: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        try:
            if cursor:
                cursor.close()
            conexion.close()
        except Exception:
            pass


@dashboards_bp.route('/obtener_info_lugar/<numero_lugar>')
def obtener_info_lugar(numero_lugar):
    """Obtener información detallada de un lugar específico."""
    if 'rol' not in session:
        return jsonify({'success': False, 'error': 'Acceso denegado'}), 403

    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'error': 'Error de conexión'}), 500

    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute("""
            SELECT numero_lugar, estado, tipo_lugar, zona, tarifa_hora, reservado_para
            FROM lugares_estacionamiento
            WHERE numero_lugar = :numero_lugar
        """, {'numero_lugar': numero_lugar})
        lugar = cursor.fetchone()
        if not lugar:
            return jsonify({'success': False, 'error': 'Lugar no encontrado'}), 404

        cursor.execute("""
            SELECT r.placa_vehiculo, r.tipo_vehiculo, c.nombre, c.correo_electronico,
                   TO_CHAR(r.hora_entrada, 'DD/MM/YYYY HH24:MI'), r.observaciones
            FROM registros_estacionamiento r
            LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
            WHERE r.estado = 'activo'
              AND r.id_lugar = (SELECT id_lugar FROM lugares_estacionamiento WHERE numero_lugar = :numero_lugar)
        """, {'numero_lugar': numero_lugar})
        registro = cursor.fetchone()

        info_lugar = {
            'numero': str(lugar[0]),
            'estado': (lugar[1] or 'libre').lower(),
            'tipo': lugar[2],
            'zona': lugar[3],
            'tarifa': float(lugar[4]) if lugar[4] is not None else 0.0,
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

        return jsonify({'success': True, 'lugar': info_lugar}), 200
    except Exception as e:
        current_app.logger.error(f"Error obteniendo información: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        try:
            if cursor:
                cursor.close()
            conexion.close()
        except Exception:
            pass


@dashboards_bp.route('/obtener_estadisticas_tiempo_real')
def obtener_estadisticas_tiempo_real():
    """Obtener estadísticas en tiempo real para la UI."""
    if 'rol' not in session:
        return jsonify({'success': False, 'error': 'Acceso denegado'}), 403

    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'error': 'Error de conexión'}), 500

    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute("""
            SELECT COUNT(*),
                   SUM(CASE WHEN estado = 'libre' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN estado = 'ocupado' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN estado = 'reservado' THEN 1 ELSE 0 END)
            FROM lugares_estacionamiento
        """)
        lugares_data = cursor.fetchone() or (0, 0, 0, 0)

        cursor.execute("""
            SELECT COALESCE(SUM(monto_total), 0)
            FROM pagos
            WHERE TRUNC(fecha_pago) = TRUNC(SYSDATE)
        """)
        ingresos_hoy = float(cursor.fetchone()[0] or 0)

        cursor.execute("SELECT COUNT(*) FROM registros_estacionamiento WHERE estado = 'activo'")
        vehiculos_activos = int(cursor.fetchone()[0] or 0)

        estadisticas = {
            'total_lugares': int(lugares_data[0]),
            'libres': int(lugares_data[1]),
            'ocupados': int(lugares_data[2]),
            'reservados': int(lugares_data[3]),
            'ingresos_hoy': ingresos_hoy,
            'vehiculos_activos': vehiculos_activos,
            'timestamp': datetime.now().strftime('%H:%M:%S')
        }
        return jsonify({'success': True, 'estadisticas': estadisticas}), 200
    except Exception as e:
        current_app.logger.error(f"Error obteniendo estadísticas: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        try:
            if cursor:
                cursor.close()
            conexion.close()
        except Exception:
            pass
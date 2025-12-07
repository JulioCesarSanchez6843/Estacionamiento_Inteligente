# Modulos/api_simulacion.py
from flask import Blueprint, jsonify, session, request  
from database.conexion import obtener_conexion
import oracledb
from datetime import datetime

api_bp = Blueprint('api', __name__)

@api_bp.route('/estacionamiento')
def api_estacionamiento():
    """Endpoint para obtener el estado actual del estacionamiento (sin simulación)"""
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'error': 'Error de conexión a la base de datos'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Obtener todos los lugares con su estado actual INCLUYENDO DATOS DE RESERVA
        cursor.execute("""
            SELECT 
                numero_lugar,
                zona,
                estado,
                tipo_lugar,
                tarifa_hora,
                reservado_para,
                fecha_reserva,
                minutos_reserva
            FROM lugares_estacionamiento
            ORDER BY 
                CASE tipo_lugar 
                    WHEN 'discapacitado' THEN 1
                    WHEN 'motos' THEN 2
                    WHEN 'preferente' THEN 3
                    WHEN 'general' THEN 4
                    WHEN 'camion_carga' THEN 5
                    ELSE 6
                END,
                numero_lugar
        """)
        
        lugares = cursor.fetchall()
        
        # Formatear los datos para el frontend
        datos = []
        for lugar in lugares:
            # Calcular tiempo restante para reservas
            tiempo_restante_min = 0
            if lugar[2] == 'reservado' and lugar[6]:  # estado = 'reservado' y fecha_reserva no es NULL
                fecha_reserva = lugar[6]
                minutos_reserva = lugar[7] or 5  # default 5 minutos
                
                # Calcular diferencia en minutos
                if isinstance(fecha_reserva, datetime):
                    tiempo_transcurrido = (datetime.now() - fecha_reserva).total_seconds() / 60
                    tiempo_restante_min = max(0, minutos_reserva - tiempo_transcurrido)
            
            datos.append({
                'numero_lugar': lugar[0],
                'zona': lugar[1],
                'estado': lugar[2].lower() if lugar[2] else 'libre',
                'tipo_lugar': lugar[3],
                'tarifa_hora': float(lugar[4]) if lugar[4] else 0.00,
                'reservado_para': lugar[5],
                'fecha_reserva': lugar[6].isoformat() if lugar[6] else None,
                'minutos_reserva': lugar[7],
                'tiempo_restante_min': round(tiempo_restante_min, 1)
            })
        
        # Obtener estadísticas
        cursor.execute("""
            SELECT 
                COUNT(*) as total_lugares,
                SUM(CASE WHEN estado = 'libre' THEN 1 ELSE 0 END) as libres,
                SUM(CASE WHEN estado = 'ocupado' THEN 1 ELSE 0 END) as ocupados,
                SUM(CASE WHEN estado = 'reservado' THEN 1 ELSE 0 END) as reservados
            FROM lugares_estacionamiento
        """)
        
        stats = cursor.fetchone()
        
        # Obtener tarifas vigentes
        cursor.execute("""
            SELECT tipo_vehiculo, primera_hora, horas_siguientes, maximo_diario
            FROM tarifas
            WHERE activo = 'S' AND (vigente_hasta IS NULL OR vigente_hasta >= SYSDATE)
        """)
        
        tarifas = []
        for tarifa in cursor.fetchall():
            tarifas.append({
                'tipo_vehiculo': tarifa[0],
                'primera_hora': float(tarifa[1]),
                'horas_siguientes': float(tarifa[2]),
                'maximo_diario': float(tarifa[3]) if tarifa[3] else None
            })
        
        return jsonify({
            'lugares': datos,
            'estadisticas': {
                'total': stats[0],
                'libres': stats[1],
                'ocupados': stats[2],
                'reservados': stats[3]
            },
            'tarifas': tarifas
        })
        
    except oracledb.Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conexion.close()

@api_bp.route('/registros_activos')
def api_registros_activos():
    """Endpoint para obtener los registros activos actuales"""
    if 'rol' not in session or session.get('rol') != 'administrador':
        return jsonify({'error': 'No autorizado'}), 403
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'error': 'Error de conexión a la base de datos'}), 500
    
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            SELECT 
                r.id_registro,
                c.nombre as cliente_nombre,
                c.tipo_cliente,
                l.numero_lugar,
                l.zona,
                l.tipo_lugar,
                r.placa_vehiculo,
                r.tipo_vehiculo,
                TO_CHAR(r.hora_entrada, 'HH24:MI:SS') as hora_entrada,
                r.observaciones
            FROM registros_estacionamiento r
            LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            WHERE r.estado = 'activo'
            ORDER BY r.hora_entrada DESC
        """)
        
        registros = []
        for reg in cursor.fetchall():
            registros.append({
                'id_registro': reg[0],
                'cliente_nombre': reg[1] or 'Cliente no registrado',
                'tipo_cliente': reg[2] or 'regular',
                'numero_lugar': reg[3],
                'zona': reg[4],
                'tipo_lugar': reg[5],
                'placa_vehiculo': reg[6],
                'tipo_vehiculo': reg[7],
                'hora_entrada': reg[8],
                'observaciones': reg[9] or ''
            })
        
        return jsonify({'registros_activos': registros})
        
    except oracledb.Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conexion.close()

@api_bp.route('/estadisticas_tiempo_real')
def api_estadisticas_tiempo_real():
    """Endpoint para estadísticas en tiempo real (para dashboard)"""
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'error': 'Error de conexión a la base de datos'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Estadísticas generales
        cursor.execute("""
            SELECT 
                (SELECT COUNT(*) FROM clientes) as total_clientes,
                (SELECT COUNT(*) FROM lugares_estacionamiento WHERE estado = 'libre') as lugares_libres,
                (SELECT COUNT(*) FROM registros_estacionamiento WHERE estado = 'activo') as registros_activos,
                (SELECT COALESCE(SUM(monto_pagar), 0) FROM registros_estacionamiento 
                 WHERE estado = 'finalizado' AND TRUNC(hora_salida) = TRUNC(SYSDATE)) as ingresos_hoy,
                (SELECT COUNT(*) FROM registros_estacionamiento 
                 WHERE estado = 'finalizado' AND TRUNC(hora_salida) = TRUNC(SYSDATE)) as transacciones_hoy
            FROM dual
        """)
        
        stats = cursor.fetchone()
        
        # Lugares por tipo
        cursor.execute("""
            SELECT tipo_lugar, COUNT(*) as total,
                   SUM(CASE WHEN estado = 'libre' THEN 1 ELSE 0 END) as libres,
                   SUM(CASE WHEN estado = 'ocupado' THEN 1 ELSE 0 END) as ocupados,
                   SUM(CASE WHEN estado = 'reservado' THEN 1 ELSE 0 END) as reservados
            FROM lugares_estacionamiento
            GROUP BY tipo_lugar
            ORDER BY tipo_lugar
        """)
        
        lugares_tipo = []
        for lugar in cursor.fetchall():
            lugares_tipo.append({
                'tipo': lugar[0],
                'total': lugar[1],
                'libres': lugar[2],
                'ocupados': lugar[3],
                'reservados': lugar[4]
            })
        
        # Clientes por tipo
        cursor.execute("""
            SELECT tipo_cliente, COUNT(*) as total
            FROM clientes
            GROUP BY tipo_cliente
        """)
        
        clientes_tipo = {}
        for cliente in cursor.fetchall():
            clientes_tipo[cliente[0]] = cliente[1]
        
        # RESERVAS ACTIVAS - CORREGIDO: Usando lugares_estacionamiento en lugar de tabla reservas
        cursor.execute("""
            SELECT COUNT(*) as reservas_activas
            FROM lugares_estacionamiento
            WHERE estado = 'reservado'
            AND fecha_reserva IS NOT NULL
            AND (fecha_reserva + (minutos_reserva/1440)) > SYSTIMESTAMP
        """)
        
        reservas_activas = cursor.fetchone()[0] or 0
        
        return jsonify({
            'total_clientes': stats[0],
            'lugares_libres': stats[1],
            'registros_activos': stats[2],
            'ingresos_hoy': float(stats[3]) if stats[3] else 0,
            'transacciones_hoy': stats[4],
            'lugares_tipo': lugares_tipo,
            'clientes_tipo': clientes_tipo,
            'reservas_activas': reservas_activas
        })
        
    except oracledb.Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conexion.close()

@api_bp.route('/simular_cambio_estado/<string:numero_lugar>')
def simular_cambio_estado(numero_lugar):
    """Endpoint para simular cambios de estado (solo para desarrollo/testing)"""
    if 'rol' not in session or session.get('rol') != 'administrador':
        return jsonify({'error': 'No autorizado'}), 403
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'error': 'Error de conexión a la base de datos'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Obtener estado actual y datos de reserva
        cursor.execute("""
            SELECT estado, reservado_para, fecha_reserva 
            FROM lugares_estacionamiento 
            WHERE numero_lugar = :lugar
        """, {'lugar': numero_lugar})
        
        resultado = cursor.fetchone()
        
        if not resultado:
            return jsonify({'error': 'Lugar no encontrado'}), 404
        
        estado_actual = resultado[0]
        reservado_para = resultado[1]
        fecha_reserva = resultado[2]
        
        # Cambiar estado: libre → ocupado → libre
        if estado_actual == 'libre':
            nuevo_estado = 'ocupado'
            # Si estaba libre, no hay datos de reserva que limpiar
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
            # Si estaba reservado, limpiar también los campos de reserva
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
        
        return jsonify({
            'success': True,
            'numero_lugar': numero_lugar,
            'estado_anterior': estado_actual,
            'estado_nuevo': nuevo_estado,
            'reserva_limpiada': True if estado_actual == 'reservado' else False
        })
        
    except oracledb.Error as e:
        conexion.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conexion.close()

@api_bp.route('/clientes')
def api_clientes():
    """Endpoint para obtener lista de clientes (solo administradores)"""
    if 'rol' not in session or session.get('rol') != 'administrador':
        return jsonify({'error': 'No autorizado'}), 403
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'error': 'Error de conexión a la base de datos'}), 500
    
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            SELECT 
                id_cliente,
                nombre,
                correo_electronico,
                tipo_cliente,
                telefono,
                placa_vehiculo,
                tipo_vehiculo,
                TO_CHAR(fecha_registro, 'DD/MM/YYYY HH24:MI') as fecha_registro
            FROM clientes
            ORDER BY fecha_registro DESC
        """)
        
        clientes = []
        for cliente in cursor.fetchall():
            clientes.append({
                'id_cliente': cliente[0],
                'nombre': cliente[1],
                'correo': cliente[2],
                'tipo_cliente': cliente[3],
                'telefono': cliente[4],
                'placa_vehiculo': cliente[5],
                'tipo_vehiculo': cliente[6],
                'fecha_registro': cliente[7]
            })
        
        return jsonify({'clientes': clientes})
        
    except oracledb.Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conexion.close()

@api_bp.route('/historial_registros')
def api_historial_registros():
    """Endpoint para obtener historial de registros (solo administradores)"""
    if 'rol' not in session or session.get('rol') != 'administrador':
        return jsonify({'error': 'No autorizado'}), 403
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'error': 'Error de conexión a la base de datos'}), 500
    
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            SELECT 
                r.id_registro,
                c.nombre as cliente_nombre,
                l.numero_lugar,
                r.placa_vehiculo,
                r.tipo_vehiculo,
                TO_CHAR(r.hora_entrada, 'DD/MM/YYYY HH24:MI:SS') as hora_entrada,
                TO_CHAR(r.hora_salida, 'DD/MM/YYYY HH24:MI:SS') as hora_salida,
                r.tiempo_total_minutos,
                r.monto_total,
                r.monto_descuento,
                r.monto_pagar,
                r.metodo_pago,
                r.tienda_validadora,
                r.estado,
                r.observaciones
            FROM registros_estacionamiento r
            LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
            JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
            ORDER BY r.hora_entrada DESC
            FETCH FIRST 100 ROWS ONLY
        """)
        
        historial = []
        for reg in cursor.fetchall():
            historial.append({
                'id_registro': reg[0],
                'cliente_nombre': reg[1] or 'Cliente no registrado',
                'numero_lugar': reg[2],
                'placa_vehiculo': reg[3],
                'tipo_vehiculo': reg[4],
                'hora_entrada': reg[5],
                'hora_salida': reg[6] if reg[6] else 'En curso',
                'tiempo_total_minutos': reg[7],
                'monto_total': float(reg[8]) if reg[8] else 0,
                'monto_descuento': float(reg[9]) if reg[9] else 0,
                'monto_pagar': float(reg[10]) if reg[10] else 0,
                'metodo_pago': reg[11] or 'pendiente',
                'tienda_validadora': reg[12],
                'estado': reg[13],
                'observaciones': reg[14] or ''
            })
        
        return jsonify({'historial': historial})
        
    except oracledb.Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conexion.close()

@api_bp.route('/lugares_disponibles')
def api_lugares_disponibles():
    """Endpoint para obtener lugares disponibles filtrados por tipo"""
    tipo_vehiculo = request.args.get('tipo_vehiculo', 'auto')
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'error': 'Error de conexión a la base de datos'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Determinar qué tipo de lugar es adecuado para el vehículo
        if tipo_vehiculo == 'moto':
            tipos_lugar_validos = ['motos', 'general']
        elif tipo_vehiculo == 'camion_carga':
            tipos_lugar_validos = ['camion_carga', 'general']
        elif tipo_vehiculo == 'auto':
            tipos_lugar_validos = ['general', 'preferente', 'discapacitado']
        else:
            tipos_lugar_validos = ['general']
        
        # Construir la consulta con parámetros seguros
        query = """
            SELECT 
                numero_lugar,
                zona,
                estado,
                tipo_lugar,
                tarifa_hora,
                reservado_para
            FROM lugares_estacionamiento
            WHERE estado = 'libre'
            AND tipo_lugar IN ("""
        
        # Añadir placeholders para cada tipo
        placeholders = ', '.join([':tipo' + str(i) for i in range(len(tipos_lugar_validos))])
        query += placeholders + """)
            ORDER BY 
                CASE tipo_lugar 
                    WHEN 'discapacitado' THEN 1
                    WHEN 'motos' THEN 2
                    WHEN 'preferente' THEN 3
                    WHEN 'general' THEN 4
                    WHEN 'camion_carga' THEN 5
                    ELSE 6
                END,
                numero_lugar
        """
        
        # Crear diccionario de parámetros
        params = {}
        for i, tipo in enumerate(tipos_lugar_validos):
            params[f'tipo{i}'] = tipo
        
        cursor.execute(query, params)
        
        lugares = []
        for lugar in cursor.fetchall():
            lugares.append({
                'numero_lugar': lugar[0],
                'zona': lugar[1],
                'estado': lugar[2].lower() if lugar[2] else 'libre',
                'tipo_lugar': lugar[3],
                'tarifa_hora': float(lugar[4]) if lugar[4] else 0.00,
                'reservado_para': lugar[5]
            })
        
        return jsonify({
            'tipo_vehiculo': tipo_vehiculo,
            'lugares_disponibles': lugares,
            'total_disponibles': len(lugares)
        })
        
    except oracledb.Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conexion.close()

@api_bp.route('/estado_reservas')
def api_estado_reservas():
    """Endpoint para obtener el estado actual de todas las reservas"""
    if 'rol' not in session or session.get('rol') != 'administrador':
        return jsonify({'error': 'No autorizado'}), 403
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'error': 'Error de conexión a la base de datos'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Obtener todas las reservas activas con información detallada
        cursor.execute("""
            SELECT 
                numero_lugar,
                zona,
                tipo_lugar,
                tarifa_hora,
                reservado_para,
                fecha_reserva,
                minutos_reserva,
                -- Calcular tiempo restante en minutos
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
                'tarifa_hora': float(reserva[3]) if reserva[3] else 0.00,
                'reservado_para': reserva[4],
                'fecha_reserva': reserva[5].isoformat() if reserva[5] else None,
                'minutos_reserva': reserva[6],
                'tiempo_restante_min': round(float(reserva[7]), 1)
            })
        
        # Contar reservas que han expirado pero no han sido limpiadas
        cursor.execute("""
            SELECT COUNT(*) as reservas_expiradas
            FROM lugares_estacionamiento
            WHERE estado = 'reservado'
            AND fecha_reserva IS NOT NULL
            AND (fecha_reserva + (minutos_reserva/1440)) < SYSTIMESTAMP
        """)
        
        reservas_expiradas = cursor.fetchone()[0] or 0
        
        return jsonify({
            'reservas_activas': reservas,
            'total_reservas_activas': len(reservas),
            'reservas_expiradas': reservas_expiradas
        })
        
    except oracledb.Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conexion.close()
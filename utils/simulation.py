# utils/simulation.py - VERSIÓN CENTRO COMERCIAL (SIN SIMULACIÓN ACTIVA)
import random
from datetime import datetime, timedelta
import oracledb
from database.conexion import obtener_conexion
from .config import SIMULATION_STATE, Config

def cargar_estacionamiento_centro_comercial():
    """Cargar datos reales del estacionamiento del centro comercial"""
    conexion = obtener_conexion()
    if not conexion:
        return []
    
    cursor = conexion.cursor()
    
    try:
        # Obtener todos los lugares con información completa
        cursor.execute("""
            SELECT 
                numero_lugar, 
                zona, 
                estado, 
                tipo_lugar, 
                tarifa_hora,
                reservado_para,
                observaciones
            FROM lugares_estacionamiento
            ORDER BY 
                CASE 
                    WHEN tipo_lugar = 'discapacitado' THEN 1
                    WHEN tipo_lugar = 'motos' THEN 2
                    WHEN tipo_lugar = 'preferente' THEN 3
                    WHEN tipo_lugar = 'general' THEN 4
                    WHEN tipo_lugar = 'camion_carga' THEN 5
                    ELSE 6
                END,
                numero_lugar
        """)
        
        datos = []
        for lugar in cursor.fetchall():
            datos.append({
                'numero_lugar': lugar[0],
                'zona': lugar[1],
                'estado': lugar[2].lower() if lugar[2] else 'libre',
                'tipo_lugar': lugar[3],
                'tarifa_hora': float(lugar[4]) if lugar[4] else 0.00,
                'reservado_para': lugar[5],
                'observaciones': lugar[6],
                'es_discapacitado': lugar[3] == 'discapacitado',
                'es_preferente': lugar[3] == 'preferente',
                'es_moto': lugar[3] == 'motos',
                'es_camion': lugar[3] == 'camion_carga'
            })
        
        return datos
        
    except oracledb.Error as e:
        print(f"Error al cargar estacionamiento: {e}")
        return []
    finally:
        cursor.close()
        conexion.close()

def simular_estacionamiento_centro_comercial():
    """Función de simulación (desactivada por defecto)"""
    if not Config.SIMULATION_ENABLED:
        return  # Simulación desactivada
    
    print("[SIMULACIÓN] Iniciando simulación de estacionamiento...")
    
    conexion = obtener_conexion()
    if not conexion:
        return
    
    cursor = conexion.cursor()
    now = datetime.now()
    
    try:
        # 1. Liberar reservas expiradas
        cursor.execute("""
            SELECT R.id_reserva, LE.numero_lugar 
            FROM reservas R
            JOIN lugares_estacionamiento LE ON R.id_lugar = LE.id_lugar
            WHERE R.estado = 'activa' 
            AND R.fecha_hora_expiracion < CURRENT_TIMESTAMP
        """)
        
        reservas_expiradas = cursor.fetchall()
        
        if reservas_expiradas:
            print(f"[SIMULACIÓN] Liberando {len(reservas_expiradas)} reservas expiradas")
            
            for id_reserva, num_lugar in reservas_expiradas:
                cursor.execute("""
                    UPDATE lugares_estacionamiento 
                    SET estado = 'libre',
                        reservado_para = NULL 
                    WHERE numero_lugar = :nl
                """, {'nl': num_lugar})
                
                cursor.execute("""
                    UPDATE reservas 
                    SET estado = 'finalizada', 
                        fecha_hora_salida = CURRENT_TIMESTAMP 
                    WHERE id_reserva = :idr
                """, {'idr': id_reserva})
        
        # 2. Simular entradas/salidas aleatorias (solo en horario comercial)
        if verificar_horario_apertura():
            # Simular algunas salidas (lugares ocupados que se liberan)
            cursor.execute("""
                SELECT LE.numero_lugar, RE.hora_entrada
                FROM registros_estacionamiento RE
                JOIN lugares_estacionamiento LE ON RE.id_lugar = LE.id_lugar
                WHERE RE.estado = 'activo'
                AND LE.estado = 'ocupado'
                AND RE.hora_entrada < SYSTIMESTAMP - INTERVAL '2' HOUR
            """)
            
            registros_largos = cursor.fetchall()
            
            if registros_largos and random.random() < 0.3:  # 30% probabilidad
                for num_lugar, hora_entrada in registros_largos[:3]:  # Máximo 3
                    # Calcular tarifa y finalizar registro
                    cursor.execute("""
                        SELECT RE.tipo_vehiculo, RE.id_cliente
                        FROM registros_estacionamiento RE
                        WHERE RE.estado = 'activo'
                        AND EXISTS (
                            SELECT 1 FROM lugares_estacionamiento 
                            WHERE numero_lugar = :nl AND id_lugar = RE.id_lugar
                        )
                    """, {'nl': num_lugar})
                    
                    registro_data = cursor.fetchone()
                    if registro_data:
                        tipo_vehiculo, id_cliente = registro_data
                        
                        # Calcular tiempo y monto (simplificado)
                        tiempo_minutos = random.randint(60, 240)  # 1-4 horas
                        tarifa_info = calcular_tarifa(tipo_vehiculo, tiempo_minutos, False)
                        
                        # Actualizar registro
                        cursor.execute("""
                            UPDATE registros_estacionamiento 
                            SET estado = 'finalizado',
                                hora_salida = CURRENT_TIMESTAMP,
                                tiempo_total_minutos = :tiempo,
                                monto_total = :total,
                                monto_pagar = :pagar,
                                metodo_pago = 'efectivo'
                            WHERE estado = 'activo'
                            AND EXISTS (
                                SELECT 1 FROM lugares_estacionamiento 
                                WHERE numero_lugar = :nl AND id_lugar = registros_estacionamiento.id_lugar
                            )
                        """, {
                            'tiempo': tiempo_minutos,
                            'total': tarifa_info['monto_total'],
                            'pagar': tarifa_info['monto_final'],
                            'nl': num_lugar
                        })
                        
                        # Liberar lugar
                        cursor.execute("""
                            UPDATE lugares_estacionamiento 
                            SET estado = 'libre'
                            WHERE numero_lugar = :nl
                        """, {'nl': num_lugar})
                        
                        print(f"[SIMULACIÓN] Lugar {num_lugar} liberado después de {tiempo_minutos} minutos")
        
        conexion.commit()
        print("[SIMULACIÓN] Simulación completada")
        
    except Exception as e:
        print(f"[ERROR SIMULACIÓN] {e}")
        conexion.rollback()
    finally:
        cursor.close()
        conexion.close()

def verificar_horario_apertura():
    """Verificar si está dentro del horario comercial"""
    ahora = datetime.now().time()
    try:
        apertura = datetime.strptime(Config.HORARIO_APERTURA, "%H:%M").time()
        cierre = datetime.strptime(Config.HORARIO_CIERRE, "%H:%M").time()
        return apertura <= ahora <= cierre
    except:
        return True  # Si hay error, asumir que está abierto

def calcular_tarifa(tipo_vehiculo, minutos, tiene_descuento):
    """Función auxiliar para calcular tarifas"""
    # Importar aquí para evitar dependencia circular
    from .helpers import calcular_tarifa as ct
    return ct(tipo_vehiculo, minutos, tiene_descuento)
# Modulos/reservas.py
from flask import Blueprint, request, jsonify, session
from database.conexion import obtener_conexion
from utils.helpers import obtener_id_usuario_sesion
from utils.config import Config
import oracledb
from datetime import datetime, timedelta
import threading
import time

reservas_bp = Blueprint('reservas', __name__)

# ============= FUNCIÓN PARA LIBERAR RESERVAS EXpiradas =============
def liberar_reservas_expiradas_continuamente():
    """Función que corre en segundo plano liberando reservas expiradas"""
    while True:
        try:
            conexion = obtener_conexion()
            if conexion:
                cursor = conexion.cursor()
                
                # 1. Primero obtenemos las reservas activas que han expirado
                cursor.execute("""
                    SELECT R.id_reserva, LE.numero_lugar 
                    FROM reservas R
                    JOIN lugares_estacionamiento LE ON R.id_lugar = LE.id_lugar
                    WHERE R.estado = 'activa' 
                    AND R.fecha_hora_expiracion < CURRENT_TIMESTAMP
                """)
                
                reservas_expiradas = cursor.fetchall()
                
                if reservas_expiradas:
                    print(f"[AUTO-LIBERACIÓN] Encontradas {len(reservas_expiradas)} reservas expiradas")
                
                # 2. Liberar cada reserva expirada
                for id_reserva, num_lugar in reservas_expiradas:
                    print(f"[AUTO-LIBERACIÓN] Liberando lugar {num_lugar} (reserva {id_reserva})")
                    
                    # Actualizar el estado del lugar a 'libre'
                    cursor.execute("""
                        UPDATE lugares_estacionamiento 
                        SET estado = 'libre' 
                        WHERE numero_lugar = :nl
                    """, {'nl': num_lugar})
                    
                    # Marcar la reserva como 'finalizada'
                    cursor.execute("""
                        UPDATE reservas 
                        SET estado = 'finalizada', 
                            fecha_hora_salida = CURRENT_TIMESTAMP 
                        WHERE id_reserva = :idr
                    """, {'idr': id_reserva})
                
                if reservas_expiradas:
                    conexion.commit()
                
                cursor.close()
                conexion.close()
        
        except Exception as e:
            print(f"[ERROR AUTO-LIBERACIÓN] {e}")
        
        # Esperar 15 segundos antes de revisar nuevamente
        time.sleep(15)

# Iniciar el hilo en segundo plano
try:
    hilo_liberacion = threading.Thread(
        target=liberar_reservas_expiradas_continuamente,
        daemon=True  # Esto hace que el hilo se cierre cuando la app se cierre
    )
    hilo_liberacion.start()
    print("[SISTEMA] Hilo de liberación automática de reservas INICIADO")
except Exception as e:
    print(f"[ERROR] No se pudo iniciar el hilo de liberación: {e}")

# ============= RUTAS DE RESERVAS =============
@reservas_bp.route('/reservar_lugar', methods=['POST'])
def reservar_lugar():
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
        
        # Primero verificar si el usuario ya tiene una reserva activa
        consulta_reserva_activa = """
            SELECT COUNT(*), LE.numero_lugar, R.fecha_hora_expiracion
            FROM reservas R
            JOIN lugares_estacionamiento LE ON R.id_lugar = LE.id_lugar
            WHERE R.estado = 'activa' 
            AND (
                (R.id_usuario = :idu AND :rol != 'invitado')
                OR 
                (R.id_usuario IS NULL AND R.comentario_reserva = :identificador AND :rol = 'invitado')
            )
            GROUP BY LE.numero_lugar, R.fecha_hora_expiracion
        """
        cursor.execute(consulta_reserva_activa, {
            'idu': id_usuario_bd, 
            'identificador': identificador_reserva,
            'rol': rol_usuario
        })

        resultado_reserva = cursor.fetchone()
        
        if resultado_reserva and resultado_reserva[0] > 0:
            num_lugar_reservado = resultado_reserva[1]
            fecha_expiracion_db = resultado_reserva[2]
            
            # Si ya tiene reserva en ESTE MISMO lugar, devolver info actualizada
            if num_lugar_reservado == numero_lugar:
                # Calcular tiempo restante exacto en segundos
                cursor.execute("""
                    SELECT 
                        EXTRACT(DAY FROM (R.fecha_hora_expiracion - CURRENT_TIMESTAMP)) * 86400 +
                        EXTRACT(HOUR FROM (R.fecha_hora_expiracion - CURRENT_TIMESTAMP)) * 3600 +
                        EXTRACT(MINUTE FROM (R.fecha_hora_expiracion - CURRENT_TIMESTAMP)) * 60 +
                        EXTRACT(SECOND FROM (R.fecha_hora_expiracion - CURRENT_TIMESTAMP))
                    FROM reservas R
                    WHERE R.estado = 'activa' 
                    AND R.id_usuario = :idu
                    AND R.comentario_reserva = :identificador
                """, {'idu': id_usuario_bd, 'identificador': identificador_reserva})
                
                segundos_restantes_result = cursor.fetchone()
                segundos_restantes = int(segundos_restantes_result[0]) if segundos_restantes_result else 0
                
                return jsonify({
                    'success': True,
                    'tiene_reserva_existente': True,
                    'message': f'Ya tienes una reserva activa para el lugar {numero_lugar}.',
                    'lugar_reservado': numero_lugar,
                    'expira_en': max(0, segundos_restantes),
                    'minutos_restantes': max(0, int(segundos_restantes / 60))
                })
            else:
                # Tiene reserva en OTRO lugar
                return jsonify({
                    'success': False, 
                    'message': f'Ya tienes una reserva activa en el lugar {num_lugar_reservado}. Solo puedes tener una reserva a la vez.',
                    'lugar_reservado_otro': num_lugar_reservado
                }), 409
        
        # Si no tiene reserva, proceder con la reserva normal
        cursor.execute("UPDATE lugares_estacionamiento SET estado = 'reservado' WHERE id_lugar = :idl", {'idl': id_lugar})

        # Calcular fecha de expiración (1 minuto desde ahora)
        fecha_expiracion = datetime.now() + timedelta(minutes=Config.RESERVATION_MINUTES)
        
        # Calcular segundos exactos hasta la expiración
        segundos_hasta_expiracion = Config.RESERVATION_MINUTES * 60
        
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
        
        print(f"[RESERVA] Lugar {numero_lugar} reservado por {identificador_reserva}. Expira en {segundos_hasta_expiracion} segundos")

        return jsonify({
            'success': True, 
            'message': f'Lugar {numero_lugar} reservado. Tienes {Config.RESERVATION_MINUTES} minuto para ocuparlo.',
            'lugar_reservado': numero_lugar,
            'expira_en': segundos_hasta_expiracion,  # ¡CORREGIDO! Ahora será 60 segundos (00:59)
            'minutos_restantes': Config.RESERVATION_MINUTES,
            'fecha_expiracion': fecha_expiracion.strftime('%H:%M:%S')
        })

    except oracledb.Error as e:
        print(f"[ERROR RESERVA] {e}")
        conexion.rollback()
        return jsonify({'success': False, 'message': f'Error de BD: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()

@reservas_bp.route('/verificar_reserva/<int:num_lugar>')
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
                # Si está expirado, liberar automáticamente
                cursor.execute("UPDATE lugares_estacionamiento SET estado = 'libre' WHERE numero_lugar = :nl", {'nl': num_lugar})
                cursor.execute("""
                    UPDATE reservas SET estado = 'finalizada', fecha_hora_salida = CURRENT_TIMESTAMP 
                    WHERE id_reserva = :idr
                """, {'idr': id_reserva})
                
                conexion.commit()
                print(f"[VERIFICACIÓN] Lugar {num_lugar} liberado por expiración")
                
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
            'expira_en': expira_en,
            'minutos_restantes': int(expira_en / 60) if expira_en > 0 else 0
        })
    except Exception as e:
        print(f"[ERROR VERIFICACIÓN] {e}")
        conexion.rollback() 
        return jsonify({'success': False, 'message': f'Error interno al verificar estado: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()

@reservas_bp.route('/obtener_reserva_activa', methods=['GET'])
def obtener_reserva_activa():
    """Obtiene la reserva activa del usuario actual (si tiene una)"""
    if 'rol' not in session or session['rol'] not in ['estudiante', 'profesor', 'administrativo', 'invitado']:
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403
    
    rol_usuario = session.get('rol')
    num_cuenta_sesion = session.get('numero_cuenta')
    id_usuario_bd = None
    
    if rol_usuario != 'invitado':
        id_usuario_bd = obtener_id_usuario_sesion()
    
    if id_usuario_bd is None and rol_usuario != 'invitado':
        return jsonify({'success': False, 'message': 'No se pudo identificar al usuario.'}), 400
    
    identificador_reserva = num_cuenta_sesion
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Buscar la reserva activa del usuario
        consulta = """
            SELECT LE.numero_lugar, R.fecha_hora_expiracion, R.id_reserva
            FROM reservas R
            JOIN lugares_estacionamiento LE ON R.id_lugar = LE.id_lugar
            WHERE R.estado = 'activa' 
            AND (
                (R.id_usuario = :idu AND :rol != 'invitado')
                OR 
                (R.id_usuario IS NULL AND R.comentario_reserva = :identificador AND :rol = 'invitado')
            )
        """
        
        cursor.execute(consulta, {
            'idu': id_usuario_bd, 
            'identificador': identificador_reserva,
            'rol': rol_usuario
        })
        
        reserva = cursor.fetchone()
        
        if not reserva:
            return jsonify({
                'success': True,
                'tiene_reserva': False,
                'message': 'No tienes reservas activas.'
            })
        
        num_lugar, fecha_expiracion_db, id_reserva = reserva
        
        # Calcular tiempo restante
        cursor.execute("""
            SELECT 
                EXTRACT(DAY FROM (R.fecha_hora_expiracion - CURRENT_TIMESTAMP)) * 86400 +
                EXTRACT(HOUR FROM (R.fecha_hora_expiracion - CURRENT_TIMESTAMP)) * 3600 +
                EXTRACT(MINUTE FROM (R.fecha_hora_expiracion - CURRENT_TIMESTAMP)) * 60 +
                EXTRACT(SECOND FROM (R.fecha_hora_expiracion - CURRENT_TIMESTAMP))
            FROM reservas R
            WHERE R.id_reserva = :idr
        """, {'idr': id_reserva})
        
        segundos_restantes_float = cursor.fetchone()[0]
        segundos_restantes = int(round(segundos_restantes_float))
        
        return jsonify({
            'success': True,
            'tiene_reserva': True,
            'lugar_reservado': num_lugar,
            'expira_en': max(0, segundos_restantes),
            'minutos_restantes': max(0, int(segundos_restantes / 60)),
            'mensaje': f'Tienes una reserva activa para el lugar {num_lugar}'
        })
        
    except Exception as e:
        print(f"[ERROR OBTENER RESERVA] {e}")
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()

@reservas_bp.route('/liberar_todas_expiradas', methods=['POST'])
def liberar_todas_expiradas():
    """Ruta para liberar manualmente todas las reservas expiradas (para testing)"""
    if 'rol' not in session:
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Liberar todas las reservas expiradas
        cursor.execute("""
            SELECT COUNT(*) 
            FROM reservas R
            WHERE R.estado = 'activa' 
            AND R.fecha_hora_expiracion < CURRENT_TIMESTAMP
        """)
        
        count_expiradas = cursor.fetchone()[0]
        
        if count_expiradas > 0:
            # Actualizar lugares
            cursor.execute("""
                UPDATE lugares_estacionamiento 
                SET estado = 'libre' 
                WHERE id_lugar IN (
                    SELECT id_lugar FROM reservas 
                    WHERE estado = 'activa' 
                    AND fecha_hora_expiracion < CURRENT_TIMESTAMP
                )
            """)
            
            # Actualizar reservas
            cursor.execute("""
                UPDATE reservas 
                SET estado = 'finalizada', 
                    fecha_hora_salida = CURRENT_TIMESTAMP 
                WHERE estado = 'activa' 
                AND fecha_hora_expiracion < CURRENT_TIMESTAMP
            """)
            
            conexion.commit()
            
            return jsonify({
                'success': True,
                'message': f'Se liberaron {count_expiradas} reservas expiradas.'
            })
        else:
            return jsonify({
                'success': True,
                'message': 'No hay reservas expiradas para liberar.'
            })
    
    except Exception as e:
        print(f"[ERROR LIBERACIÓN MANUAL] {e}")
        conexion.rollback()
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()
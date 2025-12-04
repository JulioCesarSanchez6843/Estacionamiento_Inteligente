# Modulos/reservas.py - CON EXPIRACIÓN AUTOMÁTICA USANDO LOS NUEVOS CAMPOS
from flask import Blueprint, request, jsonify, session
from database.conexion import obtener_conexion
import oracledb
from datetime import datetime, timedelta
import threading
import time

reservas_bp = Blueprint('reservas', __name__)

# ============= HILO DE EXPIRACIÓN AUTOMÁTICA =============
def expirar_reservas_automaticamente():
    """Hilo que expira reservas automáticamente cada 30 segundos usando los nuevos campos"""
    while True:
        try:
            conexion = obtener_conexion()
            if not conexion:
                time.sleep(30)
                continue
            
            cursor = conexion.cursor()
            
            # Usamos los NUEVOS CAMPOS: fecha_reserva y minutos_reserva
            cursor.execute("""
                SELECT numero_lugar, reservado_para, fecha_reserva, minutos_reserva
                FROM lugares_estacionamiento 
                WHERE estado = 'reservado'
                AND reservado_para IS NOT NULL
                AND fecha_reserva IS NOT NULL
            """)
            
            reservas_activas = cursor.fetchall()
            
            reservas_expiradas = 0
            
            for num_lugar, reservado_para, fecha_reserva_db, minutos_reserva in reservas_activas:
                try:
                    # Convertir la fecha de la base de datos a objeto datetime
                    if isinstance(fecha_reserva_db, str):
                        fecha_reserva = datetime.strptime(fecha_reserva_db.split('.')[0], '%Y-%m-%d %H:%M:%S')
                    else:
                        fecha_reserva = fecha_reserva_db
                    
                    # Calcular si ha pasado más tiempo del permitido
                    tiempo_transcurrido = (datetime.now() - fecha_reserva).total_seconds() / 60  # en minutos
                    
                    # Usar los minutos_reserva guardados (por defecto 5)
                    minutos_permiso = minutos_reserva if minutos_reserva is not None else 5
                    
                    if tiempo_transcurrido > minutos_permiso:
                        # Liberar el lugar
                        cursor.execute("""
                            UPDATE lugares_estacionamiento 
                            SET estado = 'libre',
                                reservado_para = NULL,
                                fecha_reserva = NULL,
                                minutos_reserva = 5
                            WHERE numero_lugar = :nl
                        """, {'nl': num_lugar})
                        reservas_expiradas += 1
                        print(f"[EXPIRACIÓN] Lugar {num_lugar} expirado ({tiempo_transcurrido:.1f} minutos > {minutos_permiso} minutos)")
                        
                except Exception as e:
                    print(f"[ERROR EXPIRACIÓN] Error procesando lugar {num_lugar}: {e}")
                    # Si hay error, liberar el lugar por seguridad
                    cursor.execute("""
                        UPDATE lugares_estacionamiento 
                        SET estado = 'libre',
                            reservado_para = NULL,
                            fecha_reserva = NULL
                        WHERE numero_lugar = :nl
                    """, {'nl': num_lugar})
                    reservas_expiradas += 1
            
            # También limpiar reservas sin fecha (por si hay datos inconsistentes)
            cursor.execute("""
                UPDATE lugares_estacionamiento 
                SET estado = 'libre',
                    reservado_para = NULL
                WHERE estado = 'reservado'
                AND fecha_reserva IS NULL
                AND reservado_para IS NOT NULL
            """)
            
            limpiados = cursor.rowcount
            if limpiados > 0:
                reservas_expiradas += limpiados
            
            if reservas_expiradas > 0:
                conexion.commit()
                print(f"[EXPIRACIÓN] {reservas_expiradas} reservas expiradas liberadas")
            
            cursor.close()
            conexion.close()
            
        except Exception as e:
            print(f"[ERROR EXPIRACIÓN] {e}")
        
        # Esperar 30 segundos antes de revisar nuevamente
        time.sleep(30)

# Iniciar el hilo
try:
    hilo_expiracion = threading.Thread(
        target=expirar_reservas_automaticamente,
        daemon=True
    )
    hilo_expiracion.start()
    print("[SISTEMA] Hilo de expiración automática de reservas INICIADO (usando nuevos campos)")
except Exception as e:
    print(f"[ERROR] No se pudo iniciar el hilo de expiración: {e}")

# ============= FUNCIONES AUXILIARES =============
def obtener_id_cliente_sesion():
    """Obtener el ID del cliente desde la sesión"""
    if 'id_cliente' in session:
        return session['id_cliente']
    elif 'rol' in session and session['rol'] == 'invitado':
        return None
    else:
        correo = session.get('correo')
        if correo:
            conexion = obtener_conexion()
            if conexion:
                cursor = conexion.cursor()
                try:
                    cursor.execute("""
                        SELECT id_cliente FROM clientes 
                        WHERE correo_electronico = :correo
                    """, {'correo': correo})
                    resultado = cursor.fetchone()
                    if resultado:
                        return resultado[0]
                except Exception as e:
                    print(f"Error obteniendo id_cliente por correo: {e}")
                finally:
                    cursor.close()
                    conexion.close()
        return None

# ============= RUTAS DE RESERVAS =============
@reservas_bp.route('/reservar_lugar', methods=['POST'])
def reservar_lugar():
    """Reservar un lugar con expiración automática usando los nuevos campos"""
    if 'rol' not in session or session['rol'] not in ['regular', 'preferente', 'discapacitado', 'administrador', 'invitado']:
        return jsonify({'success': False, 'message': 'Solo usuarios logueados pueden reservar.'}), 403

    numero_lugar = request.json.get('numero_lugar')
    rol_usuario = session.get('rol')
    
    id_cliente = None
    if rol_usuario != 'invitado':
        id_cliente = obtener_id_cliente_sesion()
    
    if rol_usuario != 'invitado' and id_cliente is None:
        return jsonify({'success': False, 'message': 'No se pudo identificar al cliente.'}), 400
    
    # Identificador para la reserva
    if rol_usuario == 'invitado':
        identificador_reserva = f"Invitado: {session.get('nombre', 'Invitado')}"
    else:
        identificador_reserva = f"Cliente: {session.get('correo', 'Cliente')}"

    if not numero_lugar or not identificador_reserva:
        return jsonify({'success': False, 'message': 'Datos faltantes.'}), 400

    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500

    cursor = conexion.cursor()
    
    try:
        # Verificar si el lugar existe
        cursor.execute("""
            SELECT id_lugar, estado, tipo_lugar, tarifa_hora 
            FROM lugares_estacionamiento 
            WHERE numero_lugar = :nl
        """, {'nl': numero_lugar})
        
        lugar_data = cursor.fetchone()

        if not lugar_data:
            return jsonify({'success': False, 'message': 'El lugar no existe.'}), 404
        
        id_lugar, estado_actual, tipo_lugar, tarifa = lugar_data

        # Verificar si el lugar está disponible
        if estado_actual.lower() != 'libre':
            if estado_actual.lower() == 'ocupado':
                mensaje = "Este lugar está OCUPADO y no puede ser reservado."
            elif estado_actual.lower() == 'reservado':
                cursor.execute("""
                    SELECT reservado_para, fecha_reserva, minutos_reserva 
                    FROM lugares_estacionamiento 
                    WHERE numero_lugar = :nl
                """, {'nl': numero_lugar})
                reserva_data = cursor.fetchone()
                reservado_para = reserva_data[0]
                fecha_reserva = reserva_data[1]
                minutos_reserva = reserva_data[2] or 5
                
                # Verificar si la reserva ya expiró
                if fecha_reserva:
                    try:
                        if isinstance(fecha_reserva, str):
                            fecha_reserva_obj = datetime.strptime(fecha_reserva.split('.')[0], '%Y-%m-%d %H:%M:%S')
                        else:
                            fecha_reserva_obj = fecha_reserva
                        
                        tiempo_transcurrido = (datetime.now() - fecha_reserva_obj).total_seconds() / 60
                        if tiempo_transcurrido > minutos_reserva:
                            # La reserva expiró, podemos liberarla y reservar
                            cursor.execute("""
                                UPDATE lugares_estacionamiento 
                                SET estado = 'libre',
                                    reservado_para = NULL,
                                    fecha_reserva = NULL
                                WHERE numero_lugar = :nl
                            """, {'nl': numero_lugar})
                            conexion.commit()
                            print(f"[RESERVA] Lugar {numero_lugar} liberado (reserva expirada)")
                        else:
                            mensaje = f"El lugar ya está reservado por: {reservado_para} (expira en {int(minutos_reserva - tiempo_transcurrido)} minutos)"
                            return jsonify({'success': False, 'message': mensaje}), 409
                    except:
                        mensaje = f"El lugar ya está reservado por: {reservado_para}"
                        return jsonify({'success': False, 'message': mensaje}), 409
                else:
                    mensaje = f"El lugar ya está reservado por: {reservado_para}"
                    return jsonify({'success': False, 'message': mensaje}), 409
            else:
                mensaje = f"El lugar no está disponible (estado: {estado_actual})."
                return jsonify({'success': False, 'message': mensaje}), 409
        
        # Verificar tipo de lugar vs tipo de vehículo
        if rol_usuario != 'invitado' and id_cliente:
            cursor.execute("""
                SELECT tipo_vehiculo FROM clientes WHERE id_cliente = :idc
            """, {'idc': id_cliente})
            
            vehiculo_data = cursor.fetchone()
            if vehiculo_data:
                tipo_vehiculo = vehiculo_data[0]
                
                if tipo_lugar == 'motos' and tipo_vehiculo != 'moto':
                    return jsonify({
                        'success': False, 
                        'message': f'Los lugares para motos solo pueden ser usados por motos. Tu vehículo es: {tipo_vehiculo}.'
                    }), 409
                elif tipo_lugar == 'camion_carga' and tipo_vehiculo != 'camion_carga':
                    return jsonify({
                        'success': False, 
                        'message': f'Los lugares para camiones solo pueden ser usados por camiones. Tu vehículo es: {tipo_vehiculo}.'
                    }), 409
        
        # Verificar si el usuario ya tiene una reserva activa
        cursor.execute("""
            SELECT numero_lugar, fecha_reserva, minutos_reserva 
            FROM lugares_estacionamiento 
            WHERE reservado_para = :identificador 
            AND estado = 'reservado'
        """, {'identificador': identificador_reserva})
        
        reserva_existente = cursor.fetchone()
        
        if reserva_existente:
            lugar_existente, fecha_reserva_existente, minutos_reserva_existente = reserva_existente
            
            # Calcular tiempo restante
            minutos_restantes = 5  # Por defecto
            if fecha_reserva_existente:
                try:
                    if isinstance(fecha_reserva_existente, str):
                        fecha_reserva_obj = datetime.strptime(fecha_reserva_existente.split('.')[0], '%Y-%m-%d %H:%M:%S')
                    else:
                        fecha_reserva_obj = fecha_reserva_existente
                    
                    tiempo_transcurrido = (datetime.now() - fecha_reserva_obj).total_seconds() / 60
                    minutos_reserva_val = minutos_reserva_existente if minutos_reserva_existente is not None else 5
                    minutos_restantes = max(0, int(minutos_reserva_val - tiempo_transcurrido))
                except:
                    pass
            
            if lugar_existente == numero_lugar:
                return jsonify({
                    'success': True,
                    'tiene_reserva_existente': True,
                    'message': f'Ya tienes una reserva activa para el lugar {numero_lugar}.',
                    'lugar_reservado': numero_lugar,
                    'minutos_restantes': minutos_restantes
                })
            else:
                return jsonify({
                    'success': False, 
                    'message': f'Ya tienes una reserva activa en el lugar {lugar_existente}. Solo puedes tener una reserva a la vez.',
                    'lugar_reservado_otro': lugar_existente
                }), 409
        
        # Hacer la reserva - Usamos los NUEVOS CAMPOS
        cursor.execute("""
            UPDATE lugares_estacionamiento 
            SET estado = 'reservado',
                reservado_para = :reservado_para,
                fecha_reserva = CURRENT_TIMESTAMP,
                minutos_reserva = 5
            WHERE id_lugar = :idl
        """, {
            'idl': id_lugar,
            'reservado_para': identificador_reserva
        })

        conexion.commit()
        
        print(f"[RESERVA] Lugar {numero_lugar} reservado por {identificador_reserva}")

        return jsonify({
            'success': True, 
            'message': f'Lugar {numero_lugar} reservado. Tienes 5 minutos para ocuparlo.',
            'lugar_reservado': numero_lugar,
            'minutos_restantes': 5,
            'tipo_lugar': tipo_lugar,
            'tarifa': tarifa
        })

    except oracledb.Error as e:
        print(f"[ERROR RESERVA] {e}")
        conexion.rollback()
        return jsonify({'success': False, 'message': f'Error de BD: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()

@reservas_bp.route('/verificar_reserva/<string:num_lugar>')
def verificar_reserva(num_lugar):
    """Verificar estado de un lugar con tiempo restante usando los nuevos campos"""
    if 'rol' not in session:
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403
        
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500
        
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            SELECT estado, tipo_lugar, tarifa_hora, reservado_para, fecha_reserva, minutos_reserva
            FROM lugares_estacionamiento 
            WHERE numero_lugar = :nl
        """, {'nl': num_lugar})
        
        resultado = cursor.fetchone()
        
        if not resultado:
            return jsonify({'success': False, 'message': 'Lugar no encontrado.'})

        estado_lugar, tipo_lugar, tarifa, reservado_para, fecha_reserva, minutos_reserva = resultado
        estado_lugar = estado_lugar.lower() if estado_lugar else 'libre'
        
        minutos_restantes = 0
        
        # Calcular tiempo restante si está reservado
        if estado_lugar == 'reservado' and fecha_reserva:
            try:
                if isinstance(fecha_reserva, str):
                    fecha_reserva_obj = datetime.strptime(fecha_reserva.split('.')[0], '%Y-%m-%d %H:%M:%S')
                else:
                    fecha_reserva_obj = fecha_reserva
                
                tiempo_transcurrido = (datetime.now() - fecha_reserva_obj).total_seconds() / 60
                minutos_reserva_val = minutos_reserva if minutos_reserva is not None else 5
                minutos_restantes = max(0, int(minutos_reserva_val - tiempo_transcurrido))
                
                # Si ya expiró, liberarlo
                if minutos_restantes == 0:
                    cursor.execute("""
                        UPDATE lugares_estacionamiento 
                        SET estado = 'libre',
                            reservado_para = NULL,
                            fecha_reserva = NULL
                        WHERE numero_lugar = :nl
                    """, {'nl': num_lugar})
                    conexion.commit()
                    estado_lugar = 'libre'
                    reservado_para = None
                    print(f"[VERIFICACIÓN] Lugar {num_lugar} expirado automáticamente")
                    
            except Exception as e:
                print(f"Error calculando tiempo restante: {e}")
        
        return jsonify({
            'success': True,
            'estado': estado_lugar,
            'tipo_lugar': tipo_lugar,
            'tarifa': tarifa,
            'reservado_para': reservado_para,
            'minutos_restantes': minutos_restantes
        })
        
    except Exception as e:
        print(f"[ERROR VERIFICACIÓN] {e}")
        return jsonify({'success': False, 'message': f'Error interno: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()

@reservas_bp.route('/obtener_reserva_activa', methods=['GET'])
def obtener_reserva_activa():
    """Obtiene la reserva activa del usuario con tiempo restante usando los nuevos campos"""
    if 'rol' not in session:
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403
    
    rol_usuario = session.get('rol')
    
    if rol_usuario == 'invitado':
        identificador_reserva = f"Invitado: {session.get('nombre', 'Invitado')}"
    else:
        identificador_reserva = f"Cliente: {session.get('correo', 'Cliente')}"
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Buscar la reserva activa
        cursor.execute("""
            SELECT numero_lugar, tipo_lugar, tarifa_hora, fecha_reserva, minutos_reserva
            FROM lugares_estacionamiento 
            WHERE reservado_para = :identificador 
            AND estado = 'reservado'
        """, {'identificador': identificador_reserva})
        
        reserva = cursor.fetchone()
        
        if not reserva:
            return jsonify({
                'success': True,
                'tiene_reserva': False,
                'message': 'No tienes reservas activas.'
            })
        
        num_lugar, tipo_lugar, tarifa, fecha_reserva, minutos_reserva = reserva
        
        # Calcular tiempo restante
        minutos_restantes = 5  # Por defecto
        
        if fecha_reserva:
            try:
                if isinstance(fecha_reserva, str):
                    fecha_reserva_obj = datetime.strptime(fecha_reserva.split('.')[0], '%Y-%m-%d %H:%M:%S')
                else:
                    fecha_reserva_obj = fecha_reserva
                
                tiempo_transcurrido = (datetime.now() - fecha_reserva_obj).total_seconds() / 60
                minutos_reserva_val = minutos_reserva if minutos_reserva is not None else 5
                minutos_restantes = max(0, int(minutos_reserva_val - tiempo_transcurrido))
            except:
                pass
        
        return jsonify({
            'success': True,
            'tiene_reserva': True,
            'lugar_reservado': num_lugar,
            'tipo_lugar': tipo_lugar,
            'tarifa': tarifa,
            'minutos_restantes': minutos_restantes,
            'mensaje': f'Tienes una reserva activa para el lugar {num_lugar}'
        })
        
    except Exception as e:
        print(f"[ERROR OBTENER RESERVA] {e}")
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()

@reservas_bp.route('/ocupar_lugar/<string:num_lugar>', methods=['POST'])
def ocupar_lugar(num_lugar):
    """Marca un lugar como ocupado usando los nuevos campos"""
    if 'rol' not in session:
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403
    
    rol_usuario = session.get('rol')
    
    if rol_usuario == 'invitado':
        identificador_reserva = f"Invitado: {session.get('nombre', 'Invitado')}"
    else:
        identificador_reserva = f"Cliente: {session.get('correo', 'Cliente')}"
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Verificar si el lugar está reservado por el usuario
        cursor.execute("""
            SELECT id_lugar, tipo_lugar, tarifa_hora
            FROM lugares_estacionamiento 
            WHERE numero_lugar = :nl
            AND reservado_para = :identificador 
            AND estado = 'reservado'
        """, {
            'nl': num_lugar,
            'identificador': identificador_reserva
        })
        
        lugar = cursor.fetchone()
        
        if not lugar:
            return jsonify({
                'success': False,
                'message': 'No tienes una reserva activa para este lugar o la reserva ha expirado.'
            }), 404
        
        id_lugar, tipo_lugar, tarifa = lugar
        
        # Actualizar el lugar a 'ocupado' - Limpiamos los campos de reserva
        cursor.execute("""
            UPDATE lugares_estacionamiento 
            SET estado = 'ocupado',
                reservado_para = NULL,
                fecha_reserva = NULL,
                minutos_reserva = 5
            WHERE id_lugar = :idl
        """, {'idl': id_lugar})
        
        # Para clientes registrados, crear registro
        if rol_usuario != 'invitado':
            id_cliente = obtener_id_cliente_sesion()
            if id_cliente:
                cursor.execute("""
                    SELECT placa_vehiculo, tipo_vehiculo 
                    FROM clientes 
                    WHERE id_cliente = :idc
                """, {'idc': id_cliente})
                
                cliente_data = cursor.fetchone()
                if cliente_data:
                    placa_vehiculo, tipo_vehiculo = cliente_data
                    
                    cursor.execute("""
                        INSERT INTO registros_estacionamiento 
                        (id_cliente, id_lugar, placa_vehiculo, tipo_vehiculo, 
                         hora_entrada, estado, observaciones)
                        VALUES (:idc, :idl, :placa, :tipo_veh, 
                                CURRENT_TIMESTAMP, 'activo', 'Reserva convertida a ocupación')
                    """, {
                        'idc': id_cliente,
                        'idl': id_lugar,
                        'placa': placa_vehiculo,
                        'tipo_veh': tipo_vehiculo
                    })
        
        conexion.commit()
        
        return jsonify({
            'success': True,
            'message': f'Lugar {num_lugar} marcado como ocupado.',
            'lugar': num_lugar,
            'tipo_lugar': tipo_lugar,
            'tarifa': tarifa
        })
        
    except Exception as e:
        print(f"[ERROR OCUPAR LUGAR] {e}")
        conexion.rollback()
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()

@reservas_bp.route('/liberar_reserva/<string:num_lugar>', methods=['POST'])
def liberar_reserva(num_lugar):
    """Liberar una reserva manualmente"""
    if 'rol' not in session or session['rol'] not in ['regular', 'preferente', 'discapacitado', 'administrador', 'invitado']:
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403
    
    rol_usuario = session.get('rol')
    
    if rol_usuario == 'invitado':
        identificador_reserva = f"Invitado: {session.get('nombre', 'Invitado')}"
    else:
        identificador_reserva = f"Cliente: {session.get('correo', 'Cliente')}"
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Verificar si el lugar está reservado por el usuario
        cursor.execute("""
            UPDATE lugares_estacionamiento 
            SET estado = 'libre',
                reservado_para = NULL,
                fecha_reserva = NULL,
                minutos_reserva = 5
            WHERE numero_lugar = :nl
            AND reservado_para = :identificador 
            AND estado = 'reservado'
            RETURNING id_lugar INTO :id_lugar
        """, {
            'nl': num_lugar,
            'identificador': identificador_reserva,
            'id_lugar': cursor.var(oracledb.NUMBER)
        })
        
        if cursor.fetchone() is None:
            return jsonify({
                'success': False,
                'message': 'No tienes una reserva activa para este lugar o ya está liberado.'
            }), 404
        
        conexion.commit()
        
        return jsonify({
            'success': True,
            'message': f'Reserva del lugar {num_lugar} liberada correctamente.'
        })
        
    except Exception as e:
        print(f"[ERROR LIBERAR RESERVA] {e}")
        conexion.rollback()
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()

@reservas_bp.route('/liberar_todas_expiradas', methods=['POST'])
def liberar_todas_expiradas():
    """Liberar manualmente todas las reservas expiradas (para administradores)"""
    if 'rol' not in session or session['rol'] != 'administrador':
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Contar reservas expiradas
        cursor.execute("""
            SELECT COUNT(*) 
            FROM lugares_estacionamiento 
            WHERE estado = 'reservado'
            AND fecha_reserva IS NOT NULL
            AND (fecha_reserva + (minutos_reserva/1440)) < CURRENT_TIMESTAMP
        """)
        
        count_expiradas = cursor.fetchone()[0]
        
        if count_expiradas > 0:
            # Liberar reservas expiradas
            cursor.execute("""
                UPDATE lugares_estacionamiento 
                SET estado = 'libre',
                    reservado_para = NULL,
                    fecha_reserva = NULL
                WHERE estado = 'reservado'
                AND fecha_reserva IS NOT NULL
                AND (fecha_reserva + (minutos_reserva/1440)) < CURRENT_TIMESTAMP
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
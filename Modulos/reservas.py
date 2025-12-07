# Modulos/reservas.py
from flask import Blueprint, request, jsonify, session
from database.conexion import obtener_conexion
import oracledb
from datetime import datetime
import threading
import time

reservas_bp = Blueprint('reservas', __name__)

# ---------- CONFIGURACIÓN CENTRALIZADA ----------
# ¡CAMBIAR SOLO AQUÍ EL TIEMPO DE RESERVA POR DEFECTO!
TIEMPO_RESERVA_DEFAULT = 5  # minutos por defecto (cambiar este valor)
# -----------------------------------------------

# ---------- HILO DE EXPIRACIÓN AUTOMÁTICA ----------
def expirar_reservas_automaticamente():
    """
    Hilo que expira reservas periódicamente.
    Revisa reservas con fecha_reserva y minutos_reserva, calcula segundos transcuridos
    y libera las que exceden el tiempo asignado.
    """
    INTERVALO_SEG = 30
    while True:
        try:
            conexion = obtener_conexion()
            if not conexion:
                time.sleep(INTERVALO_SEG)
                continue

            cursor = conexion.cursor()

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
                    # Normalizar fecha_reserva a datetime
                    if isinstance(fecha_reserva_db, str):
                        fr = datetime.strptime(fecha_reserva_db.split('.')[0], '%Y-%m-%d %H:%M:%S')
                    else:
                        fr = fecha_reserva_db

                    minutos_permiso = int(minutos_reserva) if minutos_reserva is not None else TIEMPO_RESERVA_DEFAULT
                    segundos_permiso = minutos_permiso * 60
                    elapsed = (datetime.now() - fr).total_seconds()

                    if elapsed > segundos_permiso:
                        cursor.execute("""
                            UPDATE lugares_estacionamiento
                            SET estado = 'libre',
                                reservado_para = NULL,
                                fecha_reserva = NULL,
                                minutos_reserva = :tiempo_default
                            WHERE numero_lugar = :nl
                        """, {'nl': num_lugar, 'tiempo_default': TIEMPO_RESERVA_DEFAULT})
                        reservas_expiradas += 1
                        print(f"[EXPIRACIÓN] Lugar {num_lugar} expirado ({elapsed/60:.1f} min > {minutos_permiso} min)")

                except Exception as e:
                    print(f"[ERROR EXPIRACIÓN] procesando lugar {num_lugar}: {e}")
                    # intentar liberar por seguridad
                    try:
                        cursor.execute("""
                            UPDATE lugares_estacionamiento
                            SET estado = 'libre',
                                reservado_para = NULL,
                                fecha_reserva = NULL
                            WHERE numero_lugar = :nl
                        """, {'nl': num_lugar})
                        reservas_expiradas += 1
                    except Exception as e2:
                        print(f"[ERROR EXPIRACIÓN] al liberar lugar {num_lugar}: {e2}")

            # limpiar registros inconsistentes (reservado pero sin fecha)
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

        time.sleep(INTERVALO_SEG)

# arrancar hilo daemon
try:
    hilo_expiracion = threading.Thread(target=expirar_reservas_automaticamente, daemon=True)
    hilo_expiracion.start()
    print("[SISTEMA] Hilo de expiración automática de reservas INICIADO")
except Exception as e:
    print(f"[ERROR] No se pudo iniciar el hilo de expiración: {e}")


# ---------- AUXILIARES ----------
def obtener_id_cliente_sesion():
    """Obtener id_cliente desde la sesión si aplica."""
    if 'id_cliente' in session:
        return session['id_cliente']
    if 'rol' in session and session['rol'] == 'invitado':
        return None
    correo = session.get('correo')
    if correo:
        conexion = obtener_conexion()
        if conexion:
            cursor = conexion.cursor()
            try:
                cursor.execute("SELECT id_cliente FROM clientes WHERE correo_electronico = :correo", {'correo': correo})
                r = cursor.fetchone()
                if r:
                    return r[0]
            except Exception as e:
                print(f"Error obteniendo id_cliente por correo: {e}")
            finally:
                cursor.close()
                conexion.close()
    return None


# ---------- RUTAS DE RESERVAS ----------
@reservas_bp.route('/reservar_lugar', methods=['POST'])
def reservar_lugar():
    """
    Reservar un lugar.
    JSON aceptado: { "numero_lugar": "G-002", "minutos_reserva": 1 (opcional para pruebas) }
    Responde tiempo_restante en SEGUNDOS en la clave 'tiempo_restante' (también 'segundos_restantes').
    """
    if 'rol' not in session or session['rol'] not in ['regular', 'preferente', 'discapacitado', 'administrador', 'invitado']:
        return jsonify({'success': False, 'message': 'Solo usuarios logueados pueden reservar.'}), 403

    data = request.get_json(silent=True) or {}
    numero_lugar = data.get('numero_lugar') or (request.json.get('numero_lugar') if request.json else None)
    minutos_reserva_req = data.get('minutos_reserva', None)  # opcional
    rol_usuario = session.get('rol')

    id_cliente = None
    if rol_usuario != 'invitado':
        id_cliente = obtener_id_cliente_sesion()

    if rol_usuario != 'invitado' and id_cliente is None:
        return jsonify({'success': False, 'message': 'No se pudo identificar al cliente.'}), 400

    identificador_reserva = f"Invitado: {session.get('nombre', 'Invitado')}" if rol_usuario == 'invitado' else f"Cliente: {session.get('correo', 'Cliente')}"

    if not numero_lugar or not identificador_reserva:
        return jsonify({'success': False, 'message': 'Datos faltantes.'}), 400

    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500

    cursor = conexion.cursor()
    try:
        # obtener estado actual
        cursor.execute("""
            SELECT id_lugar, estado, tipo_lugar, tarifa_hora
            FROM lugares_estacionamiento
            WHERE numero_lugar = :nl
        """, {'nl': numero_lugar})
        lugar_data = cursor.fetchone()
        if not lugar_data:
            return jsonify({'success': False, 'message': 'El lugar no existe.'}), 404

        id_lugar, estado_actual, tipo_lugar, tarifa = lugar_data
        estado_actual = (estado_actual or 'libre').lower()

        # si no está libre, manejar casos
        if estado_actual != 'libre':
            if estado_actual == 'ocupado':
                return jsonify({'success': False, 'message': 'Este lugar está OCUPADO y no puede ser reservado.'}), 409
            elif estado_actual == 'reservado':
                # obtener datos de reserva
                cursor.execute("""
                    SELECT reservado_para, fecha_reserva, minutos_reserva
                    FROM lugares_estacionamiento
                    WHERE numero_lugar = :nl
                """, {'nl': numero_lugar})
                rd = cursor.fetchone()
                reservado_para = rd[0]
                fecha_reserva = rd[1]
                minutos_reserva_bd = int(rd[2]) if rd[2] is not None else TIEMPO_RESERVA_DEFAULT

                if fecha_reserva:
                    try:
                        fr_obj = datetime.strptime(str(fecha_reserva).split('.')[0], '%Y-%m-%d %H:%M:%S') if isinstance(fecha_reserva, str) else fecha_reserva
                        elapsed = (datetime.now() - fr_obj).total_seconds()
                        remaining_sec = max(0, int(minutos_reserva_bd * 60 - elapsed))

                        if remaining_sec == 0:
                            # expiró: liberar y continuar para reservar
                            cursor.execute("""
                                UPDATE lugares_estacionamiento
                                SET estado = 'libre',
                                    reservado_para = NULL,
                                    fecha_reserva = NULL,
                                    minutos_reserva = :tiempo_default
                                WHERE numero_lugar = :nl
                            """, {'nl': numero_lugar, 'tiempo_default': TIEMPO_RESERVA_DEFAULT})
                            conexion.commit()
                            # vamos a crear la reserva abajo
                        else:
                            # si es la misma persona, devolver su reserva (sin reiniciar fecha)
                            if reservado_para == identificador_reserva:
                                return jsonify({
                                    'success': True,
                                    'tiene_reserva_existente': True,
                                    'message': f'Ya tienes una reserva activa para el lugar {numero_lugar}.',
                                    'lugar_reservado': numero_lugar,
                                    'tiempo_restante': int(remaining_sec),
                                    'segundos_restantes': int(remaining_sec),
                                    'minutos_restantes': int(remaining_sec // 60)
                                })
                            # si es otro, no permitir reservar
                            return jsonify({'success': False, 'message': f'El lugar ya está reservado por: {reservado_para} (restan ~{remaining_sec//60} min).'}), 409
                    except Exception as e:
                        print(f"[ERROR RESERVA] verificando fecha_reserva: {e}")
                        return jsonify({'success': False, 'message': f'El lugar ya está reservado por: {reservado_para}'}), 409
                else:
                    return jsonify({'success': False, 'message': f'El lugar ya está reservado por: {reservado_para}'}), 409
            else:
                return jsonify({'success': False, 'message': f'El lugar no está disponible (estado: {estado_actual}).'}), 409

        # verificación de tipo de vehículo (si aplica)
        if rol_usuario != 'invitado' and id_cliente:
            cursor.execute("SELECT tipo_vehiculo FROM clientes WHERE id_cliente = :idc", {'idc': id_cliente})
            td = cursor.fetchone()
            if td:
                tipo_vehiculo = td[0]
                if tipo_lugar == 'motos' and tipo_vehiculo != 'moto':
                    return jsonify({'success': False, 'message': f'Los lugares para motos solo pueden ser usados por motos. Tu vehículo es: {tipo_vehiculo}.'}), 409
                if tipo_lugar == 'camion_carga' and tipo_vehiculo != 'camion_carga':
                    return jsonify({'success': False, 'message': f'Los lugares para camiones solo pueden ser usados por camiones. Tu vehículo es: {tipo_vehiculo}.'}), 409

        # verificar si el usuario ya tiene otra reserva distinta
        cursor.execute("""
            SELECT numero_lugar, fecha_reserva, minutos_reserva
            FROM lugares_estacionamiento
            WHERE reservado_para = :identificador
            AND estado = 'reservado'
        """, {'identificador': identificador_reserva})
        reserva_existente = cursor.fetchone()
        if reserva_existente:
            lugar_existente, fecha_reserva_existente, minutos_reserva_existente = reserva_existente
            remaining_sec = 0
            if fecha_reserva_existente:
                try:
                    fr_obj = datetime.strptime(str(fecha_reserva_existente).split('.')[0], '%Y-%m-%d %H:%M:%S') if isinstance(fecha_reserva_existente, str) else fecha_reserva_existente
                    elapsed = (datetime.now() - fr_obj).total_seconds()
                    minutos_val = int(minutos_reserva_existente) if minutos_reserva_existente is not None else TIEMPO_RESERVA_DEFAULT
                    remaining_sec = max(0, int(minutos_val * 60 - elapsed))
                except:
                    remaining_sec = 0

            if str(lugar_existente) == str(numero_lugar):
                # la misma reserva -> no reiniciar, devolver tiempo restante
                return jsonify({
                    'success': True,
                    'tiene_reserva_existente': True,
                    'message': f'Ya tienes una reserva activa para el lugar {numero_lugar}.',
                    'lugar_reservado': numero_lugar,
                    'tiempo_restante': int(remaining_sec),
                    'segundos_restantes': int(remaining_sec),
                    'minutos_restantes': int(remaining_sec // 60)
                })
            else:
                return jsonify({'success': False, 'message': f'Ya tienes una reserva activa en el lugar {lugar_existente}. Solo puedes tener una reserva a la vez.', 'lugar_reservado_otro': lugar_existente}), 409

        # crear reserva (minutos configurable para pruebas)
        minutos_para_guardar = int(minutos_reserva_req) if minutos_reserva_req is not None else TIEMPO_RESERVA_DEFAULT
        if minutos_para_guardar <= 0:
            minutos_para_guardar = 1

        # Intentar reservar (se asume que estaba libre tras la verificacion anterior)
        cursor.execute("""
            UPDATE lugares_estacionamiento
            SET estado = 'reservado',
                reservado_para = :reservado_para,
                fecha_reserva = CURRENT_TIMESTAMP,
                minutos_reserva = :minutos_reserva
            WHERE id_lugar = :idl
            AND (estado = 'libre' OR estado = 'reservado') -- la verificación anterior garantiza que libre o expiró
        """, {
            'idl': id_lugar,
            'reservado_para': identificador_reserva,
            'minutos_reserva': minutos_para_guardar
        })
        conexion.commit()

        # calcular tiempo restante justo después de guardar (aprox)
        tiempo_restante_seg = minutos_para_guardar * 60

        print(f"[RESERVA] Lugar {numero_lugar} reservado por {identificador_reserva} ({minutos_para_guardar} min)")

        return jsonify({
            'success': True,
            'message': f'Lugar {numero_lugar} reservado. Tienes {minutos_para_guardar} minutos para ocuparlo.',
            'lugar_reservado': numero_lugar,
            'tiempo_restante': int(tiempo_restante_seg),
            'segundos_restantes': int(tiempo_restante_seg),
            'minutos_restantes': int(tiempo_restante_seg // 60),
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
    """
    Verificar estado de un lugar. Devuelve 'estado' y 'tiempo_restante' en segundos cuando esté reservado.
    """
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
        estado_lugar = (estado_lugar or 'libre').lower()
        tiempo_restante_seg = 0

        if estado_lugar == 'reservado' and fecha_reserva:
            try:
                fr_obj = datetime.strptime(str(fecha_reserva).split('.')[0], '%Y-%m-%d %H:%M:%S') if isinstance(fecha_reserva, str) else fecha_reserva
                elapsed = (datetime.now() - fr_obj).total_seconds()
                minutos_val = int(minutos_reserva) if minutos_reserva is not None else TIEMPO_RESERVA_DEFAULT
                tiempo_restante_seg = max(0, int(minutos_val * 60 - elapsed))

                if tiempo_restante_seg <= 0:
                    # ya expiró -> liberar
                    cursor.execute("""
                        UPDATE lugares_estacionamiento
                        SET estado = 'libre',
                            reservado_para = NULL,
                            fecha_reserva = NULL,
                            minutos_reserva = :tiempo_default
                        WHERE numero_lugar = :nl
                    """, {'nl': num_lugar, 'tiempo_default': TIEMPO_RESERVA_DEFAULT})
                    conexion.commit()
                    estado_lugar = 'libre'
                    reservado_para = None
                    tiempo_restante_seg = 0
                    print(f"[VERIFICACIÓN] Lugar {num_lugar} expirado automáticamente")

            except Exception as e:
                print(f"[ERROR VERIFICACIÓN] calculando tiempo para {num_lugar}: {e}")

        return jsonify({
            'success': True,
            'estado': estado_lugar,
            'tipo_lugar': tipo_lugar,
            'tarifa': tarifa,
            'reservado_para': reservado_para,
            'tiempo_restante': int(tiempo_restante_seg),       # segundos
            'segundos_restantes': int(tiempo_restante_seg),   # alias
            'minutos_restantes': int(tiempo_restante_seg // 60)
        })

    except Exception as e:
        print(f"[ERROR VERIFICACIÓN] {e}")
        return jsonify({'success': False, 'message': f'Error interno: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()


@reservas_bp.route('/obtener_reserva_activa', methods=['GET'])
def obtener_reserva_activa():
    """
    Devuelve la reserva activa del usuario (si existe). Tiempo en segundos en 'tiempo_restante'.
    """
    if 'rol' not in session:
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403

    rol_usuario = session.get('rol')
    identificador_reserva = f"Invitado: {session.get('nombre', 'Invitado')}" if rol_usuario == 'invitado' else f"Cliente: {session.get('correo', 'Cliente')}"

    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500

    cursor = conexion.cursor()
    try:
        cursor.execute("""
            SELECT numero_lugar, tipo_lugar, tarifa_hora, fecha_reserva, minutos_reserva
            FROM lugares_estacionamiento
            WHERE reservado_para = :identificador
            AND estado = 'reservado'
        """, {'identificador': identificador_reserva})

        reserva = cursor.fetchone()
        if not reserva:
            return jsonify({'success': True, 'tiene_reserva': False, 'message': 'No tienes reservas activas.'})

        num_lugar, tipo_lugar, tarifa, fecha_reserva, minutos_reserva = reserva
        tiempo_restante_seg = 0

        if fecha_reserva:
            try:
                fr_obj = datetime.strptime(str(fecha_reserva).split('.')[0], '%Y-%m-%d %H:%M:%S') if isinstance(fecha_reserva, str) else fecha_reserva
                elapsed = (datetime.now() - fr_obj).total_seconds()
                minutos_val = int(minutos_reserva) if minutos_reserva is not None else TIEMPO_RESERVA_DEFAULT
                tiempo_restante_seg = max(0, int(minutos_val * 60 - elapsed))

                if tiempo_restante_seg <= 0:
                    # limpiar si expiró
                    cursor.execute("""
                        UPDATE lugares_estacionamiento
                        SET estado = 'libre',
                            reservado_para = NULL,
                            fecha_reserva = NULL,
                            minutos_reserva = :tiempo_default
                        WHERE numero_lugar = :nl
                    """, {'nl': num_lugar, 'tiempo_default': TIEMPO_RESERVA_DEFAULT})
                    conexion.commit()
                    return jsonify({'success': True, 'tiene_reserva': False, 'message': 'No tienes reservas activas (expirada).'})

            except Exception as e:
                print(f"[ERROR OBTENER_RESERVA] calculando tiempo: {e}")

        return jsonify({
            'success': True,
            'tiene_reserva': True,
            'lugar_reservado': num_lugar,
            'tipo_lugar': tipo_lugar,
            'tarifa': tarifa,
            'tiempo_restante': int(tiempo_restante_seg),
            'segundos_restantes': int(tiempo_restante_seg),
            'minutos_restantes': int(tiempo_restante_seg // 60),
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
    """Marcar un lugar como ocupado si está reservado por el usuario."""
    if 'rol' not in session:
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403

    rol_usuario = session.get('rol')
    identificador_reserva = f"Invitado: {session.get('nombre', 'Invitado')}" if rol_usuario == 'invitado' else f"Cliente: {session.get('correo', 'Cliente')}"

    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500

    cursor = conexion.cursor()
    try:
        cursor.execute("""
            SELECT id_lugar, tipo_lugar, tarifa_hora
            FROM lugares_estacionamiento
            WHERE numero_lugar = :nl
            AND reservado_para = :identificador
            AND estado = 'reservado'
        """, {'nl': num_lugar, 'identificador': identificador_reserva})

        lugar = cursor.fetchone()
        if not lugar:
            return jsonify({'success': False, 'message': 'No tienes una reserva activa para este lugar o la reserva ha expirado.'}), 404

        id_lugar, tipo_lugar, tarifa = lugar

        cursor.execute("""
            UPDATE lugares_estacionamiento
            SET estado = 'ocupado',
                reservado_para = NULL,
                fecha_reserva = NULL,
                minutos_reserva = :tiempo_default
            WHERE id_lugar = :idl
        """, {'idl': id_lugar, 'tiempo_default': TIEMPO_RESERVA_DEFAULT})

        # crear registro si es cliente registrado
        if rol_usuario != 'invitado':
            id_cliente = obtener_id_cliente_sesion()
            if id_cliente:
                cursor.execute("SELECT placa_vehiculo, tipo_vehiculo FROM clientes WHERE id_cliente = :idc", {'idc': id_cliente})
                cliente_data = cursor.fetchone()
                if cliente_data:
                    placa_vehiculo, tipo_vehiculo = cliente_data
                    cursor.execute("""
                        INSERT INTO registros_estacionamiento
                        (id_cliente, id_lugar, placa_vehiculo, tipo_vehiculo, hora_entrada, estado, observaciones)
                        VALUES (:idc, :idl, :placa, :tipo_veh, CURRENT_TIMESTAMP, 'activo', 'Reserva convertida a ocupación')
                    """, {
                        'idc': id_cliente,
                        'idl': id_lugar,
                        'placa': placa_vehiculo,
                        'tipo_veh': tipo_vehiculo
                    })

        conexion.commit()
        return jsonify({'success': True, 'message': f'Lugar {num_lugar} marcado como ocupado.', 'lugar': num_lugar, 'tipo_lugar': tipo_lugar, 'tarifa': tarifa})

    except Exception as e:
        print(f"[ERROR OCUPAR LUGAR] {e}")
        conexion.rollback()
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()


@reservas_bp.route('/liberar_reserva/<string:num_lugar>', methods=['POST'])
def liberar_reserva(num_lugar):
    """Liberar una reserva manualmente (si pertenece al usuario)."""
    if 'rol' not in session or session['rol'] not in ['regular', 'preferente', 'discapacitado', 'administrador', 'invitado']:
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403

    rol_usuario = session.get('rol')
    identificador_reserva = f"Invitado: {session.get('nombre', 'Invitado')}" if rol_usuario == 'invitado' else f"Cliente: {session.get('correo', 'Cliente')}"

    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500

    cursor = conexion.cursor()
    try:
        cursor.execute("""
            UPDATE lugares_estacionamiento
            SET estado = 'libre',
                reservado_para = NULL,
                fecha_reserva = NULL,
                minutos_reserva = :tiempo_default
            WHERE numero_lugar = :nl
            AND reservado_para = :identificador
            AND estado = 'reservado'
        """, {'nl': num_lugar, 'identificador': identificador_reserva, 'tiempo_default': TIEMPO_RESERVA_DEFAULT})

        if cursor.rowcount == 0:
            conexion.rollback()
            return jsonify({'success': False, 'message': 'No tienes una reserva activa para este lugar o ya está liberado.'}), 404

        conexion.commit()
        return jsonify({'success': True, 'message': f'Reserva del lugar {num_lugar} liberada correctamente.'})

    except Exception as e:
        print(f"[ERROR LIBERAR RESERVA] {e}")
        conexion.rollback()
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()


@reservas_bp.route('/liberar_todas_expiradas', methods=['POST'])
def liberar_todas_expiradas():
    """Liberar manualmente todas las reservas expiradas (administrador)."""
    if 'rol' not in session or session['rol'] != 'administrador':
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403

    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500

    cursor = conexion.cursor()
    try:
        cursor.execute("""
            SELECT COUNT(*)
            FROM lugares_estacionamiento
            WHERE estado = 'reservado'
            AND fecha_reserva IS NOT NULL
            AND (fecha_reserva + (minutos_reserva/1440)) < CURRENT_TIMESTAMP
        """)
        count_expiradas = cursor.fetchone()[0]

        if count_expiradas > 0:
            cursor.execute("""
                UPDATE lugares_estacionamiento
                SET estado = 'libre',
                    reservado_para = NULL,
                    fecha_reserva = NULL,
                    minutos_reserva = :tiempo_default
                WHERE estado = 'reservado'
                AND fecha_reserva IS NOT NULL
                AND (fecha_reserva + (minutos_reserva/1440)) < CURRENT_TIMESTAMP
            """, {'tiempo_default': TIEMPO_RESERVA_DEFAULT})
            conexion.commit()
            return jsonify({'success': True, 'message': f'Se liberaron {count_expiradas} reservas expiradas.'})
        else:
            return jsonify({'success': True, 'message': 'No hay reservas expiradas para liberar.'})

    except Exception as e:
        print(f"[ERROR LIBERACIÓN MANUAL] {e}")
        conexion.rollback()
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500
    finally:
        cursor.close()
        conexion.close()
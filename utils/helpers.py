# utils/helpers.py
from datetime import datetime, timedelta
import unicodedata
from database.conexion import obtener_conexion
from flask import session
import oracledb

def formatear_fecha(fecha_db, formato='%d/%m/%Y %H:%M'):
    """Convierte un objeto de fecha/hora de DB a string con formato"""
    if fecha_db is None:
        return 'N/A'
    
    if isinstance(fecha_db, str):
        try:
            if '.' in fecha_db:
                fecha_obj = datetime.strptime(fecha_db.split('.')[0], '%Y-%m-%d %H:%M:%S')
            else:
                fecha_obj = datetime.strptime(fecha_db, '%Y-%m-%d %H:%M:%S')
            return fecha_obj.strftime(formato)
        except ValueError:
            return str(fecha_db)

    try:
        return fecha_db.strftime(formato)
    except AttributeError:
        return str(fecha_db)

def obtener_id_cliente_sesion():
    """Obtener el ID del cliente desde la sesión"""
    if 'id_cliente' in session:
        return session['id_cliente']
    
    # Intentar obtener por correo si no hay id_cliente
    correo = session.get('correo_institucional')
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

def obtener_info_cliente(id_cliente=None):
    """Obtener información completa de un cliente"""
    if not id_cliente:
        id_cliente = obtener_id_cliente_sesion()
    
    if not id_cliente:
        return None
    
    conexion = obtener_conexion()
    if not conexion:
        return None
    
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            SELECT nombre, correo_electronico, tipo_cliente, 
                   telefono, placa_vehiculo, tipo_vehiculo,
                   TO_CHAR(fecha_registro, 'DD/MM/YYYY') as fecha_registro
            FROM clientes 
            WHERE id_cliente = :idc
        """, {'idc': id_cliente})
        
        resultado = cursor.fetchone()
        if resultado:
            return {
                'nombre': resultado[0],
                'correo': resultado[1],
                'tipo_cliente': resultado[2],
                'telefono': resultado[3],
                'placa_vehiculo': resultado[4],
                'tipo_vehiculo': resultado[5],
                'fecha_registro': resultado[6]
            }
        return None
        
    except Exception as e:
        print(f"Error obteniendo info cliente: {e}")
        return None
    finally:
        cursor.close()
        conexion.close()

def calcular_tarifa(tipo_vehiculo, minutos, tiene_descuento=False):
    """Calcular tarifa basada en tipo de vehículo y tiempo"""
    from .config import Config
    
    # Valores por defecto
    primera_hora = 0
    horas_siguientes = 0
    maximo_diario = None
    descuento_tienda = Config.DESCUENTO_TIENDA
    
    conexion = obtener_conexion()
    if conexion:
        cursor = conexion.cursor()
        try:
            cursor.execute("""
                SELECT primera_hora, horas_siguientes, maximo_diario, porcentaje_descuento_tienda
                FROM tarifas
                WHERE tipo_vehiculo = :tipo
                AND activo = 'S'
                AND vigente_desde <= SYSDATE
                AND (vigente_hasta IS NULL OR vigente_hasta >= SYSDATE)
            """, {'tipo': tipo_vehiculo})
            
            tarifa_data = cursor.fetchone()
            if tarifa_data:
                primera_hora = tarifa_data[0] or (Config.TARIFA_AUTO_PRIMERA_HORA if tipo_vehiculo == 'auto' else Config.TARIFA_MOTO_PRIMERA_HORA)
                horas_siguientes = tarifa_data[1] or (Config.TARIFA_AUTO_HORAS_SIGUIENTES if tipo_vehiculo == 'auto' else Config.TARIFA_MOTO_HORAS_SIGUIENTES)
                maximo_diario = tarifa_data[2]
                descuento_tienda = tarifa_data[3] or Config.DESCUENTO_TIENDA
            else:
                # Usar valores por defecto si no hay tarifa en BD
                primera_hora = Config.TARIFA_AUTO_PRIMERA_HORA if tipo_vehiculo == 'auto' else Config.TARIFA_MOTO_PRIMERA_HORA
                horas_siguientes = Config.TARIFA_AUTO_HORAS_SIGUIENTES if tipo_vehiculo == 'auto' else Config.TARIFA_MOTO_HORAS_SIGUIENTES
                descuento_tienda = Config.DESCUENTO_TIENDA
        except Exception as e:
            print(f"Error obteniendo tarifas: {e}")
            # Usar valores por defecto en caso de error
            primera_hora = Config.TARIFA_AUTO_PRIMERA_HORA if tipo_vehiculo == 'auto' else Config.TARIFA_MOTO_PRIMERA_HORA
            horas_siguientes = Config.TARIFA_AUTO_HORAS_SIGUIENTES if tipo_vehiculo == 'auto' else Config.TARIFA_MOTO_HORAS_SIGUIENTES
        finally:
            cursor.close()
            conexion.close()
    else:
        # Usar tarifas por defecto si no hay conexión
        if tipo_vehiculo == 'auto':
            primera_hora = Config.TARIFA_AUTO_PRIMERA_HORA
            horas_siguientes = Config.TARIFA_AUTO_HORAS_SIGUIENTES
        elif tipo_vehiculo == 'moto':
            primera_hora = Config.TARIFA_MOTO_PRIMERA_HORA
            horas_siguientes = Config.TARIFA_MOTO_HORAS_SIGUIENTES
        else:
            primera_hora = Config.TARIFA_AUTO_PRIMERA_HORA
            horas_siguientes = Config.TARIFA_AUTO_HORAS_SIGUIENTES
    
    # Calcular monto
    horas = minutos / 60.0
    if horas <= 1:
        monto_total = primera_hora
    else:
        monto_total = primera_hora + (horas_siguientes * (horas - 1))
    
    # Aplicar máximo diario si existe
    if maximo_diario and monto_total > maximo_diario:
        monto_total = maximo_diario
    
    # Aplicar descuento por tienda si corresponde
    if tiene_descuento:
        monto_descuento = monto_total * (descuento_tienda / 100.0)
        monto_final = monto_total - monto_descuento
    else:
        monto_descuento = 0
        monto_final = monto_total
    
    return {
        'monto_total': round(monto_total, 2),
        'monto_descuento': round(monto_descuento, 2),
        'monto_final': round(monto_final, 2),
        'horas': round(horas, 2),
        'tiene_descuento': tiene_descuento
    }

def normalizar_texto(texto):
    """Normalizar texto para búsquedas (quitar acentos, minúsculas)"""
    if not texto:
        return ""
    
    texto = texto.lower()
    texto = unicodedata.normalize('NFD', texto)
    texto = texto.encode('ascii', 'ignore').decode('utf-8')
    return texto

# Alias para compatibilidad con código existente
def normalizar(texto):
    """Alias de normalizar_texto para compatibilidad"""
    return normalizar_texto(texto)

def verificar_horario_apertura():
    """Verificar si el centro comercial está abierto"""
    from .config import Config
    
    ahora = datetime.now().time()
    apertura = datetime.strptime(Config.HORARIO_APERTURA, "%H:%M").time()
    cierre = datetime.strptime(Config.HORARIO_CIERRE, "%H:%M").time()
    
    return apertura <= ahora <= cierre

def obtener_estadisticas_rapidas():
    """Obtener estadísticas rápidas para dashboards"""
    conexion = obtener_conexion()
    if not conexion:
        return {
            'libres': 0,
            'ocupados': 0,
            'reservados': 0,
            'total_lugares': 0,
            'registros_activos': 0,
            'total_clientes': 0,
            'ingresos_hoy': 0.0
        }
    
    cursor = conexion.cursor()
    
    try:
        # Obtener múltiples estadísticas en una consulta
        cursor.execute("""
            SELECT 
                (SELECT COUNT(*) FROM lugares_estacionamiento WHERE estado = 'libre') as libres,
                (SELECT COUNT(*) FROM lugares_estacionamiento WHERE estado = 'ocupado') as ocupados,
                (SELECT COUNT(*) FROM lugares_estacionamiento WHERE estado = 'reservado') as reservados,
                (SELECT COUNT(*) FROM registros_estacionamiento WHERE estado = 'activo') as registros_activos,
                (SELECT COUNT(*) FROM clientes) as total_clientes,
                COALESCE((SELECT SUM(monto_pagar) FROM registros_estacionamiento 
                 WHERE estado = 'finalizado' AND TRUNC(hora_salida) = TRUNC(SYSDATE)), 0) as ingresos_hoy,
                (SELECT COUNT(*) FROM lugares_estacionamiento) as total_lugares
            FROM dual
        """)
        
        stats = cursor.fetchone()
        
        return {
            'libres': int(stats[0]) if stats[0] is not None else 0,
            'ocupados': int(stats[1]) if stats[1] is not None else 0,
            'reservados': int(stats[2]) if stats[2] is not None else 0,
            'registros_activos': int(stats[3]) if stats[3] is not None else 0,
            'total_clientes': int(stats[4]) if stats[4] is not None else 0,
            'ingresos_hoy': float(stats[5]) if stats[5] is not None else 0.0,
            'total_lugares': int(stats[6]) if stats[6] is not None else 0
        }
        
    except Exception as e:
        print(f"Error obteniendo estadísticas: {e}")
        return {
            'libres': 0,
            'ocupados': 0,
            'reservados': 0,
            'total_lugares': 0,
            'registros_activos': 0,
            'total_clientes': 0,
            'ingresos_hoy': 0.0
        }
    finally:
        cursor.close()
        conexion.close()
# utils/helpers.py
from datetime import datetime
import unicodedata
from database.conexion import obtener_conexion
from flask import session
import oracledb

def formatear_fecha(fecha_db, formato='%d/%m/%Y %H:%M'):
    """Convierte un objeto de fecha/hora de DB a string con formato, manejando NULLs."""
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

def obtener_id_usuario_sesion():
    if 'numero_cuenta' in session:
        numero_cuenta = session['numero_cuenta']
    elif 'correo_institucional' in session and session.get('rol') == 'invitado':
        return None
    else:
        return None

    conexion = obtener_conexion()
    if not conexion:
        print("Error: Falló la conexión a la BD al obtener ID de usuario.")
        return None
    cursor = conexion.cursor()
    
    try:
        cursor.execute("SELECT id_usuario FROM usuarios WHERE numero_cuenta = :nc", {'nc': numero_cuenta})
        id_usuario = cursor.fetchone()
        return id_usuario[0] if id_usuario else None
    except Exception as e:
        print(f"Error al buscar ID de usuario: {e}")
        return None
    finally:
        cursor.close()
        conexion.close()

def normalizar(s):
    return ''.join(
        c for c in unicodedata.normalize('NFD', s)
        if unicodedata.category(c) != 'Mn'
    ).lower()
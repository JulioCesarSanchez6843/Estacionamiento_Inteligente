# ===============================================================
# Proyecto - Proyecto Integral de Comunicación de Datos.
# Sistema de estacionamiento (FI - UAEMex).
# Alumnos: Kevin González Gutiérrez y Julio César Sánchez Méndez.
# Fecha: 09/12/25.
# ===============================================================

import oracledb

# --- Configuración de la conexión ---
DB_USER = 'centro_comercial'
DB_PASSWORD = 'Estacionamiento'
DB_DSN = 'localhost:1521/XE'

def obtener_conexion():
    """Devuelve una conexión activa a la base de datos Oracle."""
    try:
        conexion = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
        return conexion
    except oracledb.Error as e:
        print("Error al conectar con Oracle:", e)
        return None
# utils/simulation.py
import random
from datetime import datetime, timedelta
import oracledb
from database.conexion import obtener_conexion
from .config import SIMULATION_STATE, Config

def cargar_estacionamiento():
    conexion = obtener_conexion()
    if not conexion:
        return []
    
    cursor = conexion.cursor()
    now = datetime.now()
    lugares_a_liberar = []
    
    try:
        for num_lugar, release_time in list(SIMULATION_STATE.items()):
            if now >= release_time:
                lugares_a_liberar.append(num_lugar)
                
                cursor.execute("""
                    UPDATE lugares_estacionamiento 
                    SET estado = 'libre' 
                    WHERE numero_lugar = :nl AND estado = 'ocupado'
                """, {'nl': num_lugar})
                
        for num_lugar in lugares_a_liberar:
            if num_lugar in SIMULATION_STATE:
                del SIMULATION_STATE[num_lugar]
        
        conexion.commit()

    except oracledb.Error as e:
        print(f"Error al liberar lugares simulados expirados: {e}")
        conexion.rollback()
    
    cursor.execute("SELECT numero_lugar, estado FROM lugares_estacionamiento ORDER BY numero_lugar")
    datos = [{'numero_lugar': n, 'estado': e.lower()} for n, e in cursor.fetchall()]
    
    lugares_libres_nums = [lugar['numero_lugar'] for lugar in datos if lugar['estado'] == 'libre']
    
    num_simulados_activos = len([lugar for lugar in datos if lugar['estado'] == 'ocupado'])
    
    lugares_a_ocupar_simulado = []
    
    if num_simulados_activos < Config.SIMULATION_MAX_ACTIVE and lugares_libres_nums:
        lugares_faltantes = random.randint(
            Config.SIMULATION_MIN_ACTIVE, 
            Config.SIMULATION_MAX_ACTIVE
        ) - num_simulados_activos
        
        num_a_ocupar_simulado = min(lugares_faltantes, len(lugares_libres_nums))
        
        if num_a_ocupar_simulado > 0:
            lugares_a_ocupar_simulado = random.sample(lugares_libres_nums, num_a_ocupar_simulado)
            
            try:
                for num_lugar in lugares_a_ocupar_simulado:
                    tiempo_simulacion_segundos = random.randint(
                        Config.SIMULATION_MIN_SECONDS, 
                        Config.SIMULATION_MAX_SECONDS
                    )
                    release_time = now + timedelta(seconds=tiempo_simulacion_segundos)
                    
                    cursor.execute("""
                        UPDATE lugares_estacionamiento 
                        SET estado = 'ocupado' 
                        WHERE numero_lugar = :nl AND estado = 'libre'
                    """, {'nl': num_lugar})
                    
                    SIMULATION_STATE[num_lugar] = release_time
                
                conexion.commit()
                
            except oracledb.Error as e:
                print(f"Error al persistir la ocupación simulada: {e}")
                conexion.rollback()

    cursor.execute("SELECT numero_lugar, estado FROM lugares_estacionamiento ORDER BY numero_lugar")
    datos_finales = [{'numero_lugar': n, 'estado': e.lower()} for n, e in cursor.fetchall()]
    
    cursor.close()
    conexion.close()
            
    return datos_finales
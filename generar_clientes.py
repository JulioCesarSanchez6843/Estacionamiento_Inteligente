import oracledb
import random
from faker import Faker
from datetime import datetime, timedelta
import hashlib
import string

# --- Configuración de la conexión ---
DB_USER = 'centro_comercial'
DB_PASSWORD = 'Estacionamiento'
DB_DSN = 'localhost:1521/XE'

# Inicializar Faker para datos aleatorios
fake = Faker('es_MX')

def obtener_conexion():
    """Devuelve una conexión activa a la base de datos Oracle."""
    try:
        conexion = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
        return conexion
    except oracledb.Error as e:
        print("Error al conectar con Oracle:", e)
        return None

def generar_placa_mexico():
    """Genera una placa de vehículo mexicana válida."""
    # Formato: AAA-123 o AAA-12-34
    letras = ''.join(random.choices(string.ascii_uppercase, k=3))
    numeros = ''.join(random.choices(string.digits, k=3))
    return f"{letras}-{numeros}"

def generar_hash_contrasena(contrasena):
    """Genera un hash simple para la contraseña (simulando PBKDF2)."""
    # En producción, usaría un método más seguro
    salt = "saltsalt"
    return hashlib.sha256((contrasena + salt).encode()).hexdigest()

def generar_cliente_aleatorio():
    """Genera un diccionario con datos de cliente aleatorios."""
    
    # Tipos de cliente y vehículos según la base de datos
    tipos_cliente = ['regular', 'preferente', 'discapacitado']
    tipos_vehiculo = ['auto', 'moto', 'camion_carga']
    
    # Generar nombre
    nombre = fake.name()
    
    # Generar correo único
    username = fake.user_name()
    dominio = random.choice(['gmail.com', 'hotmail.com', 'outlook.com', 'yahoo.com', 'empresa.com'])
    correo = f"{username}{random.randint(100,999)}@{dominio}"
    
    # Generar contraseña (todos usarán "Cliente123" para facilidad)
    contrasena_plana = "Cliente123"
    contrasena_hash = generar_hash_contrasena(contrasena_plana)
    
    # Seleccionar tipo de cliente aleatorio
    tipo_cliente = random.choice(tipos_cliente)
    
    # Generar teléfono
    telefono = f"55{random.randint(1000,9999)}{random.randint(1000,9999)}"
    
    # Generar placa
    placa = generar_placa_mexico()
    
    # Seleccionar tipo de vehículo
    # Si es discapacitado, solo puede tener auto
    if tipo_cliente == 'discapacitado':
        tipo_vehiculo = 'auto'
    else:
        tipo_vehiculo = random.choice(tipos_vehiculo)
    
    # Fecha de registro (últimos 2 años)
    fecha_registro = fake.date_between(start_date='-2y', end_date='today')
    
    return {
        'nombre': nombre,
        'correo_electronico': correo,
        'contrasena': contrasena_hash,
        'tipo_cliente': tipo_cliente,
        'telefono': telefono,
        'placa_vehiculo': placa,
        'tipo_vehiculo': tipo_vehiculo,
        'fecha_registro': fecha_registro
    }

def insertar_cliente(conexion, cliente):
    """Inserta un cliente en la base de datos."""
    cursor = conexion.cursor()
    
    try:
        sql = """
        INSERT INTO clientes (
            nombre, correo_electronico, contrasena, tipo_cliente, 
            telefono, placa_vehiculo, tipo_vehiculo, fecha_registro
        ) VALUES (
            :nombre, :correo, :contrasena, :tipo_cliente,
            :telefono, :placa, :tipo_vehiculo, :fecha_registro
        )
        """
        
        cursor.execute(sql, {
            'nombre': cliente['nombre'],
            'correo': cliente['correo_electronico'],
            'contrasena': cliente['contrasena'],
            'tipo_cliente': cliente['tipo_cliente'],
            'telefono': cliente['telefono'],
            'placa': cliente['placa_vehiculo'],
            'tipo_vehiculo': cliente['tipo_vehiculo'],
            'fecha_registro': cliente['fecha_registro']
        })
        
        return True
        
    except oracledb.Error as e:
        print(f"Error al insertar cliente {cliente['nombre']}: {e}")
        return False
    finally:
        cursor.close()

def verificar_clientes_existentes(conexion):
    """Verifica cuántos clientes existen en la base de datos."""
    cursor = conexion.cursor()
    try:
        cursor.execute("SELECT COUNT(*) FROM clientes")
        resultado = cursor.fetchone()
        return resultado[0]
    finally:
        cursor.close()

def main():
    """Función principal para generar e insertar 100 clientes."""
    
    print("=== GENERADOR DE CLIENTES PARA SISTEMA DE ESTACIONAMIENTO ===\n")
    
    # Obtener conexión
    conexion = obtener_conexion()
    if not conexion:
        print("No se pudo establecer conexión con la base de datos.")
        return
    
    try:
        # Verificar clientes existentes
        clientes_existentes = verificar_clientes_existentes(conexion)
        print(f"Clientes existentes en la base de datos: {clientes_existentes}")
        
        # Preguntar al usuario cuántos clientes agregar
        while True:
            try:
                cantidad = int(input(f"\n¿Cuántos clientes deseas generar? (recomendado: 100): "))
                if cantidad > 0:
                    break
                else:
                    print("Por favor ingresa un número positivo.")
            except ValueError:
                print("Por favor ingresa un número válido.")
        
        print(f"\nGenerando {cantidad} clientes aleatorios...")
        
        # Contadores para estadísticas
        contadores = {
            'regular': 0,
            'preferente': 0,
            'discapacitado': 0,
            'auto': 0,
            'moto': 0,
            'camion_carga': 0
        }
        
        clientes_generados = []
        clientes_insertados = 0
        errores = 0
        
        # Generar e insertar clientes
        for i in range(cantidad):
            print(f"\rGenerando cliente {i+1}/{cantidad}...", end="")
            
            cliente = generar_cliente_aleatorio()
            clientes_generados.append(cliente)
            
            # Actualizar contadores
            contadores[cliente['tipo_cliente']] += 1
            contadores[cliente['tipo_vehiculo']] += 1
            
            # Insertar en la base de datos
            if insertar_cliente(conexion, cliente):
                clientes_insertados += 1
            else:
                errores += 1
        
        # Hacer commit de los cambios
        conexion.commit()
        
        print("\n" + "="*50)
        print("RESUMEN DE LA OPERACIÓN")
        print("="*50)
        print(f"Total de clientes generados: {cantidad}")
        print(f"Clientes insertados exitosamente: {clientes_insertados}")
        print(f"Errores durante la inserción: {errores}")
        
        print("\nESTADÍSTICAS POR TIPO DE CLIENTE:")
        print(f"  - Clientes regulares: {contadores['regular']}")
        print(f"  - Clientes preferentes: {contadores['preferente']}")
        print(f"  - Clientes discapacitados: {contadores['discapacitado']}")
        
        print("\nESTADÍSTICAS POR TIPO DE VEHÍCULO:")
        print(f"  - Autos: {contadores['auto']}")
        print(f"  - Motos: {contadores['moto']}")
        print(f"  - Camiones de carga: {contadores['camion_carga']}")
        
        # Mostrar algunos ejemplos de clientes generados
        print("\nEJEMPLOS DE CLIENTES GENERADOS:")
        print("-"*50)
        for i, cliente in enumerate(clientes_generados[:5]):  # Mostrar primeros 5
            print(f"Cliente {i+1}:")
            print(f"  Nombre: {cliente['nombre']}")
            print(f"  Correo: {cliente['correo_electronico']}")
            print(f"  Tipo: {cliente['tipo_cliente']}")
            print(f"  Vehículo: {cliente['tipo_vehiculo']} - {cliente['placa_vehiculo']}")
            print()
        
        # Mostrar información de acceso
        print("\nINFORMACIÓN DE ACCESO:")
        print("-"*50)
        print("Todos los clientes tienen la contraseña: Cliente123")
        print("(En producción, cada cliente tendría su propia contraseña)")
        
        # Verificar el total final
        total_final = verificar_clientes_existentes(conexion)
        print(f"\nTotal de clientes en la base de datos después de la inserción: {total_final}")
        
        if errores == 0:
            print("\n✅ Operación completada exitosamente!")
        else:
            print(f"\n⚠️  Operación completada con {errores} error(es).")
            
    except Exception as e:
        print(f"\n❌ Error durante la ejecución: {e}")
        conexion.rollback()
    finally:
        conexion.close()
        print("\nConexión cerrada.")

def generar_clientes_masivos():
    """Versión alternativa para generar clientes sin interacción del usuario."""
    
    print("Generando 100 clientes automáticamente...")
    
    conexion = obtener_conexion()
    if not conexion:
        print("No se pudo establecer conexión con la base de datos.")
        return
    
    try:
        clientes_insertados = 0
        
        for i in range(100):
            cliente = generar_cliente_aleatorio()
            
            if insertar_cliente(conexion, cliente):
                clientes_insertados += 1
            
            if (i + 1) % 10 == 0:
                print(f"  Generados {i + 1}/100 clientes...")
        
        conexion.commit()
        print(f"\n✅ {clientes_insertados} clientes insertados exitosamente.")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        conexion.rollback()
    finally:
        conexion.close()

if __name__ == "__main__":
    # Ejecutar con interacción del usuario
    main()
    
    # O ejecutar automáticamente 100 clientes:
    # generar_clientes_masivos()
# app.py - SISTEMA CENTRO COMERCIAL "PLAZA MAYOR"
from flask import Flask, render_template, redirect, url_for, session
from utils.config import Config
from Modulos import register_blueprints
import threading
import time

def create_app():
    app = Flask(__name__, 
                template_folder='templates',
                static_folder='static')
    
    app.config['SECRET_KEY'] = Config.SECRET_KEY
    
    # Configuración adicional
    app.config['TEMPLATES_AUTO_RELOAD'] = True
    
    # Registrar todos los blueprints
    register_blueprints(app)
    
    # Ruta principal - Redirige al inicio de sesión
    @app.route('/')
    def index():
        return redirect(url_for('auth.inicio'))
    
    # Ruta para página no encontrada
    @app.errorhandler(404)
    def pagina_no_encontrada(error):
        return render_template('error_404.html'), 404
    
    # Ruta para error interno
    @app.errorhandler(500)
    def error_interno(error):
        return render_template('error_500.html'), 500
    
    return app

def iniciar_tareas_fondo():
    """Iniciar tareas en segundo plano (simulación, limpieza, etc.)"""
    if Config.SIMULATION_ENABLED:
        from utils.simulation import simular_estacionamiento_centro_comercial
        
        def tarea_simulacion():
            while True:
                try:
                    simular_estacionamiento_centro_comercial()
                except Exception as e:
                    print(f"Error en tarea de simulación: {e}")
                time.sleep(300)  # Ejecutar cada 5 minutos
        
        # Iniciar hilo de simulación
        hilo_simulacion = threading.Thread(target=tarea_simulacion, daemon=True)
        hilo_simulacion.start()
        print("[SISTEMA] Tarea de simulación en segundo plano INICIADA")
    
    # También puedes agregar otras tareas aquí
    # como limpieza de sesiones expiradas, backups, etc.

app = create_app()

if __name__ == '__main__':
    # Iniciar tareas en segundo plano
    iniciar_tareas_fondo()
    
    # Iniciar aplicación
    print("=" * 60)
    print("  SISTEMA DE ESTACIONAMIENTO - CENTRO COMERCIAL PLAZA MAYOR")
    print("=" * 60)
    print(f"  Servidor iniciado en modo: {'DEBUG' if app.debug else 'PRODUCCIÓN'}")
    print(f"  Simulación activada: {Config.SIMULATION_ENABLED}")
    print(f"  Horario comercial: {Config.HORARIO_APERTURA} - {Config.HORARIO_CIERRE}")
    print("=" * 60)
    
    app.run(
        debug=True,
        host='0.0.0.0',  # Accesible desde cualquier IP en la red
        port=5000,
        threaded=True     # Manejar múltiples conexiones
    )
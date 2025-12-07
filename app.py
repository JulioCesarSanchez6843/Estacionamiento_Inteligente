# app.py - SISTEMA CENTRO COMERCIAL "PLAZA MAYOR"
import os
import threading
import time
from flask import Flask, render_template, redirect, url_for, session, send_from_directory
from utils.config import Config
from Modulos import register_blueprints

def create_app():
    app = Flask(__name__,
                template_folder='templates',
                static_folder='static')

    app.config['SECRET_KEY'] = Config.SECRET_KEY
    app.config['TEMPLATES_AUTO_RELOAD'] = True

    # Registrar todos los blueprints
    register_blueprints(app)

    # Ruta principal - Redirige al inicio de sesión
    @app.route('/')
    def index():
        return redirect(url_for('auth.inicio'))

    # Proveer favicon (evita 404 por favicon.ico)
    @app.route('/favicon.ico')
    def favicon():
        favicon_path = os.path.join(app.static_folder, 'favicon.ico')
        if os.path.exists(favicon_path):
            return send_from_directory(app.static_folder, 'favicon.ico')
        # No tenemos favicon: devolver vacío con código 204 (sin contenido)
        return '', 204

    # Ruta para página no encontrada (manejo robusto si falta el template)
    @app.errorhandler(404)
    def pagina_no_encontrada(error):
        try:
            # Intentar renderizar template (si existe)
            return render_template('error_404.html'), 404
        except Exception as e:
            # Fallback: HTML simple para no romper la app si falta el template
            app.logger.debug(f"error_404 template missing or rendering failed: {e}")
            fallback = (
                "<!doctype html><html lang='es'><head><meta charset='utf-8'><title>404 - No encontrado</title></head>"
                "<body style='font-family:Arial,Helvetica,sans-serif;text-align:center;padding:40px;'>"
                "<h1 style='color:#d9534f;'>404 - Página no encontrada</h1>"
                "<p>La ruta solicitada no existe.</p>"
                "<p><a href='/'>Volver al inicio</a></p>"
                "</body></html>"
            )
            return fallback, 404

    # Ruta para error interno (500) con fallback
    @app.errorhandler(500)
    def error_interno(error):
        try:
            return render_template('error_500.html'), 500
        except Exception as e:
            app.logger.debug(f"error_500 template missing or rendering failed: {e}")
            fallback = (
                "<!doctype html><html lang='es'><head><meta charset='utf-8'><title>500 - Error interno</title></head>"
                "<body style='font-family:Arial,Helvetica,sans-serif;text-align:center;padding:40px;'>"
                "<h1 style='color:#d9534f;'>500 - Error del servidor</h1>"
                "<p>Ocurrió un error interno. Inténtalo más tarde.</p>"
                "<p><a href='/'>Volver al inicio</a></p>"
                "</body></html>"
            )
            return fallback, 500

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

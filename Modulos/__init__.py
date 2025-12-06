# Modulos/__init__.py
def register_blueprints(app):
    """Registra todos los blueprints en la app Flask"""
    from .auth import auth_bp
    from .dashboards import dashboards_bp
    from .admin import admin_bp
    from .reservas import reservas_bp
    from .api_simulacion import api_bp
    from .tarifas import tarifas_bp
    from .usuarios import usuarios_bp   # <-- nuevo

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboards_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(reservas_bp, url_prefix='/reservas')
    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(tarifas_bp, url_prefix='/tarifas')
    app.register_blueprint(usuarios_bp, url_prefix='/usuarios')   # <-- nuevo

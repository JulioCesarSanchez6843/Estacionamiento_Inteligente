# app.py
from flask import Flask
from utils.config import Config
from Modulos import register_blueprints

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = Config.SECRET_KEY
    
    # Registrar todos los blueprints de una vez
    register_blueprints(app)
    
    return app

app = create_app()

if __name__ == '__main__':
    app.run(debug=True)
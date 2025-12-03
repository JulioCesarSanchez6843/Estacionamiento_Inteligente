# Modulos/api_simulacion.py
from flask import Blueprint, jsonify
from utils.simulation import cargar_estacionamiento

api_bp = Blueprint('api', __name__)

@api_bp.route('/api/estacionamiento')
def api_estacionamiento():
    datos = cargar_estacionamiento()
    return jsonify(datos)
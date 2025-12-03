# Modulos/admin.py
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, jsonify, session
from database.conexion import obtener_conexion
from utils.helpers import formatear_fecha, obtener_id_usuario_sesion
from io import BytesIO
from docx import Document
from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from openpyxl import Workbook
import oracledb

admin_bp = Blueprint('admin', __name__)

@admin_bp.route('/tabla_reservas')
def tabla_reservas():
    # Copiar código original
    pass

@admin_bp.route('/eliminar_reserva/<int:id_reserva>')
def eliminar_reserva(id_reserva):
    # Copiar código original
    pass

@admin_bp.route('/tabla_usuarios')
def tabla_usuarios():
    # Copiar código original
    pass

@admin_bp.route('/editar_usuario/<int:id>', methods=['GET'])
def editar_usuario(id):
    # Copiar código original
    pass

@admin_bp.route('/actualizar_usuario/<int:id>', methods=['POST'])
def actualizar_usuario(id):
    # Copiar código original
    pass

@admin_bp.route('/eliminar_usuario/<int:id>')
def eliminar_usuario(id):
    # Copiar código original
    pass

@admin_bp.route('/exportar_docx')
def exportar_docx():
    # Copiar código original
    pass

@admin_bp.route('/exportar_pdf')
def exportar_pdf():
    # Copiar código original
    pass

@admin_bp.route('/exportar_xlsx')
def exportar_xlsx():
    # Copiar código original
    pass

@admin_bp.route('/estadisticas')
def estadisticas():
    # Copiar código original
    pass
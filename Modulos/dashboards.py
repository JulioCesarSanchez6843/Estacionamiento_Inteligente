# Modulos/dashboards.py
from flask import Blueprint, render_template, session, redirect, url_for
from utils.simulation import cargar_estacionamiento

dashboards_bp = Blueprint('dashboards', __name__)

def preparar_datos_estacionamiento():
    todos_lugares = cargar_estacionamiento()
    
    # Misma lógica de división
    datos_bloque2 = todos_lugares[:72]
    datos_bloque3 = todos_lugares[72:104]
    datos_bloque1 = todos_lugares[104:116]
    
    return datos_bloque1, datos_bloque2, datos_bloque3

@dashboards_bp.route('/dashboard_invitado')
def dashboard_invitado():
    if 'rol' in session and session['rol'] == 'invitado':
        datos_bloque1, datos_bloque2, datos_bloque3 = preparar_datos_estacionamiento()
        
        return render_template(
            'dashboard_invitado.html',
            nombre=session.get('nombre', 'Invitado'),
            numero_cuenta=session.get('numero_cuenta', 'INV0000'),
            correo_institucional=session.get('correo_institucional', 'correo_no_asignado@invitado.uaemex.mx'),
            datos_bloque1=datos_bloque1,
            datos_bloque3=datos_bloque3,
            datos_bloque2=datos_bloque2
        )
    return redirect(url_for('auth.inicio'))

@dashboards_bp.route('/alumno')
def dashboard_alumno():
    if 'rol' in session and session['rol'] in ['estudiante', 'invitado', 'profesor']:
        datos_bloque1, datos_bloque2, datos_bloque3 = preparar_datos_estacionamiento()
        
        return render_template(
            'dashboard_alumno.html',
            nombre=session.get('nombre', 'Usuario'),
            datos_bloque1=datos_bloque1,
            datos_bloque2=datos_bloque2,
            datos_bloque3=datos_bloque3
        )
    return redirect(url_for('auth.inicio'))

@dashboards_bp.route('/profesor')
def dashboard_profesor():
    if 'rol' in session and session['rol'] == 'profesor':
        datos_bloque1, datos_bloque2, datos_bloque3 = preparar_datos_estacionamiento()
        
        return render_template(
            'dashboard_profesor.html',
            nombre=session.get('nombre', 'Profesor'),
            datos_bloque1=datos_bloque1,
            datos_bloque2=datos_bloque2,
            datos_bloque3=datos_bloque3
        )
    return redirect(url_for('auth.inicio'))

@dashboards_bp.route('/admin')
def dashboard_admin():
    if 'rol' in session and session['rol'] == 'administrativo':
        datos_bloque1, datos_bloque2, datos_bloque3 = preparar_datos_estacionamiento()
        
        return render_template(
            'dashboard_admin.html',
            nombre=session.get('nombre', 'Administrador'),
            datos_bloque1=datos_bloque1,
            datos_bloque2=datos_bloque2,
            datos_bloque3=datos_bloque3
        )
    return redirect(url_for('auth.inicio'))
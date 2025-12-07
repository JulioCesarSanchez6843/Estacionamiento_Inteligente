# Modulos/tarifas.py
from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from database.conexion import obtener_conexion
import oracledb

# Volvemos al nombre original 'tarifas' pero con la lógica corregida
tarifas_bp = Blueprint('tarifas', __name__)  # sin prefijo especial

@tarifas_bp.route('/tarifas')
def mostrar_tarifas():
    """
    Página pública que muestra las tarifas vigentes (solo lectura).
    Para clientes.
    """
    # Verificar si el usuario está autenticado como cliente
    if session.get('rol') not in ('regular', 'preferente', 'discapacitado'):
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        return render_template('tarifas.html', 
                              tarifas={}, 
                              nombre=session.get('nombre', 'Usuario'),
                              error="Error de conexión a BD")

    cursor = conexion.cursor()
    try:
        cursor.execute("""
            SELECT id_tarifa, tipo_vehiculo, primera_hora, horas_siguientes,
                   maximo_diario, porcentaje_descuento_tienda,
                   TO_CHAR(vigente_desde, 'DD/MM/YYYY') as vigente_desde,
                   TO_CHAR(vigente_hasta, 'DD/MM/YYYY') as vigente_hasta,
                   activo
            FROM tarifas
            WHERE activo = 'S'
            AND vigente_desde <= SYSDATE
            AND (vigente_hasta IS NULL OR vigente_hasta >= SYSDATE)
            ORDER BY tipo_vehiculo
        """)
        
        # Convertir lista a diccionario organizado por tipo_vehiculo
        tarifas_dict = {}
        for row in cursor:
            tipo_vehiculo = row[1].lower() if row[1] else 'auto'
            tarifas_dict[tipo_vehiculo] = {
                'id': row[0],
                'tipo_vehiculo': row[1],
                'primera_hora': float(row[2]) if row[2] else 0,
                'horas_siguientes': float(row[3]) if row[3] else 0,
                'maximo_diario': float(row[4]) if row[4] else 0,
                'porcentaje_descuento_tienda': float(row[5]) if row[5] else 0,
                'vigente_desde': row[6],
                'vigente_hasta': row[7],
                'activo': row[8],
            }

        # Estadísticas simples
        cursor.execute("""
            SELECT tipo_vehiculo, COUNT(*) as total
            FROM clientes
            WHERE tipo_vehiculo IS NOT NULL
            GROUP BY tipo_vehiculo
        """)
        estadisticas_vehiculos = {}
        for row in cursor:
            estadisticas_vehiculos[row[0]] = row[1]

        cursor.close()
        conexion.close()

        # Asegurar que al menos existan las claves 'auto' y 'moto' con valores por defecto
        if 'auto' not in tarifas_dict:
            tarifas_dict['auto'] = {
                'primera_hora': 25.00,
                'horas_siguientes': 20.00,
                'maximo_diario': 120.00,
                'porcentaje_descuento_tienda': 0.20  # 20%
            }
        
        if 'moto' not in tarifas_dict:
            tarifas_dict['moto'] = {
                'primera_hora': 15.00,
                'horas_siguientes': 10.00,
                'maximo_diario': 60.00,
                'porcentaje_descuento_tienda': 0.20  # 20%
            }

        # Renderiza plantilla pública 'tarifas.html' 
        return render_template(
            'tarifas.html',
            tarifas=tarifas_dict,  # Ahora es un diccionario, no una lista
            estadisticas_vehiculos=estadisticas_vehiculos,
            nombre=session.get('nombre', 'Usuario')
        )

    except Exception as e:
        # log en consola para debugging local
        print(f"[ERROR TARIFAS] {e}")
        try:
            cursor.close()
            conexion.close()
        except Exception:
            pass
        
        # En caso de error, devolver diccionario vacío con valores por defecto
        return render_template('tarifas.html',
                             tarifas={
                                 'auto': {
                                     'primera_hora': 25.00,
                                     'horas_siguientes': 20.00,
                                     'maximo_diario': 120.00,
                                     'porcentaje_descuento_tienda': 0.20
                                 },
                                 'moto': {
                                     'primera_hora': 15.00,
                                     'horas_siguientes': 10.00,
                                     'maximo_diario': 60.00,
                                     'porcentaje_descuento_tienda': 0.20
                                 }
                             },
                             nombre=session.get('nombre', 'Usuario'),
                             error=f"Error al cargar tarifas: {str(e)}")


@tarifas_bp.route('/calcular_tarifa', methods=['POST'])
def calcular_tarifa():
    """
    Endpoint API para calcular monto en base a horas y tipo de vehículo.
    entrada: JSON { tipo_vehiculo, horas, tiene_descuento_tienda }
    """
    try:
        data = request.get_json(silent=True) or {}
        tipo_vehiculo = data.get('tipo_vehiculo', 'auto')
        horas = float(data.get('horas', 1))
        tiene_descuento_tienda = bool(data.get('tiene_descuento_tienda', False))

        conexion = obtener_conexion()
        if not conexion:
            return jsonify({'success': False, 'message': 'Error de conexión.'}), 500

        cursor = conexion.cursor()
        cursor.execute("""
            SELECT primera_hora, horas_siguientes, maximo_diario, porcentaje_descuento_tienda
            FROM tarifas
            WHERE tipo_vehiculo = :tipo
            AND activo = 'S'
            AND vigente_desde <= SYSDATE
            AND (vigente_hasta IS NULL OR vigente_hasta >= SYSDATE)
            FETCH FIRST 1 ROWS ONLY
        """, {'tipo': tipo_vehiculo})

        tarifa_data = cursor.fetchone()
        if not tarifa_data:
            # Si no hay tarifa en BD, usar valores por defecto
            if tipo_vehiculo == 'auto':
                primera_hora, horas_siguientes, maximo_diario, descuento_tienda = 25.00, 20.00, 120.00, 0.20
            elif tipo_vehiculo == 'moto':
                primera_hora, horas_siguientes, maximo_diario, descuento_tienda = 15.00, 10.00, 60.00, 0.20
            else:
                primera_hora, horas_siguientes, maximo_diario, descuento_tienda = 25.00, 20.00, 120.00, 0.20
        else:
            primera_hora, horas_siguientes, maximo_diario, descuento_tienda = tarifa_data

        # cálculo
        if horas <= 1:
            monto_total = float(primera_hora or 0)
        else:
            monto_total = float(primera_hora or 0) + float(horas_siguientes or 0) * (horas - 1)

        if maximo_diario and monto_total > float(maximo_diario):
            monto_total = float(maximo_diario)

        monto_descuento = 0
        if tiene_descuento_tienda and descuento_tienda:
            monto_descuento = monto_total * float(descuento_tienda)
            monto_final = monto_total - monto_descuento
        else:
            monto_final = monto_total

        cursor.close()
        conexion.close()

        return jsonify({
            'success': True,
            'tipo_vehiculo': tipo_vehiculo,
            'horas': horas,
            'monto_total': round(monto_total, 2),
            'descuento_tienda': round(monto_descuento, 2) if monto_descuento else 0,
            'monto_final': round(monto_final, 2),
            'porcentaje_descuento': f"{float(descuento_tienda) * 100}%" if descuento_tienda else "0%"
        })

    except Exception as e:
        print(f"[ERROR CALCULO TARIFA] {e}")
        # En caso de error, usar cálculo básico
        if tipo_vehiculo == 'auto':
            monto_total = 25.00 + (max(0, horas - 1) * 20.00)
        elif tipo_vehiculo == 'moto':
            monto_total = 15.00 + (max(0, horas - 1) * 10.00)
        else:
            monto_total = 25.00 + (max(0, horas - 1) * 20.00)
        
        monto_descuento = monto_total * 0.20 if tiene_descuento_tienda else 0
        monto_final = monto_total - monto_descuento
        
        return jsonify({
            'success': True,
            'tipo_vehiculo': tipo_vehiculo,
            'horas': horas,
            'monto_total': round(monto_total, 2),
            'descuento_tienda': round(monto_descuento, 2),
            'monto_final': round(monto_final, 2),
            'porcentaje_descuento': '20%' if tiene_descuento_tienda else '0%'
        })
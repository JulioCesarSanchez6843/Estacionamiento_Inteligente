# Modulos/tarifas.py
from flask import Blueprint, render_template, request, jsonify, session
from database.conexion import obtener_conexion
import oracledb

tarifas_bp = Blueprint('tarifas', __name__, url_prefix='')  # sin prefijo especial

@tarifas_bp.route('/tarifas')
def mostrar_tarifas():
    """
    Página pública que muestra las tarifas vigentes (solo lectura).
    Las operaciones administrativas (crear/editar/eliminar) quedan en admin.py
    para evitar duplicidad de endpoints.
    """
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500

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
        tarifas = []
        for row in cursor:
            tarifas.append({
                'id': row[0],
                'tipo_vehiculo': row[1],
                'primera_hora': row[2],
                'horas_siguientes': row[3],
                'maximo_diario': row[4],
                'porcentaje_descuento_tienda': row[5],
                'vigente_desde': row[6],
                'vigente_hasta': row[7],
                'activo': row[8],
            })

        # Estadísticas simples (por ejemplo para mostrar en la página pública)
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

        # Renderiza plantilla pública 'tarifas.html' (suponiendo que exista en templates/)
        return render_template(
            'tarifas.html',
            tarifas=tarifas,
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
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500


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
            cursor.close()
            conexion.close()
            return jsonify({'success': False, 'message': 'No hay tarifa definida para este tipo de vehículo.'}), 404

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
            'monto_final': round(monto_final, 2)
        })

    except Exception as e:
        print(f"[ERROR CALCULO TARIFA] {e}")
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500

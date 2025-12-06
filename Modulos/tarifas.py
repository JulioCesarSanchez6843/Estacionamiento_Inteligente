# Modulos/tarifas.py
from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from database.conexion import obtener_conexion
import oracledb

tarifas_bp = Blueprint('tarifas', __name__)

@tarifas_bp.route('/tarifas')
def mostrar_tarifas():
    """Mostrar las tarifas actuales del centro comercial"""
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión a BD.'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Obtener tarifas vigentes
        cursor.execute("""
            SELECT tipo_vehiculo, primera_hora, horas_siguientes, 
                   maximo_diario, porcentaje_descuento_tienda
            FROM tarifas
            WHERE activo = 'S'
            AND vigente_desde <= SYSDATE
            AND (vigente_hasta IS NULL OR vigente_hasta >= SYSDATE)
            ORDER BY tipo_vehiculo
        """)
        
        # Crear diccionario con valores por defecto (actualizados a 20%)
        tarifas_dict = {
            'auto': {'primera_hora': '25.00', 'horas_siguientes': '20.00', 'maximo_diario': '120.00', 'descuento_tienda': '20'},
            'moto': {'primera_hora': '15.00', 'horas_siguientes': '10.00', 'maximo_diario': '60.00', 'descuento_tienda': '20'},
            # Camión no está en tabla tarifas, mantenemos valores por defecto con 20%
            'camion': {'primera_hora': '40.00', 'horas_siguientes': '30.00', 'maximo_diario': '200.00', 'descuento_tienda': '20'}
        }
        
        # Actualizar con valores de la base de datos
        for row in cursor:
            tipo = row[0].lower() if row[0] else ''
            if tipo in tarifas_dict:
                tarifas_dict[tipo]['primera_hora'] = f"{row[1]:.2f}" if row[1] else tarifas_dict[tipo]['primera_hora']
                tarifas_dict[tipo]['horas_siguientes'] = f"{row[2]:.2f}" if row[2] else tarifas_dict[tipo]['horas_siguientes']
                tarifas_dict[tipo]['maximo_diario'] = f"{row[3]:.2f}" if row[3] else tarifas_dict[tipo]['maximo_diario']
                if row[4]:
                    # Convertir 0.20 a 20%
                    descuento_porcentaje = row[4] * 100
                    tarifas_dict[tipo]['descuento_tienda'] = f"{descuento_porcentaje:.0f}"
        
        cursor.close()
        conexion.close()
        
        return render_template(
            'tarifas.html',
            tarifas=tarifas_dict,
            nombre=session.get('nombre', 'Usuario')
        )
        
    except Exception as e:
        print(f"[ERROR TARIFAS] {e}")
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500

# EL RESTO DEL CÓDIGO CON CORRECCIONES PARA 20%
@tarifas_bp.route('/calcular_tarifa', methods=['POST'])
def calcular_tarifa():
    """Calcular tarifa basada en tiempo y tipo de vehículo"""
    try:
        tipo_vehiculo = request.json.get('tipo_vehiculo', 'auto')
        horas = float(request.json.get('horas', 1))
        tiene_descuento_tienda = request.json.get('tiene_descuento_tienda', False)
        
        conexion = obtener_conexion()
        if not conexion:
            return jsonify({'success': False, 'message': 'Error de conexión.'}), 500
        
        cursor = conexion.cursor()
        
        # Obtener tarifa vigente para el tipo de vehículo
        cursor.execute("""
            SELECT primera_hora, horas_siguientes, maximo_diario, porcentaje_descuento_tienda
            FROM tarifas
            WHERE tipo_vehiculo = :tipo
            AND activo = 'S'
            AND vigente_desde <= SYSDATE
            AND (vigente_hasta IS NULL OR vigente_hasta >= SYSDATE)
        """, {'tipo': tipo_vehiculo})
        
        tarifa_data = cursor.fetchone()
        
        if not tarifa_data:
            # Si no hay tarifa en BD (ej: camión), usar valores por defecto con 20% descuento
            if tipo_vehiculo == 'auto':
                primera_hora, horas_siguientes, maximo_diario, descuento_tienda = 25.00, 20.00, 120.00, 0.20
            elif tipo_vehiculo == 'moto':
                primera_hora, horas_siguientes, maximo_diario, descuento_tienda = 15.00, 10.00, 60.00, 0.20
            else:  # camion o otros
                primera_hora, horas_siguientes, maximo_diario, descuento_tienda = 40.00, 30.00, 200.00, 0.20
        else:
            primera_hora, horas_siguientes, maximo_diario, descuento_tienda = tarifa_data
        
        # Calcular monto
        if horas <= 1:
            monto_total = primera_hora
        else:
            monto_total = primera_hora + (horas_siguientes * (horas - 1))
        
        # Aplicar máximo diario si existe
        if maximo_diario and monto_total > maximo_diario:
            monto_total = maximo_diario
        
        # Aplicar descuento por tienda si corresponde (20% = 0.20)
        monto_descuento = 0
        if tiene_descuento_tienda and descuento_tienda:
            monto_descuento = monto_total * descuento_tienda  # 0.20 = 20%
            monto_final = monto_total - monto_descuento
        else:
            monto_final = monto_total
        
        cursor.close()
        conexion.close()
        
        return jsonify({
            'success': True,
            'tipo_vehiculo': tipo_vehiculo,
            'horas': horas,
            'primera_hora': primera_hora,
            'horas_siguientes': horas_siguientes,
            'maximo_diario': maximo_diario,
            'monto_total': round(monto_total, 2),
            'descuento_tienda': round(monto_descuento, 2) if tiene_descuento_tienda else 0,
            'monto_final': round(monto_final, 2),
            'tiene_descuento_tienda': tiene_descuento_tienda,
            'porcentaje_descuento': descuento_tienda * 100  # Para mostrar 20% en frontend
        })
        
    except Exception as e:
        print(f"[ERROR CALCULO TARIFA] {e}")
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500

@tarifas_bp.route('/admin/tarifas')
def admin_tarifas():
    """Panel de administración de tarifas (solo administradores)"""
    if 'rol' not in session or session['rol'] != 'administrador':
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión.'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Obtener todas las tarifas (activas e inactivas)
        cursor.execute("""
            SELECT id_tarifa, tipo_vehiculo, primera_hora, horas_siguientes, 
                   maximo_diario, porcentaje_descuento_tienda, 
                   TO_CHAR(vigente_desde, 'DD/MM/YYYY HH24:MI') as vigente_desde,
                   TO_CHAR(vigente_hasta, 'DD/MM/YYYY HH24:MI') as vigente_hasta,
                   activo
            FROM tarifas
            ORDER BY vigente_desde DESC
        """)
        
        todas_tarifas = []
        for row in cursor:
            tarifa = {
                'id': row[0],
                'tipo_vehiculo': row[1],
                'primera_hora': row[2],
                'horas_siguientes': row[3],
                'maximo_diario': row[4],
                'descuento_tienda': row[5] * 100 if row[5] else 0,  # Convertir 0.20 a 20 para mostrar
                'descuento_tienda_db': row[5],  # Mantener valor original 0.20
                'vigente_desde': row[6],
                'vigente_hasta': row[7],
                'activo': row[8]
            }
            todas_tarifas.append(tarifa)
        
        cursor.close()
        conexion.close()
        
        return render_template(
            'admin_tarifas.html',
            tarifas=todas_tarifas,
            nombre=session.get('nombre', 'Administrador')
        )
        
    except Exception as e:
        print(f"[ERROR ADMIN TARIFAS] {e}")
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500

@tarifas_bp.route('/admin/actualizar_tarifa', methods=['POST'])
def actualizar_tarifa():
    """Actualizar o crear una tarifa (solo administradores)"""
    if 'rol' not in session or session['rol'] != 'administrador':
        return jsonify({'success': False, 'message': 'Acceso denegado.'}), 403
    
    try:
        data = request.json
        tarifa_id = data.get('id_tarifa')
        tipo_vehiculo = data.get('tipo_vehiculo')
        primera_hora = float(data.get('primera_hora'))
        horas_siguientes = float(data.get('horas_siguientes'))
        maximo_diario = float(data.get('maximo_diario')) if data.get('maximo_diario') else None
        
        # Convertir porcentaje de descuento a decimal (20 → 0.20)
        descuento_tienda_porcentaje = float(data.get('descuento_tienda', 20))
        descuento_tienda = descuento_tienda_porcentaje / 100.0  # Convertir a decimal
        
        conexion = obtener_conexion()
        if not conexion:
            return jsonify({'success': False, 'message': 'Error de conexión.'}), 500
        
        cursor = conexion.cursor()
        
        if tarifa_id:  # Actualizar tarifa existente
            cursor.execute("""
                UPDATE tarifas 
                SET tipo_vehiculo = :tipo,
                    primera_hora = :ph,
                    horas_siguientes = :hs,
                    maximo_diario = :max,
                    porcentaje_descuento_tienda = :desc,
                    vigente_desde = SYSDATE
                WHERE id_tarifa = :id
            """, {
                'tipo': tipo_vehiculo,
                'ph': primera_hora,
                'hs': horas_siguientes,
                'max': maximo_diario,
                'desc': descuento_tienda,  # Ya convertido a decimal (0.20)
                'id': tarifa_id
            })
        else:  # Crear nueva tarifa
            # Desactivar tarifas anteriores del mismo tipo
            cursor.execute("""
                UPDATE tarifas 
                SET activo = 'N', 
                    vigente_hasta = SYSDATE 
                WHERE tipo_vehiculo = :tipo 
                AND activo = 'S'
            """, {'tipo': tipo_vehiculo})
            
            # Insertar nueva tarifa
            cursor.execute("""
                INSERT INTO tarifas 
                (tipo_vehiculo, primera_hora, horas_siguientes, maximo_diario, 
                 porcentaje_descuento_tienda, vigente_desde, activo)
                VALUES (:tipo, :ph, :hs, :max, :desc, SYSDATE, 'S')
            """, {
                'tipo': tipo_vehiculo,
                'ph': primera_hora,
                'hs': horas_siguientes,
                'max': maximo_diario,
                'desc': descuento_tienda  # Ya convertido a decimal (0.20)
            })
        
        conexion.commit()
        cursor.close()
        conexion.close()
        
        return jsonify({
            'success': True,
            'message': 'Tarifa actualizada correctamente.'
        })
        
    except Exception as e:
        print(f"[ERROR ACTUALIZAR TARIFA] {e}")
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500

@tarifas_bp.route('/admin/tarifas_historico')
def historico_tarifas():
    """Ver histórico de cambios en tarifas"""
    if 'rol' not in session or session['rol'] != 'administrador':
        return redirect(url_for('auth.inicio'))
    
    conexion = obtener_conexion()
    if not conexion:
        return jsonify({'success': False, 'message': 'Error de conexión.'}), 500
    
    cursor = conexion.cursor()
    
    try:
        # Obtener histórico de tarifas
        cursor.execute("""
            SELECT id_tarifa, tipo_vehiculo, primera_hora, horas_siguientes, 
                   maximo_diario, porcentaje_descuento_tienda, 
                   TO_CHAR(vigente_desde, 'DD/MM/YYYY HH24:MI') as vigente_desde,
                   TO_CHAR(vigente_hasta, 'DD/MM/YYYY HH24:MI') as vigente_hasta,
                   activo,
                   (SELECT COUNT(*) FROM registros_estacionamiento 
                    WHERE tipo_vehiculo = t.tipo_vehiculo 
                    AND hora_entrada >= t.vigente_desde 
                    AND (t.vigente_hasta IS NULL OR hora_entrada <= t.vigente_hasta)) as usos
            FROM tarifas t
            ORDER BY tipo_vehiculo, vigente_desde DESC
        """)
        
        historico = []
        for row in cursor:
            descuento_db = row[5] if row[5] else 0
            item = {
                'id': row[0],
                'tipo_vehiculo': row[1],
                'primera_hora': row[2],
                'horas_siguientes': row[3],
                'maximo_diario': row[4],
                'descuento_tienda': descuento_db * 100,  # Convertir 0.20 a 20 para mostrar
                'descuento_tienda_db': descuento_db,  # Mantener 0.20
                'vigente_desde': row[6],
                'vigente_hasta': row[7],
                'activo': row[8],
                'usos': row[9] or 0
            }
            historico.append(item)
        
        cursor.close()
        conexion.close()
        
        return render_template(
            'historico_tarifas.html',
            historico=historico,
            nombre=session.get('nombre', 'Administrador')
        )
        
    except Exception as e:
        print(f"[ERROR HISTORICO TARIFAS] {e}")
        return jsonify({'success': False, 'message': f'Error: {e}'}), 500
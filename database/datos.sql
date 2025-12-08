-- SCRIPT PARA INSERTAR REGISTROS DE ESTACIONAMIENTO - CENTRO COMERCIAL
-- ========================================================
-- Este script inserta 200 registros de estacionamiento en la tabla
-- para simular actividad real del estacionamiento
-- ========================================================

-- 1. Asegurarse de que haya clientes y lugares existentes
-- Si no tienes clientes, ejecuta primero el script generar_clientes.py
-- Si no tienes lugares, ejecuta el script de creación de la base de datos

-- ========================================================
-- 2. ACTUALIZAR ESTADO DE ALGUNOS LUGARES A OCUPADO
-- ========================================================
-- Primero, marcamos algunos lugares como ocupados
UPDATE lugares_estacionamiento 
SET estado = 'ocupado'
WHERE id_lugar IN (
    SELECT id_lugar FROM (
        SELECT id_lugar FROM lugares_estacionamiento 
        WHERE estado = 'libre' 
        ORDER BY DBMS_RANDOM.VALUE
    ) WHERE ROWNUM <= 45  -- Ocupar 45 lugares aleatorios
);
COMMIT;

-- ========================================================
-- 3. INSERTAR REGISTROS ACTIVOS (VEHÍCULOS ACTUALMENTE EN EL ESTACIONAMIENTO)
-- ========================================================
-- Registros activos (sin hora de salida)
DECLARE
    v_counter NUMBER := 0;
BEGIN
    -- Insertar 45 registros activos (coincide con los lugares ocupados)
    FOR i IN 1..45 LOOP
        INSERT INTO registros_estacionamiento (
            id_cliente,
            id_lugar,
            placa_vehiculo,
            tipo_vehiculo,
            hora_entrada,
            tiempo_total_minutos,
            monto_total,
            monto_descuento,
            monto_pagar,
            metodo_pago,
            tienda_validadora,
            porcentaje_descuento_aplicado,
            observaciones,
            estado
        ) VALUES (
            -- ID Cliente aleatorio o NULL (para invitados)
            CASE 
                WHEN MOD(i, 3) = 0 THEN NULL  -- 33% invitados
                ELSE (SELECT id_cliente FROM (
                    SELECT id_cliente FROM clientes ORDER BY DBMS_RANDOM.VALUE
                ) WHERE ROWNUM = 1)
            END,
            -- Lugar aleatorio ocupado
            (SELECT id_lugar FROM (
                SELECT id_lugar FROM lugares_estacionamiento 
                WHERE estado = 'ocupado' 
                ORDER BY DBMS_RANDOM.VALUE
            ) WHERE ROWNUM = 1),
            -- Placa de vehículo
            CASE 
                WHEN MOD(i, 4) = 0 THEN 'ABC-' || LPAD(TRUNC(DBMS_RANDOM.VALUE(100, 999)), 3, '0')
                WHEN MOD(i, 4) = 1 THEN 'DEF-' || LPAD(TRUNC(DBMS_RANDOM.VALUE(100, 999)), 3, '0')
                WHEN MOD(i, 4) = 2 THEN 'GHI-' || LPAD(TRUNC(DBMS_RANDOM.VALUE(100, 999)), 3, '0')
                ELSE 'JKL-' || LPAD(TRUNC(DBMS_RANDOM.VALUE(100, 999)), 3, '0')
            END,
            -- Tipo de vehículo
            CASE 
                WHEN MOD(i, 10) < 7 THEN 'auto'      -- 70% autos
                WHEN MOD(i, 10) < 9 THEN 'moto'      -- 20% motos
                ELSE 'camion_carga'                  -- 10% camiones
            END,
            -- Hora de entrada (últimas 6 horas)
            SYSTIMESTAMP - DBMS_RANDOM.VALUE(0, 6)/24,
            -- Tiempo total (30-240 minutos)
            TRUNC(DBMS_RANDOM.VALUE(30, 240)),
            -- Monto total (según tarifa y tiempo)
            CASE 
                WHEN MOD(i, 10) < 7 THEN DBMS_RANDOM.VALUE(25, 100)  -- Autos
                WHEN MOD(i, 10) < 9 THEN DBMS_RANDOM.VALUE(15, 50)   -- Motos
                ELSE DBMS_RANDOM.VALUE(0, 0)                         -- Camiones (gratis)
            END,
            -- Descuento (30% de probabilidad)
            CASE 
                WHEN DBMS_RANDOM.VALUE < 0.3 THEN DBMS_RANDOM.VALUE(5, 20)
                ELSE 0
            END,
            -- Monto a pagar (monto total - descuento)
            CASE 
                WHEN MOD(i, 10) < 7 THEN DBMS_RANDOM.VALUE(20, 90)
                WHEN MOD(i, 10) < 9 THEN DBMS_RANDOM.VALUE(10, 40)
                ELSE 0
            END,
            -- Método de pago
            CASE 
                WHEN MOD(i, 5) = 0 THEN 'efectivo'
                WHEN MOD(i, 5) = 1 THEN 'app'
                WHEN MOD(i, 5) = 2 THEN 'exento'
                WHEN MOD(i, 5) = 3 THEN 'gratis'
                ELSE 'efectivo'
            END,
            -- Tienda validadora (40% de probabilidad)
            CASE 
                WHEN DBMS_RANDOM.VALUE < 0.4 THEN 
                    CASE MOD(i, 5)
                        WHEN 0 THEN 'Liverpool'
                        WHEN 1 THEN 'Chedraui'
                        WHEN 2 THEN 'Walmart'
                        WHEN 3 THEN 'Soriana'
                        ELSE 'Comercial Mexicana'
                    END
                ELSE NULL
            END,
            -- Porcentaje de descuento aplicado
            CASE 
                WHEN DBMS_RANDOM.VALUE < 0.3 THEN 0.20
                ELSE 0
            END,
            -- Observaciones
            CASE 
                WHEN MOD(i, 8) = 0 THEN 'Cliente frecuente'
                WHEN MOD(i, 8) = 1 THEN 'Primera visita'
                WHEN MOD(i, 8) = 2 THEN 'Con promoción'
                WHEN MOD(i, 8) = 3 THEN 'Empleado del centro'
                WHEN MOD(i, 8) = 4 THEN 'Visita a tienda'
                WHEN MOD(i, 8) = 5 THEN 'Evento especial'
                WHEN MOD(i, 8) = 6 THEN 'Proveedor autorizado'
                ELSE 'Cliente regular'
            END,
            -- Estado
            'activo'
        );
        
        v_counter := v_counter + 1;
    END LOOP;
    
    DBMS_OUTPUT.PUT_LINE('Registros activos insertados: ' || v_counter);
    COMMIT;
END;
/

-- ========================================================
-- 4. INSERTAR REGISTROS FINALIZADOS (HISTORIAL DE ÚLTIMOS 7 DÍAS)
-- ========================================================
-- Registros ya finalizados (con hora de salida)
DECLARE
    v_counter NUMBER := 0;
    v_hora_entrada TIMESTAMP;
    v_hora_salida TIMESTAMP;
    v_tiempo_minutos NUMBER;
BEGIN
    FOR i IN 1..155 LOOP  -- 155 registros finalizados + 45 activos = 200 total
        -- Generar hora de entrada (últimos 7 días)
        v_hora_entrada := SYSTIMESTAMP - DBMS_RANDOM.VALUE(1, 7);
        
        -- Generar tiempo de estancia (30-600 minutos)
        v_tiempo_minutos := TRUNC(DBMS_RANDOM.VALUE(30, 600));
        
        -- Calcular hora de salida
        v_hora_salida := v_hora_entrada + (v_tiempo_minutos / 1440);  -- 1440 minutos en un día
        
        INSERT INTO registros_estacionamiento (
            id_cliente,
            id_lugar,
            placa_vehiculo,
            tipo_vehiculo,
            hora_entrada,
            hora_salida,
            tiempo_total_minutos,
            monto_total,
            monto_descuento,
            monto_pagar,
            metodo_pago,
            tienda_validadora,
            porcentaje_descuento_aplicado,
            observaciones,
            estado
        ) VALUES (
            -- ID Cliente aleatorio o NULL
            CASE 
                WHEN MOD(i, 4) = 0 THEN NULL  -- 25% invitados
                ELSE (SELECT id_cliente FROM (
                    SELECT id_cliente FROM clientes ORDER BY DBMS_RANDOM.VALUE
                ) WHERE ROWNUM = 1)
            END,
            -- Lugar aleatorio
            (SELECT id_lugar FROM (
                SELECT id_lugar FROM lugares_estacionamiento ORDER BY DBMS_RANDOM.VALUE
            ) WHERE ROWNUM = 1),
            -- Placa de vehículo
            CASE 
                WHEN MOD(i, 6) = 0 THEN 'XYZ-' || LPAD(TRUNC(DBMS_RANDOM.VALUE(100, 999)), 3, '0')
                WHEN MOD(i, 6) = 1 THEN 'MNO-' || LPAD(TRUNC(DBMS_RANDOM.VALUE(100, 999)), 3, '0')
                WHEN MOD(i, 6) = 2 THEN 'PQR-' || LPAD(TRUNC(DBMS_RANDOM.VALUE(100, 999)), 3, '0')
                WHEN MOD(i, 6) = 3 THEN 'STU-' || LPAD(TRUNC(DBMS_RANDOM.VALUE(100, 999)), 3, '0')
                WHEN MOD(i, 6) = 4 THEN 'VWX-' || LPAD(TRUNC(DBMS_RANDOM.VALUE(100, 999)), 3, '0')
                ELSE 'YZA-' || LPAD(TRUNC(DBMS_RANDOM.VALUE(100, 999)), 3, '0')
            END,
            -- Tipo de vehículo
            CASE 
                WHEN MOD(i, 10) < 8 THEN 'auto'      -- 80% autos
                WHEN MOD(i, 10) < 9 THEN 'moto'      -- 10% motos
                ELSE 'camion_carga'                  -- 10% camiones
            END,
            -- Hora de entrada
            v_hora_entrada,
            -- Hora de salida
            v_hora_salida,
            -- Tiempo total
            v_tiempo_minutos,
            -- Monto total
            CASE 
                WHEN MOD(i, 10) < 8 THEN 
                    CASE 
                        WHEN v_tiempo_minutos <= 60 THEN DBMS_RANDOM.VALUE(25, 30)
                        ELSE DBMS_RANDOM.VALUE(30, 120)
                    END
                WHEN MOD(i, 10) < 9 THEN 
                    CASE 
                        WHEN v_tiempo_minutos <= 60 THEN DBMS_RANDOM.VALUE(15, 20)
                        ELSE DBMS_RANDOM.VALUE(20, 60)
                    END
                ELSE 0  -- Camiones gratis
            END,
            -- Descuento
            CASE 
                WHEN DBMS_RANDOM.VALUE < 0.25 THEN DBMS_RANDOM.VALUE(5, 30)
                ELSE 0
            END,
            -- Monto a pagar
            CASE 
                WHEN MOD(i, 10) < 8 THEN DBMS_RANDOM.VALUE(20, 110)
                WHEN MOD(i, 10) < 9 THEN DBMS_RANDOM.VALUE(10, 55)
                ELSE 0
            END,
            -- Método de pago
            CASE 
                WHEN MOD(i, 6) = 0 THEN 'efectivo'
                WHEN MOD(i, 6) = 1 THEN 'app'
                WHEN MOD(i, 6) = 2 THEN 'exento'
                WHEN MOD(i, 6) = 3 THEN 'gratis'
                WHEN MOD(i, 6) = 4 THEN 'efectivo'
                ELSE 'app'
            END,
            -- Tienda validadora
            CASE 
                WHEN DBMS_RANDOM.VALUE < 0.35 THEN 
                    CASE MOD(i, 7)
                        WHEN 0 THEN 'Liverpool'
                        WHEN 1 THEN 'Chedraui'
                        WHEN 2 THEN 'Walmart'
                        WHEN 3 THEN 'Soriana'
                        WHEN 4 THEN 'Sears'
                        WHEN 5 THEN 'Palacio de Hierro'
                        ELSE 'Sanborns'
                    END
                ELSE NULL
            END,
            -- Porcentaje de descuento aplicado
            CASE 
                WHEN DBMS_RANDOM.VALUE < 0.25 THEN 0.20
                WHEN DBMS_RANDOM.VALUE < 0.30 THEN 0.15
                ELSE 0
            END,
            -- Observaciones
            CASE 
                WHEN MOD(i, 12) = 0 THEN 'Compra en tienda con descuento'
                WHEN MOD(i, 12) = 1 THEN 'Cliente premium'
                WHEN MOD(i, 12) = 2 THEN 'Visita médica'
                WHEN MOD(i, 12) = 3 THEN 'Compras navideñas'
                WHEN MOD(i, 12) = 4 THEN 'Evento de fin de semana'
                WHEN MOD(i, 12) = 5 THEN 'Cliente con membresía'
                WHEN MOD(i, 12) = 6 THEN 'Promoción de apertura'
                WHEN MOD(i, 12) = 7 THEN 'Compra mayor a $500'
                WHEN MOD(i, 12) = 8 THEN 'Visita a cine'
                WHEN MOD(i, 12) = 9 THEN 'Restaurante asociado'
                WHEN MOD(i, 12) = 10 THEN 'Cliente frecuente'
                ELSE 'Visita regular'
            END,
            -- Estado
            'finalizado'
        );
        
        v_counter := v_counter + 1;
        
        -- Mostrar progreso cada 50 registros
        IF MOD(i, 50) = 0 THEN
            DBMS_OUTPUT.PUT_LINE('Registros finalizados insertados: ' || i);
        END IF;
    END LOOP;
    
    DBMS_OUTPUT.PUT_LINE('Total registros finalizados insertados: ' || v_counter);
    COMMIT;
END;
/

-- ========================================================
-- 5. ACTUALIZAR ESTADÍSTICAS Y VERIFICAR
-- ========================================================
-- Verificar cuántos registros se insertaron
DECLARE
    v_total_registros NUMBER;
    v_activos NUMBER;
    v_finalizados NUMBER;
BEGIN
    -- Contar total de registros
    SELECT COUNT(*) INTO v_total_registros FROM registros_estacionamiento;
    
    -- Contar registros activos
    SELECT COUNT(*) INTO v_activos FROM registros_estacionamiento WHERE estado = 'activo';
    
    -- Contar registros finalizados
    SELECT COUNT(*) INTO v_finalizados FROM registros_estacionamiento WHERE estado = 'finalizado';
    
    DBMS_OUTPUT.PUT_LINE('========================================');
    DBMS_OUTPUT.PUT_LINE('RESUMEN DE INSERCIÓN DE REGISTROS');
    DBMS_OUTPUT.PUT_LINE('========================================');
    DBMS_OUTPUT.PUT_LINE('Total de registros: ' || v_total_registros);
    DBMS_OUTPUT.PUT_LINE('Registros activos: ' || v_activos);
    DBMS_OUTPUT.PUT_LINE('Registros finalizados: ' || v_finalizados);
    DBMS_OUTPUT.PUT_LINE('========================================');
    
    -- Mostrar algunos lugares ocupados
    DBMS_OUTPUT.PUT_LINE('Lugares ocupados actualmente:');
    FOR rec IN (
        SELECT l.numero_lugar, l.zona, r.placa_vehiculo, r.hora_entrada
        FROM lugares_estacionamiento l
        JOIN registros_estacionamiento r ON l.id_lugar = r.id_lugar
        WHERE l.estado = 'ocupado' AND r.estado = 'activo'
        AND ROWNUM <= 10
        ORDER BY l.numero_lugar
    ) LOOP
        DBMS_OUTPUT.PUT_LINE('  ' || rec.numero_lugar || ' (' || rec.zona || 
                            ') - Placa: ' || rec.placa_vehiculo || 
                            ' - Entrada: ' || TO_CHAR(rec.hora_entrada, 'HH24:MI'));
    END LOOP;
    
END;
/

-- ========================================================
-- 6. CREAR VISTA PARA FACILITAR CONSULTAS
-- ========================================================
-- Vista para ver registros completos con información de cliente y lugar
CREATE OR REPLACE VIEW vista_registros_completos AS
SELECT 
    r.id_registro,
    r.placa_vehiculo,
    r.tipo_vehiculo,
    c.nombre AS nombre_cliente,
    c.tipo_cliente,
    c.correo_electronico,
    l.numero_lugar,
    l.zona,
    l.tipo_lugar,
    r.hora_entrada,
    r.hora_salida,
    r.tiempo_total_minutos,
    r.monto_total,
    r.monto_descuento,
    r.monto_pagar,
    r.metodo_pago,
    r.tienda_validadora,
    r.porcentaje_descuento_aplicado,
    r.observaciones,
    r.estado
FROM registros_estacionamiento r
LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
ORDER BY r.hora_entrada DESC;

COMMIT;

-- ========================================================
-- 7. PROCEDIMIENTO PARA VER REGISTROS RECIENTES
-- ========================================================
CREATE OR REPLACE PROCEDURE mostrar_registros_recientes (p_num_registros NUMBER) AS
BEGIN
    DBMS_OUTPUT.PUT_LINE('ÚLTIMOS ' || p_num_registros || ' REGISTROS:');
    DBMS_OUTPUT.PUT_LINE('ID | CLIENTE | LUGAR | PLACA | ENTRADA | SALIDA | MONTO | ESTADO');
    DBMS_OUTPUT.PUT_LINE('------------------------------------------------------------------');
    
    FOR rec IN (
        SELECT 
            r.id_registro,
            NVL(c.nombre, 'INVITADO') AS cliente,
            l.numero_lugar,
            r.placa_vehiculo,
            TO_CHAR(r.hora_entrada, 'DD/MM HH24:MI') AS entrada,
            TO_CHAR(r.hora_salida, 'DD/MM HH24:MI') AS salida,
            r.monto_pagar,
            r.estado
        FROM registros_estacionamiento r
        LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
        JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
        ORDER BY r.hora_entrada DESC
    ) LOOP
        EXIT WHEN rec.id_registro = p_num_registros;
        DBMS_OUTPUT.PUT_LINE(
            LPAD(rec.id_registro, 4) || ' | ' ||
            RPAD(rec.cliente, 15) || ' | ' ||
            RPAD(rec.numero_lugar, 8) || ' | ' ||
            RPAD(rec.placa_vehiculo, 9) || ' | ' ||
            RPAD(rec.entrada, 11) || ' | ' ||
            RPAD(NVL(rec.salida, '---'), 11) || ' | ' ||
            LPAD(TO_CHAR(rec.monto_pagar, '999.99'), 7) || ' | ' ||
            rec.estado
        );
    END LOOP;
END;
/

-- Ejecutar el procedimiento para ver los últimos 20 registros
BEGIN
    mostrar_registros_recientes(20);
END;
/

COMMIT;

-- ========================================================
-- 8. CONSULTAS ÚTILES PARA VERIFICAR
-- ========================================================
-- Mostrar estadísticas generales
SELECT 
    'ESTADÍSTICAS DEL ESTACIONAMIENTO' AS titulo,
    COUNT(*) AS total_registros,
    SUM(CASE WHEN estado = 'activo' THEN 1 ELSE 0 END) AS vehiculos_activos,
    SUM(CASE WHEN estado = 'finalizado' THEN 1 ELSE 0 END) AS historial,
    SUM(CASE WHEN id_cliente IS NULL THEN 1 ELSE 0 END) AS invitados,
    SUM(monto_pagar) AS ingresos_totales,
    ROUND(AVG(tiempo_total_minutos), 1) AS tiempo_promedio_min
FROM registros_estacionamiento;

-- Mostrar distribución por tipo de vehículo
SELECT 
    tipo_vehiculo,
    COUNT(*) AS cantidad,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM registros_estacionamiento), 1) AS porcentaje
FROM registros_estacionamiento
GROUP BY tipo_vehiculo
ORDER BY cantidad DESC;

-- Mostrar registros activos actualmente
SELECT 
    r.id_registro,
    l.numero_lugar,
    l.zona,
    r.placa_vehiculo,
    NVL(c.nombre, 'INVITADO') AS cliente,
    TO_CHAR(r.hora_entrada, 'DD/MM/YYYY HH24:MI') AS entrada,
    r.tiempo_total_minutos || ' min' AS tiempo_transcurrido,
    r.monto_pagar AS monto_estimado
FROM registros_estacionamiento r
LEFT JOIN clientes c ON r.id_cliente = c.id_cliente
JOIN lugares_estacionamiento l ON r.id_lugar = l.id_lugar
WHERE r.estado = 'activo'
ORDER BY r.hora_entrada;

COMMIT;

-- ========================================================
-- FIN DEL SCRIPT
-- ========================================================
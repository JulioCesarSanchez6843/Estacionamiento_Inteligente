# utils/config.py
# Configuración para Centro Comercial "Plaza Mayor"

class Config:
    # Seguridad
    SECRET_KEY = 'clave_super_secreta_centro_comercial'
    
    # Email - CREDENCIALES PARA CENTRO COMERCIAL
    EMAIL_USER = "centrocomercial.plazamayor@gmail.com"  # Cambiar si es necesario
    EMAIL_PASS = "tksbhellvgrhvkjn"  # Contraseña de aplicación de Google
    SMTP_SERVER = "smtp.gmail.com"
    SMTP_PORT = 587
    
    # Tokens y tiempos
    TOKEN_EXPIRATION_SECONDS = 1800  # 30 minutos para invitados
    RESERVATION_MINUTES = 5          # 5 minutos para reservas en centro comercial
    
    # Configuración de estacionamiento
    HORARIO_APERTURA = "08:00"       # Apertura del centro comercial
    HORARIO_CIERRE = "22:00"         # Cierre del centro comercial
    MAXIMO_HORAS_DIARIAS = 12        # Máximo horas de estacionamiento por día
    
    # Tarifas por defecto (si no hay en BD)
    TARIFA_AUTO_PRIMERA_HORA = 25.00
    TARIFA_AUTO_HORAS_SIGUIENTES = 20.00
    TARIFA_MOTO_PRIMERA_HORA = 15.00
    TARIFA_MOTO_HORAS_SIGUIENTES = 10.00
    DESCUENTO_TIENDA = 0.50          # 50% descuento con validación de tienda
    
    # Simulación (si se usa)
    SIMULATION_ENABLED = False       # Desactivar simulación para producción
    SIMULATION_MIN_ACTIVE = 10
    SIMULATION_MAX_ACTIVE = 40
    SIMULATION_MIN_SECONDS = 300     # 5 minutos mínimo
    SIMULATION_MAX_SECONDS = 7200    # 2 horas máximo

# Variable global para simulación (se inicializa en simulation.py)
SIMULATION_STATE = {}
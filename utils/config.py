# utils/config.py
# SIN .env - Credenciales directas como en tu código original

class Config:
    # Seguridad - MISMA QUE EN TU CÓDIGO ORIGINAL
    SECRET_KEY = 'clave_super_secreta'
    
    # Email - CREDENCIALES DIRECTAS IGUALES A TU CÓDIGO ORIGINAL
    EMAIL_USER = "estacionamiento.fiuaemex@gmail.com"
    EMAIL_PASS = "tksbhellvgrhvkjn"  # Tu contraseña de aplicación de Google
    SMTP_SERVER = "smtp.gmail.com"
    SMTP_PORT = 587
    
    # Tokens
    TOKEN_EXPIRATION_SECONDS = 1800  # 30 minutos
    RESERVATION_MINUTES = 1          # Tiempo de reserva (1 minuto como en tu código original)
    
    # Simulación
    SIMULATION_MIN_ACTIVE = 20
    SIMULATION_MAX_ACTIVE = 70
    SIMULATION_MIN_SECONDS = 30
    SIMULATION_MAX_SECONDS = 180

# Variable global para simulación (se inicializa en simulation.py)
SIMULATION_STATE = {}
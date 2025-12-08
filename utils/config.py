# utils/config.py

class Config:
    SECRET_KEY = 'clave_super_secreta_centro_comercial'
    
    # Email - CREDENCIALES PARA CENTRO COMERCIAL
    EMAIL_USER = "estacionamiento.fiuaemex@gmail.com"  
    EMAIL_PASS = "tksbhellvgrhvkjn"  # Contraseña de aplicación de Google
    SMTP_SERVER = "smtp.gmail.com"
    SMTP_PORT = 587
    
    # Tokens y tiempos
    TOKEN_EXPIRATION_SECONDS = 1800  # 30 minutos para invitados
    RESERVATION_MINUTES = 5          # 5 minutos para reservas en centro comercial
    
    # Configuración de estacionamiento
    HORARIO_APERTURA = "08:00"       
    HORARIO_CIERRE = "22:00"         
    MAXIMO_HORAS_DIARIAS = 12        
    
    TARIFA_AUTO_PRIMERA_HORA = 25.00
    TARIFA_AUTO_HORAS_SIGUIENTES = 20.00
    TARIFA_MOTO_PRIMERA_HORA = 15.00
    TARIFA_MOTO_HORAS_SIGUIENTES = 10.00
    DESCUENTO_TIENDA = 0.50        
    
    SIMULATION_ENABLED = False       
    SIMULATION_MAX_ACTIVE = 40
    SIMULATION_MIN_SECONDS = 300     
    SIMULATION_MAX_SECONDS = 7200    

SIMULATION_STATE = {}
# utils/email_utils.py
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from itsdangerous import URLSafeTimedSerializer
from flask import current_app, url_for
from .config import Config

def get_serializer():
    return URLSafeTimedSerializer(Config.SECRET_KEY)

def enviar_correo_cliente(destinatario, nombre_cliente, tipo_correo, datos=None):
    """Enviar correos a clientes del centro comercial"""
    try:
        print(f"=== ENVÍO CORREO CENTRO COMERCIAL ===")
        print(f"De: {Config.EMAIL_USER}")
        print(f"Para: {destinatario}")
        print(f"Tipo: {tipo_correo}")
        
        msg = MIMEMultipart()
        msg['From'] = Config.EMAIL_USER
        msg['To'] = destinatario
        
        if tipo_correo == 'registro':
            msg['Subject'] = f"Bienvenido a Plaza Mayor - Registro Exitoso"
            cuerpo = f"""
            Estimado/a {nombre_cliente},

            ¡Bienvenido/a al sistema de estacionamiento del Centro Comercial Plaza Mayor!

            Tu registro ha sido exitoso. Ahora puedes:
            1. Reservar lugares de estacionamiento desde nuestra app
            2. Obtener descuentos del 50% al validar tu compra en nuestras tiendas
            3. Acceder a lugares preferentes según tu tipo de cliente

            Tus datos de acceso:
            - Correo: {destinatario}
            - Tipo de cliente: {datos.get('tipo_cliente', 'Regular')}
            - Vehículo: {datos.get('tipo_vehiculo', 'Auto')}
            - Placa: {datos.get('placa_vehiculo', 'No registrada')}

            Horarios del estacionamiento:
            - Apertura: {Config.HORARIO_APERTURA}
            - Cierre: {Config.HORARIO_CIERRE}

            Para cualquier duda, contáctanos en nuestro centro de atención.

            Atentamente,
            Centro Comercial Plaza Mayor
            """
        
        elif tipo_correo == 'reserva':
            msg['Subject'] = f"Reserva Confirmada - Plaza Mayor"
            cuerpo = f"""
            Estimado/a {nombre_cliente},

            Tu reserva de estacionamiento ha sido confirmada.

            Detalles de la reserva:
            - Lugar: {datos.get('numero_lugar', 'N/A')}
            - Zona: {datos.get('zona', 'N/A')}
            - Tipo: {datos.get('tipo_lugar', 'General')}
            - Tarifa: ${datos.get('tarifa_hora', 0):.2f} por hora
            - Tiempo de reserva: {Config.RESERVATION_MINUTES} minutos

            IMPORTANTE:
            - Tienes {Config.RESERVATION_MINUTES} minutos para ocupar tu lugar
            - Al llegar, marca tu lugar como ocupado en la app
            - No olvides validar tu compra para obtener 50% de descuento

            Atentamente,
            Centro Comercial Plaza Mayor
            """
        
        elif tipo_correo == 'recibo':
            msg['Subject'] = f"Recibo de Estacionamiento - Plaza Mayor"
            cuerpo = f"""
            Estimado/a {nombre_cliente},

            Adjuntamos el recibo de tu estacionamiento.

            Detalles del servicio:
            - Fecha: {datos.get('fecha', 'N/A')}
            - Lugar: {datos.get('numero_lugar', 'N/A')}
            - Tiempo total: {datos.get('tiempo_total', 0)} minutos
            - Tarifa base: ${datos.get('monto_total', 0):.2f}
            - Descuento tienda: ${datos.get('descuento', 0):.2f}
            - TOTAL A PAGAR: ${datos.get('total', 0):.2f}
            - Método de pago: {datos.get('metodo_pago', 'N/A')}

            ¡Gracias por visitarnos!

            Atentamente,
            Centro Comercial Plaza Mayor
            """
        
        else:  # correo genérico
            msg['Subject'] = f"Centro Comercial Plaza Mayor - Comunicación"
            cuerpo = datos.get('mensaje', 'Sin mensaje')
        
        msg.attach(MIMEText(cuerpo, 'plain'))

        # Envío del correo
        server = smtplib.SMTP(Config.SMTP_SERVER, Config.SMTP_PORT)
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(Config.EMAIL_USER, Config.EMAIL_PASS)
        server.sendmail(Config.EMAIL_USER, destinatario, msg.as_string())
        server.quit()
        
        print(f"Correo enviado exitosamente a {destinatario}")
        return True
        
    except smtplib.SMTPAuthenticationError as e:
        print(f"ERROR EMAIL: Autenticación fallida - {e}")
        return False
    except smtplib.SMTPException as e:
        print(f"ERROR EMAIL: Error SMTP - {e}")
        return False
    except Exception as e:
        print(f"ERROR EMAIL: Error inesperado - {type(e).__name__}: {str(e)}")
        return False

def enviar_correo_invitado(destinatario, nombre_invitado, token_link):
    """Enviar enlace de acceso a invitados"""
    try:
        print(f"=== ENVÍO CORREO INVITADO ===")
        
        msg = MIMEMultipart()
        msg['From'] = Config.EMAIL_USER
        msg['To'] = destinatario
        msg['Subject'] = "Acceso Temporal - Centro Comercial Plaza Mayor"
        
        cuerpo = f"""
        Hola {nombre_invitado},

        Has solicitado acceso temporal al sistema de estacionamiento de Plaza Mayor.

        Haz clic en el siguiente enlace para ingresar:
        {token_link}

        Este enlace te permitirá:
        - Ver lugares disponibles
        - Reservar un lugar por {Config.RESERVATION_MINUTES} minutos
        - Consultar tarifas y horarios

        IMPORTANTE: 
        - El enlace es válido por {int(Config.TOKEN_EXPIRATION_SECONDS / 60)} minutos
        - Es de un solo uso
        - No se requiere registro previo

        Si no solicitaste este acceso, ignora este mensaje.

        Atentamente,
        Centro Comercial Plaza Mayor
        """
        
        msg.attach(MIMEText(cuerpo, 'plain'))

        server = smtplib.SMTP(Config.SMTP_SERVER, Config.SMTP_PORT)
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(Config.EMAIL_USER, Config.EMAIL_PASS)
        server.sendmail(Config.EMAIL_USER, destinatario, msg.as_string())
        server.quit()
        
        print(f"Correo de invitado enviado a {destinatario}")
        return True
        
    except Exception as e:
        print(f"ERROR correo invitado: {type(e).__name__}: {str(e)}")
        return False
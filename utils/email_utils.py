# utils/email_utils.py
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from itsdangerous import URLSafeTimedSerializer
from flask import current_app, url_for
from .config import Config

def get_serializer():
    return URLSafeTimedSerializer(Config.SECRET_KEY)

def enviar_link_invitado(destinatario, nombre_invitado, token_link):
    try:
        print(f"=== DEBUG EMAIL ===")
        print(f"De: {Config.EMAIL_USER}")
        print(f"Para: {destinatario}")
        print(f"Contraseña configurada: {'SÍ (longitud: ' + str(len(Config.EMAIL_PASS)) + ')' if Config.EMAIL_PASS else 'NO'}")
        print(f"Servidor SMTP: {Config.SMTP_SERVER}:{Config.SMTP_PORT}")
        print(f"Enlace a enviar: {token_link}")
        
        msg = MIMEMultipart()
        msg['From'] = Config.EMAIL_USER
        msg['To'] = destinatario
        msg['Subject'] = "Acceso temporal a dashboard de Estacionamiento FI UAEMex."
        
        cuerpo = f"""
        Hola {nombre_invitado},

        Has solicitado un enlace de acceso temporal al dashboard de invitados del estacionamiento.

        Haz clic en el siguiente enlace para ingresar:
        {token_link}

        IMPORTANTE: Este enlace es válido por {int(Config.TOKEN_EXPIRATION_SECONDS / 60)} minutos y tiene un solo uso. 
        No es necesario registrarse en el sitio web.

        Atentamente,
        Sistema de Estacionamiento FI UAEMex.
        """
        msg.attach(MIMEText(cuerpo, 'plain'))

        # Debug detallado del envío
        print("DEBUG EMAIL: Conectando al servidor SMTP...")
        server = smtplib.SMTP(Config.SMTP_SERVER, Config.SMTP_PORT)
        server.ehlo()
        print("DEBUG EMAIL: Iniciando STARTTLS...")
        server.starttls()
        server.ehlo()
        print("DEBUG EMAIL: Autenticando...")
        server.login(Config.EMAIL_USER, Config.EMAIL_PASS)
        print("DEBUG EMAIL: Enviando correo...")
        server.sendmail(Config.EMAIL_USER, destinatario, msg.as_string())
        server.quit()
        print("DEBUG EMAIL: Correo enviado exitosamente!")
        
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
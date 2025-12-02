# ===============================================================
# Proyecto - Proyecto Integral de Comunicación de Datos.
# Sistema de estacionamiento (FI - UAEMex).
# Alumnos: Kevin González Gutiérrez y Julio César Sánchez Méndez.
# Fecha: 09/12/25.
# ===============================================================

Este proyecto implementa una plataforma web para la gestión y monitoreo en tiempo real de los espacios de estacionamiento de la Facultad de Ingeniería de la UAEMex, utilizando el framework Flask y la base de datos Oracle.

# Tecnología y arquitectura.

| Componente | Descripción | Herramienta |
| Backend | Lógica de la aplicación y API REST para el estacionamiento. | Python 3.11.9, Flask |
| Base de Datos | Almacenamiento persistente de usuarios, lugares y registros. | Oracle Database (oracledb) |
| Seguridad | Hashing de contraseñas de usuarios fijos. | Werkzeug (scrypt) |
| UX/Frontend | Mapeo interactivo de los 116 lugares. | HTML5, CSS3, JavaScript/jQuery |
| Reportes | Generación de reportes administrativos. | openpyxl, reportlab, python-docx |

# Características clave.

* Autenticación segura por roles (invitado, alumno, profesor y administrador).
* Acceso de invitados por token: acceso temporal generado y enviado por correo electrónico (itsdangerous).
* Sistema de Reserva temporal (quick reserve): Permite a los usuarios reservar un espacio por 1 minuto, antes de que expire y se libere.
* Monitoreo en tiempo real: Visualización dinámica del estado de los 116 espacios (libre, ocupado y reservado).
* Herramientas administrativas: Módulo de gestión (CRUD) de usuarios y paneles de estadísticas (ocupación, flujo de usuarios y tiempo promedio de uso).
* Exportación de datos: Capacidad para generar reportes de usuarios en docx, pdf y xlsx.

# Requisitos del sistema.

* Python 3.11.9.
* Oracle Database (XE recomendado).
* Módulos de Python: Se requiere instalar las dependencias listadas en requerimientos.txt.

# Configuración e instalación.

1.- Instalación: Instale las dependencias python listadas en su archivo requerimientos.txt.
2.- Base de datos (Estructura): Ejecute el script SQL `estacionamiento.sql` en su servidor Oracle para crear las tablas (usuarios, lugares_estacionamiento, reservas).
3.. Población de datos: Ejecute el script de poblamiento para crear la lista de usuarios y hashear sus contraseñas: python poblar_usuarios.py.
4.- Variables de entorno: Cree un archivo `.env` en la carpeta raíz del proyecto y configure las credenciales sensibles:
    env
    # Credenciales de conexión a la BD.
    DB_USER=system 
    DB_PASSWORD=system 
    DB_DSN=localhost:1521/XE 

    # Credenciales para el envío de correos (acceso de invitados)
    EMAIL_USER="estacionamiento.fiuaemex@gmail.com"
    # NOTA: EMAIL_PASS debe ser una contraseña de aplicación de gmail.
    EMAIL_PASS="tksbhellvgrhvkjn"

5.- Ejecución: Ejecute la aplicación principal: python app.py.
    Acceda a la aplicación a través de la dirección que muestre Flask (usualmente http://127.0.0.1:5000/).

# Credenciales de prueba.

| Rol | Usuario (Cuenta o Correo) | Contraseña |
| Invitado | (Ir a la ruta /registro_invitado y usar cualquier correo personal, el acceso es por token temporal.) | N/A |
| Estudiante | 2121162 o kgonzalezg024@alumno.uaemex.mx | @Kevzakevinas7 |
| Administrador | 1616278 o cgonzalezd074@administrativo.uaemex.mx | celso123 |
| Profesor | PROF0001 o ahernandeza@profesor.uaemex.mx | PROF001 |
# ===============================================================
# Proyecto - Proyecto Integral de Comunicación de Datos.
# Sistema de estacionamiento (FI - UAEMex).
# Alumnos: Kevin González Gutiérrez y Julio César Sánchez Méndez.
# Fecha: 09/12/25.
# ===============================================================

import oracledb
from werkzeug.security import generate_password_hash
from database.conexion import obtener_conexion
from datetime import datetime, timedelta
import random

usuarios_data = [

    # ALUMNOS.
    {'cuenta': '2121163', 'nombre': 'Sofía Pérez López', 'correo': 'sperz001@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121164', 'nombre': 'Juan Martínez Silva', 'correo': 'jmartinezs002@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121165', 'nombre': 'María Flores García', 'correo': 'mfloresg003@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121166', 'nombre': 'Carlos Ruiz Hernández', 'correo': 'cruizh004@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121167', 'nombre': 'Ana López Torres', 'correo': 'alopezt005@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121168', 'nombre': 'David Gómez Vargas', 'correo': 'dgomezv006@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121169', 'nombre': 'Elena Castro Díaz', 'correo': 'ecastrod007@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121170', 'nombre': 'Fernando Herrera Reyes', 'correo': 'fherrerar008@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121171', 'nombre': 'Laura Morales Jiménez', 'correo': 'lmoralesj009@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121172', 'nombre': 'José Sánchez Mendoza', 'correo': 'jsanchezm010@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121173', 'nombre': 'Gabriela Rivera Solís', 'correo': 'griveras011@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121174', 'nombre': 'Héctor Ramírez Cruz', 'correo': 'hramirezc012@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121175', 'nombre': 'Isabel Vázquez Rivas', 'correo': 'ivazquezr013@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121176', 'nombre': 'Luis Peña Gallardo', 'correo': 'lpenag014@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121177', 'nombre': 'Mónica Salas Chávez', 'correo': 'msalasc015@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121178', 'nombre': 'Ricardo Vidal Montes', 'correo': 'rvidalm016@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121179', 'nombre': 'Verónica Navarro Soto', 'correo': 'vnavarros017@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121180', 'nombre': 'Andrés Bravo Ríos', 'correo': 'abravor018@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121181', 'nombre': 'Beatriz Torres Luna', 'correo': 'btorresl019@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121182', 'nombre': 'Daniel Rojas Medina', 'correo': 'drojasm020@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121183', 'nombre': 'Fabiola Ortiz Prado', 'correo': 'fortizp021@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121184', 'nombre': 'Guillermo Gil Soto', 'correo': 'ggils022@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121185', 'nombre': 'Javier Ramos Ávila', 'correo': 'jramosa023@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121186', 'nombre': 'Karen Silva Cruz', 'correo': 'ksilvac024@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121187', 'nombre': 'Miguel Ángeles Pérez', 'correo': 'mangelesp025@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121188', 'nombre': 'Natalia Soto Díaz', 'correo': 'nsotod026@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121189', 'nombre': 'Omar Paz Ríos', 'correo': 'opazr027@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121190', 'nombre': 'Paola Vega Flores', 'correo': 'pvegaf028@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121191', 'nombre': 'Quetzal Gómez Luna', 'correo': 'qgomezl029@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121192', 'nombre': 'Raúl Solís Mena', 'correo': 'rsolism030@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121193', 'nombre': 'Susana Tovar Rojas', 'correo': 'stovarr031@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121194', 'nombre': 'Tomás Uribe Vega', 'correo': 'turibev032@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121195', 'nombre': 'Úrsula Valdés Soto', 'correo': 'uvaldss033@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121196', 'nombre': 'Vicente Wong Tovar', 'correo': 'vwongt034@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121197', 'nombre': 'Wendy Xico Ramos', 'correo': 'wxicor035@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121198', 'nombre': 'Xavier Yáñez Cruz', 'correo': 'xyanezc036@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121199', 'nombre': 'Yadira Zárate Gil', 'correo': 'yzarateg037@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121200', 'nombre': 'Zoe Acosta Paz', 'correo': 'zacostap038@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121201', 'nombre': 'Alan Beltrán Mena', 'correo': 'abeltranm039@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121202', 'nombre': 'Brenda Corona Ríos', 'correo': 'bcoronar040@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121203', 'nombre': 'César Durán Ortiz', 'correo': 'cdurano041@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121204', 'nombre': 'Diana Espinosa Vega', 'correo': 'despinosav042@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121205', 'nombre': 'Emilio Franco Luna', 'correo': 'efrancol043@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121206', 'nombre': 'Fátima Gálvez Salas', 'correo': 'fgalvezs044@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121207', 'nombre': 'Germán Huertas Soto', 'correo': 'ghuertass045@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121208', 'nombre': 'Iliana Ibarra Torres', 'correo': 'iibarrat046@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121209', 'nombre': 'Julián Juárez Paz', 'correo': 'jjuarezp047@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121210', 'nombre': 'Kimberly Leyva Cruz', 'correo': 'kleyvac048@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121211', 'nombre': 'Leonardo Montes Gil', 'correo': 'lmontesg049@alumno.uaemex.mx', 'tipo': 'estudiante'},
    {'cuenta': '2121212', 'nombre': 'Melissa Núñez Mena', 'correo': 'mnunezm050@alumno.uaemex.mx', 'tipo': 'estudiante'},

    # ADMINISTRATIVOS.
    {'cuenta': '1616279', 'nombre': 'Arturo Salas Jiménez', 'correo': 'asalaj001@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616280', 'nombre': 'Bertha Ortiz Cruz', 'correo': 'bortizc002@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616281', 'nombre': 'Camilo Rivas Sosa', 'correo': 'crivass003@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616282', 'nombre': 'Diana Torres Mena', 'correo': 'dtorresm004@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616283', 'nombre': 'Ernesto Vega Prado', 'correo': 'evegav005@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616284', 'nombre': 'Fátima Castro Luna', 'correo': 'fcastrol006@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616285', 'nombre': 'Gerardo Paz Ríos', 'correo': 'gpazr007@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616286', 'nombre': 'Hilda Soto Díaz', 'correo': 'hsotod008@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616287', 'nombre': 'Iván Rojas Gil', 'correo': 'irojasg009@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616288', 'nombre': 'Julia Montes Salas', 'correo': 'jmontess010@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616289', 'nombre': 'Kevin Ávalos Pérez', 'correo': 'kavalosp011@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616290', 'nombre': 'Lilia Bravo Hernández', 'correo': 'lbravoh012@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616291', 'nombre': 'Marco Durán Reyes', 'correo': 'mduranr013@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616292', 'nombre': 'Norma Flores Chávez', 'correo': 'nfloresc014@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616293', 'nombre': 'Óscar Guerra Vargas', 'correo': 'oguerrav015@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616294', 'nombre': 'Patricia Herrera Solís', 'correo': 'pherreas016@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616295', 'nombre': 'Quirino Ibarra Cruz', 'correo': 'qibarrac017@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616296', 'nombre': 'Rosa Jiménez Ávila', 'correo': 'rjimeneza018@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616297', 'nombre': 'Sergio López Prado', 'correo': 'slopezp019@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616298', 'nombre': 'Tania Morales Rivas', 'correo': 'tmoralesr020@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616299', 'nombre': 'Uriel Nava Montes', 'correo': 'unavam021@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616300', 'nombre': 'Viviana Núñez Gil', 'correo': 'vnunnezg022@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616301', 'nombre': 'Walter Ortiz Solís', 'correo': 'wortizs023@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616302', 'nombre': 'Ximena Pérez Díaz', 'correo': 'xperzd024@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616303', 'nombre': 'Yolanda Quintero Luna', 'correo': 'yquinterol025@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616304', 'nombre': 'Zacarías Robles Cruz', 'correo': 'zroblesc026@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616305', 'nombre': 'Alma Solís Vega', 'correo': 'asolisv027@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616306', 'nombre': 'Benito Tovar Ramos', 'correo': 'btovarr028@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616307', 'nombre': 'Cecilia Uribe Gil', 'correo': 'curibeg029@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616308', 'nombre': 'Diego Valdés Mesa', 'correo': 'dvaldesm030@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616309', 'nombre': 'Erika Wong Soto', 'correo': 'ewongs031@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616310', 'nombre': 'Felipe Xico Cruz', 'correo': 'fxicoc032@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616311', 'nombre': 'Gloria Yáñez Paz', 'correo': 'gyanezp033@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616312', 'nombre': 'Hugo Zárate Ríos', 'correo': 'hzater034@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616313', 'nombre': 'Irma Ávila Gómez', 'correo': 'iavilag035@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616314', 'nombre': 'Javier Baca López', 'correo': 'jbacal036@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616315', 'nombre': 'Karla Cano Flores', 'correo': 'kcanof037@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616316', 'nombre': 'Leo Díaz Pérez', 'correo': 'ldiazp038@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616317', 'nombre': 'Margarita Franco Soto', 'correo': 'mfrancos039@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616318', 'nombre': 'Néstor Galindo Mena', 'correo': 'ngalindom040@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616319', 'nombre': 'Olivia Huerta Rivas', 'correo': 'ohuertar041@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616320', 'nombre': 'Pedro Ibarra Luna', 'correo': 'pibarral042@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616321', 'nombre': 'Regina Juárez Paz', 'correo': 'rjuarezp043@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616322', 'nombre': 'Saúl Leyva Torres', 'correo': 'sleyvat044@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616323', 'nombre': 'Teresa Montes Vega', 'correo': 'tmontesv045@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616324', 'nombre': 'Víctor Núñez Cruz', 'correo': 'vnunezc046@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616325', 'nombre': 'Yazmín Ortiz Ávila', 'correo': 'yortiza047@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616326', 'nombre': 'Adrián Peña Gil', 'correo': 'apenag048@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616327', 'nombre': 'Brenda Quintero Salas', 'correo': 'bquinters049@administrativo.uaemex.mx', 'tipo': 'administrativo'},
    {'cuenta': '1616328', 'nombre': 'César Ramos Díaz', 'correo': 'cramosd050@administrativo.uaemex.mx', 'tipo': 'administrativo'},

    # PROFESORES.
    {'cuenta': 'PROF001', 'nombre': 'Alejandro Hernandez Arriaga', 'correo': 'ahernandeza@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF002', 'nombre': 'Miguel Angel Lopez Perez', 'correo': 'mlopezp@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF003', 'nombre': 'Hector Alejandro Montes Venegas', 'correo': 'hmontesv@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF004', 'nombre': 'Juan Carlos Escobar Gonzalez', 'correo': 'jescobarg@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF005', 'nombre': 'Hugo Hiram Michel Rodriguez', 'correo': 'hmichelr@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF006', 'nombre': 'Maria Manuela Camacho Marino', 'correo': 'mcachmom@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF007', 'nombre': 'Beatriz Orozco Garduño', 'correo': 'borozcog@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF008', 'nombre': 'Dolores Monica Aviles Zuñiga', 'correo': 'davilesz@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF009', 'nombre': 'Diana Lorena Rubio Toledo', 'correo': 'drubiot@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF010', 'nombre': 'Marco Antonio Ramos Corchado', 'correo': 'mramosc@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF011', 'nombre': 'Victor Manuel Montaño Serrano', 'correo': 'vmontanos@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF012', 'nombre': 'Pablo Salas Castillo', 'correo': 'psalasc@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF013', 'nombre': 'Omar Diazgonzalez Boyer', 'correo': 'odiazg@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF014', 'nombre': 'Carol Leyva Pelaez', 'correo': 'cleyvap@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF015', 'nombre': 'Cintia Gonzalez Mireles', 'correo': 'cgonzalezm@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF016', 'nombre': 'Mauricio Salinas Nava', 'correo': 'msalinasn@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF017', 'nombre': 'Ivan Francisco Valencia', 'correo': 'ivalenciaf@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF018', 'nombre': 'Fernando Rebollar Castelan', 'correo': 'frebollarc@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF019', 'nombre': 'Jose Antonio Hernandez Servin', 'correo': 'jhernandezs@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF020', 'nombre': 'Jaime Garcia Garcia', 'correo': 'jgarciag@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF021', 'nombre': 'Juan Carlos Matadamas Gomez', 'correo': 'jmatadama@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF022', 'nombre': 'Juan Lebario Menchaca', 'correo': 'jlebariom@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF023', 'nombre': 'Hector Torres Aguilar', 'correo': 'htorresa@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF024', 'nombre': 'Marco Antonio Lopez Medina', 'correo': 'mlopezm@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF025', 'nombre': 'Everardo Granados Flores', 'correo': 'egranadosf@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF026', 'nombre': 'Benjamin Perez Clavel', 'correo': 'bperezc@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF027', 'nombre': 'Oscar Eduardo Cuellar Ordaz', 'correo': 'ocuellaro@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF028', 'nombre': 'Natalia Cecilia Munguia Cedillo', 'correo': 'nmunguiac@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF029', 'nombre': 'Leticia Farfan Becerril', 'correo': 'lfarfanb@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF030', 'nombre': 'Gonzalo Valdovinos Chacon', 'correo': 'gvaldovinos@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF031', 'nombre': 'Victor Sarabia Ortiz', 'correo': 'vsarabiao@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF032', 'nombre': 'Monica Marina Mondragon Ixtlahuac', 'correo': 'mmondragoni@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF033', 'nombre': 'Rosenda Ivett Vilchis Torres', 'correo': 'rvilchist@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF034', 'nombre': 'Jose Francisco Mejia Carbajal', 'correo': 'jmejiac@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF035', 'nombre': 'Hemelina Tovar Soto', 'correo': 'htovars@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF036', 'nombre': 'Leticia Perla Rodriguez Martinez', 'correo': 'lrodriguezm@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF037', 'nombre': 'Juan Carlos Baca Belmontes', 'correo': 'jbacab@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF038', 'nombre': 'Alberta Blanquel Miranda', 'correo': 'ablanquelm@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF039', 'nombre': 'Lourdes Loza Hernandez', 'correo': 'llozah@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF040', 'nombre': 'Samuel Rosales Becerril', 'correo': 'srosalesb@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF041', 'nombre': 'Silvia Edith Albarran Trujillo', 'correo': 'salbarrant@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF042', 'nombre': 'Araceli Ibarra Zimbron', 'correo': 'aibarrac@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF043', 'nombre': 'Francisco Ignacio Chavez Castañeda', 'correo': 'fchavezc@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF044', 'nombre': 'Julio Cesar Sarandingua Quintero', 'correo': 'jsarandingu@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF045', 'nombre': 'Ricardo Daniel Gonzalez Gomez', 'correo': 'rgonzalezg@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF046', 'nombre': 'Vianney Muñoz Jimenez', 'correo': 'vmunozj@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF047', 'nombre': 'Luis Enrique Ledezma Fuentes', 'correo': 'lledezmaf@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF048', 'nombre': 'Marcelo Romero Huertas', 'correo': 'mromeroh@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF049', 'nombre': 'Jose Antonio Alvarez Lobato', 'correo': 'jalvarezl@profesor.uaemex.mx', 'tipo': 'profesor'},
    {'cuenta': 'PROF050', 'nombre': 'Marcela Margarita Vargas Peña', 'correo': 'mvargasp@profesor.uaemex.mx', 'tipo': 'profesor'},
]

def cargar_usuarios_iniciales():
    """
    Hashea la contraseña de prueba y la inserta junto con los datos de usuario.
    """
    print("Iniciando carga de usuarios iniciales...")
    conexion = None

    try:
        conexion = obtener_conexion()
        if not conexion:
            print("Error: No se pudo establecer la conexión a la base de datos.")
            return

        cursor = conexion.cursor()

        # --- Configuración de fecha aleatoria ---
        FECHA_INICIO = datetime(2025, 10, 1)
        FECHA_FIN = datetime.now()
        DELTA = FECHA_FIN - FECHA_INICIO
        DIAS_TOTALES = DELTA.days
        # ----------------------------------------

        for user in usuarios_data:
            password_plano = user['cuenta']
            hashed_password = generate_password_hash(password_plano)

            dias_aleatorios = random.randint(0, DIAS_TOTALES)
            horas_aleatorias = random.randint(0, 23)
            minutos_aleatorios = random.randint(0, 59)
            segundos_aleatorios = random.randint(0, 59)

            fecha_registro_aleatoria = FECHA_INICIO + timedelta(
                days=dias_aleatorios,
                hours=horas_aleatorias,
                minutes=minutos_aleatorios,
                seconds=segundos_aleatorios
            )

            cursor.execute("""
                INSERT INTO usuarios 
                (numero_cuenta, nombre, correo_institucional, contrasena, tipo_usuario, fecha_registro)
                VALUES (:cuenta, :nombre, :correo, :contrasena, :rol, :fecha_registro)
            """, {
                'cuenta': user['cuenta'],
                'nombre': user['nombre'],
                'correo': user['correo'],
                'contrasena': hashed_password,
                'rol': user['tipo'],
                'fecha_registro': fecha_registro_aleatoria
            })

            print(
                f"Usuario insertado: {user['cuenta']} - {user['nombre']} "
                f"| Fecha: {fecha_registro_aleatoria.strftime('%d/%m/%Y %H:%M:%S')}"
            )

        conexion.commit()
        print("\nCarga inicial de usuarios completada con éxito.")

    except oracledb.Error as e:
        error, = e.args
        print(f"\nError al insertar usuarios: {error.message}")
        if conexion:
            conexion.rollback()

    except Exception as e:
        print(f"\nError inesperado: {e}")
        if conexion:
            conexion.rollback()

    finally:
        if cursor:
            cursor.close()
        if conexion:
            conexion.close()
            print("Conexión a la BD cerrada.")

if __name__ == '__main__':
    cargar_usuarios_iniciales()

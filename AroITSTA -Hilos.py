# ============================================================================
# AroITSTA.py
# Version REAL con LEDs activados + prints de depuracion
# Ciclo navideno forzado para probar en noviembre
# + Animaciones de festejos y seleccion por arreglo
# ============================================================================

# NOTAS:
# 1) Posiciones de LEDs:
#    Circunferencia: 1-180 (0-179)
#    Linea izquierda: 232-290 (231-289)
#    Linea derecha: 181-231 (180-230)
#
# 2) Orden de datos del RTC():
#    Anio, mes(1-12), dia(1-31), hora(0-23), minuto(0-59), segundo(0-59),
#    dia semana(0-6 lun-dom), dia anio(1-366)
#
# 3) Requiere MicroPython v1.27 o superior (por uasyncio).
#
# 4) Se cancelaron las línes vericales para la bandera ya que se generaban fantasmas
#    en ellas en las animaciones

import machine
from machine import Pin
import neopixel
import time

import BlynkLib_deepseek
from BlynkTimer_lmms import BlynkTimer
import network
from ota_deepseek_chunks import OTAUpdater

import random
import math
import gc
import sys

import uasyncio as asyncio

import Animaciones_navidad_Hilo
import Animaciones_festividades_Hilo        # <-- NUEVO

# ============================================================================
# CONSTANTES
# ============================================================================
WIFI_SSID = ['INFINITUM2426_2.4', 'Xperia XZ2', 'TP-Link_LMario_DHCP']
WIFI_PASS = ['CNnC917MDE', 'lmario28', 'lmario28']
STATIC_IP_CONFIG = ('192.168.40.222', '255.255.255.0', '192.168.40.1',
                    '4.2.2.2 8.8.8.8')
SSID = ''
PASSWD = ''
BLYNK_AUTH = 'apvVB1KTve_HC0uEb8ltb7tME6GhWIBs'

NUMERO_LEDs_RELOJ = 291
NUMERO_LEDS_SOLO_ARO = 180
NUMERO_FILAS_PANTALLA = 24
NUMERO_COLUMNAS_PANTALLA = 24
NUMERO_LEDs_PANTALLA = 576

PERIODO_FLASH_LED = 1000
LEDs_HORA = 15
LEDs_MINUTO = 3

# Rangos de LEDs
CIRCULO_INICIO = 0
CIRCULO_FIN = 179
LINEA_IZQUIERDA_ARRIBA = 289
LINEA_IZQUIERDA_ABAJO = 231
LINEA_DERECHA_ARRIBA = 180
LINEA_DERECHA_ABAJO = 230
INTERVALO_BASE_ENTRE_TICKS = 200

NUMERO_PALETAS_COLORES = 4

# --- Modos de pantalla ---
MODO_RELOJ     = 0
MODO_ANIMACION = 1
MODO_BANDERA   = 2

# ============================================================================
# CONFIGURACION DE PRUEBA
# ============================================================================
FORZAR_MODO_NAVIDENO = False

DURACION_FASE_RELOJ_MS     = 30_000
DURACION_FASE_ANIMACION_MS = 30_000

# ============================================================================
# CATALOGO DE ANIMACIONES Y SELECCION
# ============================================================================
# Catalogo unificado: (modulo, indice_local, nombre, categoria)
#   modulo: "nav" -> Animaciones_navidad_Hilo ; "fes" -> Animaciones_festividades_Hilo
CATALOGO = []
for _i, _n in enumerate(Animaciones_navidad_Hilo.NOMBRES):
    CATALOGO.append(("nav", _i, _n, "NAVIDAD"))
for _i, _n in enumerate(Animaciones_festividades_Hilo.NOMBRES):
    CATALOGO.append(("fes", _i, _n, Animaciones_festividades_Hilo.CATEGORIAS[_i]))

# --- ARREGLO DE SELECCION ---
# Indices al CATALOGO (0..19). Puedes repetir, omitir o reordenar.
#
# Referencia (indice -> nombre, categoria):
#  0  Navidad solida           NAVIDAD
#  1  Carrusel                 NAVIDAD   +--
#  2  Estrella fugaz           NAVIDAD   OK
#  3  Arcoiris                 NAVIDAD   +
#  4  Latido                   NAVIDAD   OK
#  5  Copo giratorio           NAVIDAD   OK
#  6  Onda expansiva           NAVIDAD   -+
#  7  Cometa doble             NAVIDAD   +-
#  8  Destello central         NAVIDAD   -+
#  9  Barra arcoiris           NAVIDAD   OK
# 10  Copos de nieve           NAVIDAD   OK   <-- NUEVA
# 11  Espiral navideno         NAVIDAD   OK   <-- NUEVA   (¿PATRIO?)
# 12  Estrellas centelleantes  NAVIDAD   OK   <-- NUEVA
# 13  Arbol de navidad         NAVIDAD   OK   <-- NUEVA
# 14  Bandera girando          PATRIO
# 15  Campana dorada           NAVIDAD   OK
# 16  Cohete explosivo         PATRIO
# 17  Corazon latiente         OTRO
# 18  Calavera                 OTRO
# 19  Fuegos artificiales      PATRIO
# 20  Tricolor ondulante       PATRIO
# 21  Angel                   NAVIDAD    -+
# 22  Sol radiante             OTRO
# 23  Serpiente multicolor    OTRO

# Configuracion actual: todas las NAVIDAD (14 nuevas + campana + angel)
#ANIMACIONES_ACTIVAS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 21]
ANIMACIONES_ACTIVAS = [2, 3, 10, 4, 5, 11, 7, 9, 15, 13]

# Ejemplos alternativos:
# ANIMACIONES_ACTIVAS = [14, 16, 19, 20]                          # solo patrias
# ANIMACIONES_ACTIVAS = [0,1,2,3,4,5,6,7,8,9,10,11,12,13,15,21,14,16,19,20]  # navidad + patrias
# ANIMACIONES_ACTIVAS = list(range(24))                           # todas

# ============================================================================
# COLORES
# ============================================================================
# --- Colores del reloj (3 paletas) ---
COLOR_RELOJ_HORAS_INACTIVAS_FASCINACION = (20, 0, 20)
COLOR_RELOJ_MINUTOS_INACTIVOS_FASCINACION = (0, 4, 0)
COLOR_RELOJ_HORA_ACTIVA_FASCINACION = (255, 0, 0)
COLOR_RELOJ_MINUTO_ACTIVO_FASCINACION = (0, 255, 0)
COLOR_RELOJ_SEGUNDO_ACTIVO_FASCINACION = (255, 255, 0)

COLOR_RELOJ_HORAS_INACTIVAS_NEBULA = (0, 0, 20)
COLOR_RELOJ_MINUTOS_INACTIVOS_NEBULA = (4, 4, 4)
COLOR_RELOJ_HORA_ACTIVA_NEBULA = (255, 255, 255)
COLOR_RELOJ_MINUTO_ACTIVO_NEBULA = (0, 255, 180)
COLOR_RELOJ_SEGUNDO_ACTIVO_NEBULA = (254, 50, 0)

COLOR_RELOJ_HORAS_INACTIVAS_MINIMALISTA = (0, 0, 0)
COLOR_RELOJ_MINUTOS_INACTIVOS_MINIMALISTA = (0, 0, 0)
COLOR_RELOJ_HORA_ACTIVA_MINIMALISTA = (255, 0, 0)
COLOR_RELOJ_MINUTO_ACTIVO_MINIMALISTA = (0, 255, 0)
COLOR_RELOJ_SEGUNDO_ACTIVO_MINIMALISTA = (255, 255, 255)

# --- Colores navidenos ---
ROJO = (255, 0, 0)
VERDE = (0, 255, 0)
BLANCO = (255, 255, 255)
DORADO = (255, 215, 0)
AZUL = (0, 0, 255)
AMARILLO = (255, 255, 0)
MARRON = (139, 69, 19)
CAFE = (128, 64, 0)
DENSIDAD_COPOS_NIEVE = 40

# --- Logo y escudo ---
COLOR_FONDO = (0, 0, 5)
COLOR_VERDE = (0, 70, 0)
COLOR_VERDE_OPACO = (0, 25, 0)
COLOR_VERDE_MAS_OPACO = (0, 12, 0)
COLOR_AMARILLO = (100, 100, 0)
COLOR_AMARILLO_OPACO = (25, 25, 0)
COLOR_AMARILLO_MAS_OPACO = (12, 12, 0)
COLOR_BLANCO = (0, 0, 0)
COLOR_CAFE_OSCURO = (45, 15, 5)
COLOR_CAFE_CLARO = (120, 50, 10)
COLOR_CAFE_MUY_CLARO = (150, 100, 50)
COLOR_VERDE_LAUREL = (80, 130, 60)

# (Listas ESCUDO_MEXICO_RGB, MENSAJE_VIVA_MEXICO, LOGO_ELECTRONICA_RGB
#  se mantienen IGUAL que en tu archivo original; no las repito aqui por
#  brevedad, pero en tu archivo NO las borres.)

ESCUDO_MEXICO_RGB = [
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_CAFE_MUY_CLARO,COLOR_CAFE_CLARO,COLOR_CAFE_CLARO,COLOR_CAFE_MUY_CLARO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_CAFE_MUY_CLARO,COLOR_CAFE_CLARO,COLOR_CAFE_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_CLARO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,(175, 176, 145),COLOR_CAFE_MUY_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_CLARO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,(165, 174, 150),COLOR_CAFE_CLARO,COLOR_CAFE_CLARO,COLOR_CAFE_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_CLARO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,(166, 170, 138),(158, 157, 121),COLOR_CAFE_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,(187, 173, 126),(161, 169, 142),(162, 169, 139),COLOR_BLANCO,COLOR_CAFE_CLARO,COLOR_CAFE_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_CLARO,COLOR_CAFE_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_MUY_CLARO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,(148, 156, 122),(158, 145, 116),(214, 199, 169),COLOR_CAFE_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_CLARO,COLOR_CAFE_MUY_CLARO,COLOR_CAFE_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_CLARO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_BLANCO,(206, 196, 180),(156, 167, 139),COLOR_CAFE_MUY_CLARO,COLOR_CAFE_CLARO,COLOR_CAFE_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_MUY_CLARO,COLOR_BLANCO,COLOR_CAFE_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_MUY_CLARO,COLOR_CAFE_MUY_CLARO,COLOR_CAFE_MUY_CLARO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_BLANCO,(157, 123, 116),(141, 163, 137),(161, 154, 99),(180, 164, 113),COLOR_CAFE_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_OSCURO,COLOR_CAFE_CLARO,COLOR_BLANCO,COLOR_CAFE_CLARO,COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_BLANCO,(64, 128, 106),(54, 124, 89),(174, 163, 152),(214, 177, 172),COLOR_BLANCO,COLOR_BLANCO,COLOR_CAFE_MUY_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_CLARO,COLOR_CAFE_OSCURO,COLOR_CAFE_CLARO,COLOR_BLANCO,COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_BLANCO,COLOR_BLANCO,(108, 157, 137),(40, 98, 70),(77, 120, 103),(51, 128, 92),(100, 149, 121),COLOR_CAFE_MUY_CLARO,(146, 131, 46),(176, 160, 105),(168, 185, 171),COLOR_CAFE_CLARO,COLOR_CAFE_MUY_CLARO,(183, 184, 165),COLOR_VERDE_LAUREL,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_BLANCO,(195, 194, 169),(134, 178, 167),(116, 169, 157),(82, 148, 131),(51, 128, 104),(49, 107, 68),(52, 122, 90),(83, 128, 101),(51, 120, 86),(94, 138, 123),COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_BLANCO,(81, 169, 159),(66, 165, 153),(175, 164, 135),(163, 130, 99),(65, 102, 65),(158, 156, 126),(160, 197, 191),(173, 183, 160),COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_BLANCO,(112, 176, 158),(127, 128, 82),(164, 101, 44),(159, 99, 46),(134, 129, 83),(84, 173, 164),COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_VERDE_LAUREL,COLOR_VERDE_LAUREL,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
    COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,COLOR_BLANCO,
]

COLOR_SALUDO_VIVA_MEXICO = (255, 64, 0)

MENSAJE_VIVA_MEXICO = [
    "                        ",
    "  1     1               ",
    "  1     1               ",
    "1  1   1  111 1   1  1  ",
    "   1   1   1   1  1 1 1 ",
    "1   1 1    1   1 1  111 ",
    "1   1 1    1    1   111 ",
    "1    1    111   1   1 1 ",
    "                        ",
    "1   1   1               ",
    "11 11  1                ",
    "11 11 111 1 1 111 11 111",
    "11 11 1    1   1  1  1 1",
    "1 1 1 11   1   1  1  1 1",
    "1 1 1 1    1   1  1  1 1",
    "1   1 111 1 1 111 11 111",
    "                        ",
    "      111111            ",
    "      11                ",
    "      11         1      ",
    "      11         1      ",
    "      11         1      ",
    "      11                ",
    "      111111 111 1      ",
    "                        ",
]

# (LOGO_ELECTRONICA_RGB se mantiene IGUAL que en tu archivo original.
#  No lo repito aqui para no alargar el mensaje; en tu archivo NO lo borres.)

LOGO_ELECTRONICA_RGB = [
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_AMARILLO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_VERDE,COLOR_VERDE,COLOR_VERDE,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
    COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,COLOR_FONDO,
]


# ============================================================================
# IMAGEN: ARBOL DE NAVIDAD (20 filas x 18 columnas, centrado en matriz 24x24)
# Luces verificadas: todas caen dentro de la silueta del arbol.
# ============================================================================
ARBOL_FONDO     = (0, 0, 3)
ARBOL_VERDE_OSC = (0, 40, 0)
ARBOL_VERDE_MED = (0, 70, 0)
ARBOL_TRONCO    = (80, 40, 10)
ARBOL_ESTRELLA  = (255, 220, 0)
ARBOL_LUZ_ROJA  = (200, 0, 0)
ARBOL_LUZ_AZUL  = (0, 60, 220)
ARBOL_LUZ_DORADA= (255, 180, 0)
ARBOL_LUZ_BLANCA= (220, 220, 220)
ARBOL_LUZ_VERDE = (0, 200, 0)
ARBOL_LUZ_ROSA  = (220, 40, 120)

SILUETA_ARBOL_20x18 = [
    "..................",  # 0
    "........*.........",  # 1
    ".......*=*........",  # 2
    "......*=#=*.......",  # 3
    "......*###*.......",  # 4
    ".......###........",  # 5
    "......=====.......",  # 6
    "......#####.......",  # 7
    ".....#######......",  # 8
    ".....=======......",  # 9
    ".....#######......",  # 10
    "....#########.....",  # 11
    "....=========.....",  # 12
    "....#########.....",  # 13
    "...###########....",  # 14
    "...###########....",  # 15
    ".......|.|........",  # 16
    ".......|.|........",  # 17
    ".......|.|........",  # 18
    "..................",  # 19
]

# 10 lucesitas: (fila_local 0-19, col_local 0-17, color)
# TODAS verificadas sobre '#' de la silueta
LUCES_ARBOL_20x18 = [
    (3,  8,  ARBOL_LUZ_DORADA),   # bajo la estrella
    (5,  7,  ARBOL_LUZ_ROJA),     # copa alta izq
    (5,  9,  ARBOL_LUZ_AZUL),     # copa alta der
    (7,  8,  ARBOL_LUZ_BLANCA),   # copa media centro
    (8,  6,  ARBOL_LUZ_VERDE),    # copa media izq
    (8,  10, ARBOL_LUZ_ROSA),     # copa media der
    (11, 7,  ARBOL_LUZ_ROJA),     # cuerpo medio izq
    (11, 11, ARBOL_LUZ_DORADA),   # cuerpo medio der
    (14, 5,  ARBOL_LUZ_AZUL),     # base izq
    (14, 13, ARBOL_LUZ_BLANCA),   # base der
]

def _construir_arbol_navidad():
    """Genera ARBOL_NAVIDAD_RGB (576 entradas, 24x24) con el arbol 20x18 centrado."""
    img = [ARBOL_FONDO] * (24 * 24)

    OFFSET_FILA = 2   # (24 - 20) / 2
    OFFSET_COL  = 3   # (24 - 18) / 2

    # 1) Silueta
    for fila_local in range(20):
        for col_local in range(18):
            ch = SILUETA_ARBOL_20x18[fila_local][col_local]
            idx = (fila_local + OFFSET_FILA) * 24 + (col_local + OFFSET_COL)
            if ch == '#':
                img[idx] = ARBOL_VERDE_OSC
            elif ch == '=':
                img[idx] = ARBOL_VERDE_MED
            elif ch == '|':
                img[idx] = ARBOL_TRONCO
            elif ch == '*':
                img[idx] = ARBOL_ESTRELLA

    # 2) Luces
    for (fila_local, col_local, color) in LUCES_ARBOL_20x18:
        idx = (fila_local + OFFSET_FILA) * 24 + (col_local + OFFSET_COL)
        img[idx] = color

    return img

ARBOL_NAVIDAD_RGB = _construir_arbol_navidad()

# ============================================================================
# OBJETOS REALES (NeoPixel activado)
# ============================================================================
pixels = neopixel.NeoPixel(Pin(48, Pin.OUT), NUMERO_LEDS_SOLO_ARO)
pixelsPantalla = neopixel.NeoPixel(Pin(47, Pin.OUT), NUMERO_LEDs_PANTALLA)

from machine import RTC
(year, month, mday, weekday, hour, minute, second, milisecond) = RTC().datetime()

ZONA_MEXICO = -6
WATCHDOG = False
if WATCHDOG:
    from machine import WDT
    wdt = WDT(timeout=30000)

# ============================================================================
# VARIABLES GLOBALES
# ============================================================================
tiempoLocal = ''
redActiva = 0
fechaHoraInicio = ''
ahorita = ''
diaInicial = ''
banderaHoraRecuperadaBlynk = False
i = 1
j = 1
k = 0
contadorIntentosConectarInternet = 0

factor_ajuste_brillo_inactivos = 1.5
factor_ajuste_brillo_activos = 1
color_reloj_horas_inactivas = tuple(c * factor_ajuste_brillo_inactivos for c in COLOR_RELOJ_HORAS_INACTIVAS_FASCINACION)
color_reloj_horas_inactivas = tuple(int(d + 0.5) for d in color_reloj_horas_inactivas)
color_reloj_minutos_inactivos = tuple(c * factor_ajuste_brillo_inactivos for c in COLOR_RELOJ_MINUTOS_INACTIVOS_FASCINACION)
color_reloj_minutos_inactivos = tuple(int(d + 0.5) for d in color_reloj_minutos_inactivos)
color_reloj_hora_activa = tuple(c * factor_ajuste_brillo_activos for c in COLOR_RELOJ_HORA_ACTIVA_FASCINACION)
color_reloj_hora_activa = tuple(int(d + 0.5) for d in color_reloj_hora_activa)
color_reloj_minuto_activo = tuple(c * factor_ajuste_brillo_activos for c in COLOR_RELOJ_MINUTO_ACTIVO_FASCINACION)
color_reloj_minuto_activo = tuple(int(d + 0.5) for d in color_reloj_minuto_activo)
color_reloj_segundo_activo = tuple(c * factor_ajuste_brillo_activos for c in COLOR_RELOJ_SEGUNDO_ACTIVO_FASCINACION)
color_reloj_segundo_activo = tuple(int(d + 0.5) for d in color_reloj_segundo_activo)
paletaColores = -1
bandera_ajuste_luz_ambiental = False

# --- Estado del gestor de modos / animaciones ---
modoActual      = MODO_RELOJ
animacionActual = 0
lockLeds        = asyncio.Lock()

# ============================================================================
# FUNCIONES AUXILIARES
# ============================================================================
def seleccionarMejorRedWiFiDisponible():
    global SSID
    global PASSWD
    global redActiva

    wiFi = network.WLAN(network.STA_IF)
    wiFi.active(True)

    redesWiFiDisponibles = wiFi.scan()
    rssiMasFuerte = -999
    for (ssid, bssid, channel, RSSI, authmode, hidden) in redesWiFiDisponibles:
        ssidLocal = "{:s}".format(ssid)
        try:
            indiceRed = WIFI_SSID.index(ssidLocal)
            rssiLocal = int("{}".format(RSSI))
        except ValueError:
            continue
        if rssiLocal > rssiMasFuerte:
            SSID = ssidLocal
            PASSWD = WIFI_PASS[indiceRed]
            redActiva = indiceRed + 1
            rssiMasFuerte = rssiLocal

    print("[WIFI] Mejor red disponible:", SSID, "| RSSI:", rssiMasFuerte)


def actualizarSketch():
    global SSID
    global PASSWD
    firmware_url = "https://raw.githubusercontent.com/LMario28/AroITSTA/"
    print("*************************")
    print("ACTUALIZANDO SKETCH...")
    try:
        ota_updater = OTAUpdater(SSID, PASSWD, firmware_url, "AroITSTA.py")
        ota_updater.download_and_install_update_if_available()
    except:
        print("NO SE PUDO ACTUALIZAR EL SKETCH")
    print("*************************")


def desplegarMensajeVisual(tipLla):
    if tipLla == 1:
        pixels.fill((0, 0, 0))
        for i in range(int(180 / 8 * contadorIntentosConectarInternet)):
            pixels[i] = (100, 0, 0)
        pixels.write()
        print("\nError al conectar a LAN. Encendidos",
              int(180 / 8 * contadorIntentosConectarInternet), "LEDs en rojo")
    elif tipLla == 2:
        for i in range(1):
            pixels.fill((0, 100, 0))
            pixels.write()
            time.sleep(0.25)
            pixels.fill((0, 0, 0))
            pixels.write()
            time.sleep(0.25)
    elif tipLla == 3:
        for i in range(1):
            pixels.fill((0, 255, 0))
            pixels.write()
            time.sleep(0.25)
            pixels.fill((0, 0, 0))
            pixels.write()
            time.sleep(0.25)


def actualizarHora():
    pixels.fill((0, 0, 0))
    desplegarEsqueleto()
    desplegarHoraHora()
    desplegarHoraMinuto()
    desplegarHoraSegundo()


def desplegarEsqueleto():
    for i in range(60):
        pixels[3 * i] = color_reloj_minutos_inactivos
    pixels[179] = color_reloj_horas_inactivas
    pixels[0] = color_reloj_horas_inactivas
    pixels[1] = color_reloj_horas_inactivas
    for i in range(1, 12):
        pixels[15 * i - 1] = color_reloj_horas_inactivas
        pixels[15 * i] = color_reloj_horas_inactivas
        pixels[15 * i + 1] = color_reloj_horas_inactivas


def desplegarHoraHora():
    hora = RTC().datetime()[4]
    if hora >= 12:
        hora -= 12
    ledHoraActual = map(3600 * hora + 60 * RTC().datetime()[5] + RTC().datetime()[6],
                        0, 43200, 0, NUMERO_LEDS_SOLO_ARO) + 1
    indice1 = (ledHoraActual - 1) % NUMERO_LEDS_SOLO_ARO
    indice2 = ledHoraActual % NUMERO_LEDS_SOLO_ARO
    indice3 = (ledHoraActual + 1) % NUMERO_LEDS_SOLO_ARO
    pixels[indice1] = color_reloj_hora_activa
    pixels[indice2] = color_reloj_hora_activa
    pixels[indice3] = color_reloj_hora_activa


def map(x, in_min, in_max, out_min, out_max):
    return (x - in_min) * (out_max - out_min) // (in_max - in_min) + out_min


def desplegarHoraMinuto():
    m = RTC().datetime()[5]
    ledMinutoActual = m * LEDs_MINUTO
    if ledMinutoActual == 0:
        ledMinutoActual = NUMERO_LEDS_SOLO_ARO
    pixels[(ledMinutoActual - 1) % NUMERO_LEDS_SOLO_ARO] = color_reloj_minuto_activo
    pixels[ledMinutoActual % NUMERO_LEDS_SOLO_ARO] = color_reloj_minuto_activo


def desplegarHoraSegundo():
    s = RTC().datetime()[6]
    ledSegundoActual = (s * LEDs_MINUTO) % NUMERO_LEDS_SOLO_ARO
    pixels[ledSegundoActual] = color_reloj_segundo_activo


def bandera():
    pixels.fill((0, 0, 0))
    for i in range(101, 169):
        pixels[i] = (0, 70, 0)
#     for i in range(231, 289):
#         pixels[i] = (0, 70, 0)
    for i in range(169, 180):
        pixels[i] = (128, 128, 128)
    for i in range(0, 11):
        pixels[i] = (128, 128, 128)
    for i in range(77, 101):
        pixels[i] = (128, 128, 128)
#     for i in range(180, 231):
#         pixels[i] = (200, 0, 0)
    for i in range(11, 78):
        pixels[i] = (200, 0, 0)

def desplegarImagen(numeroImagen):
    pixelsPantalla.fill((0, 0, 0))
    for fila in range(24):
        for col in range(24):
            idx_imagen = fila * 24 + col
            col_desde_derecha = 23 - col
            if col_desde_derecha % 2 == 0:
                idx_led = col_desde_derecha * 24 + (23 - fila)
            else:
                idx_led = col_desde_derecha * 24 + fila

            if numeroImagen == 1:
                pixelsPantalla[idx_led] = ESCUDO_MEXICO_RGB[idx_imagen]
            elif numeroImagen == 2:
                digito = MENSAJE_VIVA_MEXICO[fila][col]
                if digito == "1":
                    pixelsPantalla[idx_led] = COLOR_SALUDO_VIVA_MEXICO
            elif numeroImagen == 3:
                pixelsPantalla[idx_led] = LOGO_ELECTRONICA_RGB[idx_imagen]
            elif numeroImagen == 4:                                # <-- NUEVO
                pixelsPantalla[idx_led] = ARBOL_NAVIDAD_RGB[idx_imagen]

    pixelsPantalla.write()

def apagar_todos_leds():
    for i in range(NUMERO_LEDs_RELOJ):
        pixels[i] = (0, 0, 0)
    pixels.write()
    for i in range(NUMERO_LEDs_PANTALLA):
        pixelsPantalla[i] = (0, 0, 0)
    pixelsPantalla.write()


def diagnosticar_memoria():
    print("=" * 50)
    print("DIAGNOSTICO MEMORIA")
    gc.collect()
    libre = gc.mem_free()
    usado = gc.mem_alloc()
    print("Libre: {} B ({:.1f} KB)".format(libre, libre / 1024))
    print("Usado: {} B ({:.1f} KB)".format(usado, usado / 1024))
    print("MicroPython:", sys.version)
    print("=" * 50)


def contar_leds_activos():
    activos = 0
    for i in range(NUMERO_LEDs_RELOJ):
        r, g, b = pixels[i]
        if r or g or b:
            activos += 1
    return activos


def _resetear_modulo_de(idx_catalogo):
    """Resetea el estado interno del modulo al que pertenece idx_catalogo."""
    modulo = CATALOGO[idx_catalogo][0]
    if modulo == "nav":
        Animaciones_navidad_Hilo._reset_state()
    else:
        Animaciones_festividades_Hilo._reset_state()


def _dibujar_animacion(idx_catalogo):
    """Dibuja la animacion idx_catalogo y devuelve el delay sugerido."""
    modulo, idx_local, nombre, categoria = CATALOGO[idx_catalogo]
    if modulo == "nav":
        Animaciones_navidad_Hilo.ANIMACIONES[idx_local](pixels)
        return Animaciones_navidad_Hilo.DELAYS[idx_local]
    else:
        Animaciones_festividades_Hilo.ANIMACIONES[idx_local](pixels)
        return Animaciones_festividades_Hilo.DELAYS[idx_local]


# ============================================================================
# ARRANQUE WiFi
# ============================================================================
seleccionarMejorRedWiFiDisponible()
while len(SSID) == 0:
    contadorIntentosConectarInternet += 1
    print('.', end='')
    desplegarMensajeVisual(1)
    time.sleep(3)
    if contadorIntentosConectarInternet == 8:
        machine.reset()
    seleccionarMejorRedWiFiDisponible()
    if WATCHDOG:
        wdt.feed()
print("Conectando a la red WiFi '{}'".format(SSID))

wifi = network.WLAN(network.STA_IF)
wifi.active(True)

if SSID == "TP-Link_LMario_DHCP":
    IP_FIJA = "192.168.0.52"
    MASCARA = "255.255.255.0"
    GATEWAY = "192.168.0.1"
    DNS = "192.168.0.1"
    wifi.ifconfig((IP_FIJA, MASCARA, GATEWAY, DNS))
    print("Conectando a WiFi con IP fija:", IP_FIJA)

wifi.connect(SSID, PASSWD)
while not wifi.isconnected():
    contadorIntentosConectarInternet += 1
    print('.', end='')
    desplegarMensajeVisual(1)
    time.sleep(2)
    if contadorIntentosConectarInternet == 8:
        machine.reset()
    if WATCHDOG:
        wdt.feed()

if wifi.isconnected():
    print("\nWiFi conectado. IP:", wifi.ifconfig()[0])
else:
    print("\nWiFi NO conectado")

diagnosticar_memoria()
actualizarSketch()
desplegarImagen(3)

print("Connecting to Blynk server...")
blynk = BlynkLib_deepseek.Blynk(BLYNK_AUTH)
timer = BlynkTimer()

# ============================================================================
# FUNCIONES BLYNK
# ============================================================================
@blynk.on("connected")
def blynk_connected(ping):
    desplegarMensajeVisual(3)
    print('Blynk ready. Ping:', ping, 'ms')
    blynk.send_internal("utc", "time")
    print('RTC sync request was sent')


@blynk.on("disconnected")
def blynk_disconnected():
    print('Blynk disconnected')


@blynk.on("internal:utc")
def on_utc(value):
    global tiempoLocal, banderaHoraRecuperadaBlynk

    if value[0] == "time":
        ts = int(value[1]) // 1000
        tiempoLocal = time.localtime(ts)
        print("[UTC] year={} (restando 30 -> {})".format(
            tiempoLocal[0], tiempoLocal[0] - 30))
        RTC().init((tiempoLocal[0] - 30, tiempoLocal[1], tiempoLocal[2],
                    tiempoLocal[3] + ZONA_MEXICO, tiempoLocal[4],
                    tiempoLocal[5], 0, 0))
        time.sleep_ms(100)
        dt = RTC().datetime()
        print("[UTC] RTC tras init: {:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(
            dt[0], dt[1], dt[2], dt[4], dt[5], dt[6]))

    banderaHoraRecuperadaBlynk = True


@blynk.on("V0")
def v0_write_handler_modo(value):
    global paletaColores
    global color_reloj_horas_inactivas, color_reloj_minutos_inactivos
    global color_reloj_hora_activa, color_reloj_minuto_activo, color_reloj_segundo_activo
    paletaColores = int(value[0])
    print('[BLYNK] V0 (paleta) =', paletaColores)

    if paletaColores == 3:
        paletaColores = random.randint(0, NUMERO_PALETAS_COLORES - 2)

    if paletaColores == 0:
        color_reloj_horas_inactivas = tuple(c * factor_ajuste_brillo_inactivos for c in COLOR_RELOJ_HORAS_INACTIVAS_FASCINACION)
        color_reloj_horas_inactivas = tuple(int(d + 0.5) for d in color_reloj_horas_inactivas)
        color_reloj_minutos_inactivos = tuple(c * factor_ajuste_brillo_inactivos for c in COLOR_RELOJ_MINUTOS_INACTIVOS_FASCINACION)
        color_reloj_minutos_inactivos = tuple(int(d + 0.5) for d in color_reloj_minutos_inactivos)
        color_reloj_hora_activa = tuple(c * factor_ajuste_brillo_activos for c in COLOR_RELOJ_HORA_ACTIVA_FASCINACION)
        color_reloj_hora_activa = tuple(int(d + 0.5) for d in color_reloj_hora_activa)
        color_reloj_minuto_activo = tuple(c * factor_ajuste_brillo_activos for c in COLOR_RELOJ_MINUTO_ACTIVO_FASCINACION)
        color_reloj_minuto_activo = tuple(int(d + 0.5) for d in color_reloj_minuto_activo)
        color_reloj_segundo_activo = tuple(c * factor_ajuste_brillo_activos for c in COLOR_RELOJ_SEGUNDO_ACTIVO_FASCINACION)
        color_reloj_segundo_activo = tuple(int(d + 0.5) for d in color_reloj_segundo_activo)
    elif paletaColores == 1:
        color_reloj_horas_inactivas = tuple(c * factor_ajuste_brillo_inactivos for c in COLOR_RELOJ_HORAS_INACTIVAS_NEBULA)
        color_reloj_horas_inactivas = tuple(int(d + 0.5) for d in color_reloj_horas_inactivas)
        color_reloj_minutos_inactivos = tuple(c * factor_ajuste_brillo_inactivos for c in COLOR_RELOJ_MINUTOS_INACTIVOS_NEBULA)
        color_reloj_minutos_inactivos = tuple(int(d + 0.5) for d in color_reloj_minutos_inactivos)
        color_reloj_hora_activa = tuple(c * factor_ajuste_brillo_activos for c in COLOR_RELOJ_HORA_ACTIVA_NEBULA)
        color_reloj_hora_activa = tuple(int(d + 0.5) for d in color_reloj_hora_activa)
        color_reloj_minuto_activo = tuple(c * factor_ajuste_brillo_activos for c in COLOR_RELOJ_MINUTO_ACTIVO_NEBULA)
        color_reloj_minuto_activo = tuple(int(d + 0.5) for d in color_reloj_minuto_activo)
        color_reloj_segundo_activo = tuple(c * factor_ajuste_brillo_activos for c in COLOR_RELOJ_SEGUNDO_ACTIVO_NEBULA)
        color_reloj_segundo_activo = tuple(int(d + 0.5) for d in color_reloj_segundo_activo)
    elif paletaColores == 2:
        color_reloj_horas_inactivas = tuple(c * factor_ajuste_brillo_inactivos for c in COLOR_RELOJ_HORAS_INACTIVAS_MINIMALISTA)
        color_reloj_horas_inactivas = tuple(int(d + 0.5) for d in color_reloj_horas_inactivas)
        color_reloj_minutos_inactivos = tuple(c * factor_ajuste_brillo_inactivos for c in COLOR_RELOJ_MINUTOS_INACTIVOS_MINIMALISTA)
        color_reloj_minutos_inactivos = tuple(int(d + 0.5) for d in color_reloj_minutos_inactivos)
        color_reloj_hora_activa = tuple(c * factor_ajuste_brillo_activos for c in COLOR_RELOJ_HORA_ACTIVA_MINIMALISTA)
        color_reloj_hora_activa = tuple(int(d + 0.5) for d in color_reloj_hora_activa)
        color_reloj_minuto_activo = tuple(c * factor_ajuste_brillo_activos for c in COLOR_RELOJ_MINUTO_ACTIVO_MINIMALISTA)
        color_reloj_minuto_activo = tuple(int(d + 0.5) for d in color_reloj_minuto_activo)
        color_reloj_segundo_activo = tuple(c * factor_ajuste_brillo_activos for c in COLOR_RELOJ_SEGUNDO_ACTIVO_MINIMALISTA)
        color_reloj_segundo_activo = tuple(int(d + 0.5) for d in color_reloj_segundo_activo)


@blynk.on("V1")
def v1_write_handler_modo(value):
    global brillo
    brillo = float(value[0])
    print('[BLYNK] V1 (brillo) =', brillo)


# ============================================================================
# TAREAS ASYNCIO
# ============================================================================
async def tarea_reloj():
    global modoActual
    ultimo_segundo = -1
    pausado_avisado = False
    ultimo_resumen = time.ticks_ms()

    while True:
        if modoActual == MODO_RELOJ:
            pausado_avisado = False
            dt = RTC().datetime()
            seg = dt[6]
            if seg != ultimo_segundo:
                ultimo_segundo = seg
                async with lockLeds:
                    actualizarHora()
                    pixels.write()
                if (seg==0):
                  print("[RELOJ] RTC={:02d}:{:02d}:{:02d}".format(dt[4], dt[5], dt[6]))

            ahora = time.ticks_ms()
            if time.ticks_diff(ahora, ultimo_resumen) > 5000:
                ultimo_resumen = ahora
                #print("[RELOJ] resumen aro: {} LEDs activos".format(
                    #contar_leds_activos()))
        else:
            if not pausado_avisado:
                print("[RELOJ] pausado (modo={})".format(modoActual))
                pausado_avisado = True
            ultimo_segundo = -1
        await asyncio.sleep_ms(200)


async def tarea_animacion():
    global modoActual, animacionActual
    pausado_avisado = False

    while True:
        if modoActual == MODO_ANIMACION:
            pausado_avisado = False
            if len(ANIMACIONES_ACTIVAS) == 0:
                await asyncio.sleep_ms(100)
                continue

            # animacionActual es indice al arreglo ANIMACIONES_ACTIVAS
            idx_catalogo = ANIMACIONES_ACTIVAS[animacionActual % len(ANIMACIONES_ACTIVAS)]

            async with lockLeds:
                delay = _dibujar_animacion(idx_catalogo)
                pixels.write()

            await asyncio.sleep_ms(delay)
        else:
            if not pausado_avisado:
                print("[ANIM] pausada (modo={})".format(modoActual))
                pausado_avisado = True
            await asyncio.sleep_ms(50)


async def tarea_bandera():
    global modoActual
    avisado = False
    while True:
        if modoActual == MODO_BANDERA:
            async with lockLeds:
                bandera()
                pixels.write()
            if random.randint(1, 3) != 3:
                desplegarImagen(1)
            else:
                desplegarImagen(2)
            if not avisado:
                print("[BANDERA] activa (mes 9)")
                avisado = True
            await asyncio.sleep_ms(5000)
        else:
            avisado = False
            await asyncio.sleep_ms(200)

async def gestor_modos():
    global modoActual, animacionActual

    fase_actual = 'reloj'
    ultimo_mes = -1
    ultimo_minuto_procesado = -1

    # NUEVO: controla si hay que redibujar la matriz al entrar a un modo
    redibujar_matriz_pendiente = True
    modo_anterior = None

    modoActual = MODO_RELOJ

    print("[GESTOR] Iniciado. modoActual =", modoActual,
          "| mes actual =", RTC().datetime()[1],
          "| FORZAR_MODO_NAVIDENO =", FORZAR_MODO_NAVIDENO,
          "| animaciones activas =", ANIMACIONES_ACTIVAS)

    while True:
        dt = RTC().datetime()
        mes = dt[1]
        minuto = dt[5]
        segundo = dt[6]
        minuto_global = minuto + dt[4] * 60

        #if segundo % 5 == 0 and minuto_global != ultimo_minuto_procesado:
            #print("[GESTOR] mes={} fase={} modo={} hh:mm:ss={:02d}:{:02d}:{:02d}".format(
                #mes, fase_actual, modoActual, dt[4], minuto, segundo))

        if mes != ultimo_mes:
            print("[GESTOR] *** CAMBIO DE MES:", ultimo_mes, "->", mes, "***")
            ultimo_mes = mes
            fase_actual = 'reloj'
            modoActual = MODO_RELOJ

        if mes == 9:
            if modoActual != MODO_BANDERA:
                print("[GESTOR] -> MODO_BANDERA (septiembre)")
            modoActual = MODO_BANDERA

        elif mes in (12, 1) or FORZAR_MODO_NAVIDENO:
            if segundo == 0 and minuto_global != ultimo_minuto_procesado:
                ultimo_minuto_procesado = minuto_global

                if fase_actual == 'reloj':
                    if len(ANIMACIONES_ACTIVAS) == 0:
                        pass
                    else:
                        animacionActual = (animacionActual + 1) % len(ANIMACIONES_ACTIVAS)
                        idx_catalogo = ANIMACIONES_ACTIVAS[animacionActual]
                        _resetear_modulo_de(idx_catalogo)
                        modulo, idx_local, nombre, categoria = CATALOGO[idx_catalogo]
                        print("[GESTOR] >>> Cambio a ANIMACION (seg 0): [{}] {} (cat={})".format(
                            idx_catalogo, nombre, categoria))
                        if categoria == "NAVIDAD":
                            desplegarImagen(4)         # arbol
                        fase_actual = 'animacion'
                        modoActual = MODO_ANIMACION
                else:
                    print("[GESTOR] >>> Cambio a RELOJ (seg 0)")
                    fase_actual = 'reloj'
                    modoActual = MODO_RELOJ
                    redibujar_matriz_pendiente = True    # <-- NUEVO

            if fase_actual == 'reloj':
                modoActual = MODO_RELOJ
            else:
                modoActual = MODO_ANIMACION

        else:
            if modoActual != MODO_RELOJ:
                print("[GESTOR] -> MODO_RELOJ (mes", mes, "no es 9/12/1)")
            modoActual = MODO_RELOJ
            if modo_anterior != MODO_RELOJ:
                redibujar_matriz_pendiente = True        # <-- NUEVO

        # NUEVO: al detectar cambio de modo, si entramos a RELOJ redibujar logo
        if modoActual != modo_anterior:
            if modoActual == MODO_RELOJ:
                redibujar_matriz_pendiente = True
            modo_anterior = modoActual

        # NUEVO: consumir el flag (fuera del if, una sola vez por transicion)
        if redibujar_matriz_pendiente and modoActual == MODO_RELOJ:
            redibujar_matriz_pendiente = False
            desplegarImagen(3)   # logo ITSTA

        await asyncio.sleep_ms(200)

async def tarea_blynk():
    while True:
        try:
            blynk.run()
            timer.run()
        except Exception as e:
            print("[BLYNK] error:", e)
        await asyncio.sleep_ms(20)


async def safe(coro, nombre):
    try:
        await coro
    except Exception as e:
        print("[TAREA] '{}' fallo:".format(nombre), e)


# ============================================================================
# MAIN
# ============================================================================
async def main():
    while not banderaHoraRecuperadaBlynk:
        blynk.run()
        timer.run()
        await asyncio.sleep_ms(50)

    print("=" * 55)
    print("[MAIN] Estado inicial tras sync Blynk:")
    dt = RTC().datetime()
    print("[MAIN] RTC: {:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d} (mes={})".format(
        dt[0], dt[1], dt[2], dt[4], dt[5], dt[6], dt[1]))
    print("[MAIN] modoActual =", modoActual)
    print("[MAIN] FORZAR_MODO_NAVIDENO =", FORZAR_MODO_NAVIDENO)
    print("[MAIN] DURACION_FASE_RELOJ_MS     =", DURACION_FASE_RELOJ_MS)
    print("[MAIN] DURACION_FASE_ANIMACION_MS =", DURACION_FASE_ANIMACION_MS)
    print("[MAIN] Catalogo completo ( * = activa ):")
    for idx, (mod, local, nombre, cat) in enumerate(CATALOGO):
        marca = " *" if idx in ANIMACIONES_ACTIVAS else "  "
        print("   {}{:2d} [{:>7}] {}".format(marca, idx, cat, nombre))
    print("[MAIN] Activas: {} -> {}".format(
        len(ANIMACIONES_ACTIVAS), ANIMACIONES_ACTIVAS))
    print("=" * 55)

    await asyncio.sleep_ms(1000)
    dt2 = RTC().datetime()
    print("[MAIN] RTC tras 1 s de espera: {:02d}:{:02d}:{:02d}".format(
        dt2[4], dt2[5], dt2[6]))

    print("[MAIN] Iniciando tareas...")
    await asyncio.gather(
        safe(tarea_reloj(), "reloj"),
        safe(tarea_animacion(), "animacion"),
        safe(tarea_bandera(), "bandera"),
        safe(gestor_modos(), "gestor"),
        safe(tarea_blynk(), "blynk"),
    )


try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("Deteniendo programa...")
    apagar_todos_leds()
    try:
        wifi.disconnect()
    except Exception:
        pass
    time.sleep(1)
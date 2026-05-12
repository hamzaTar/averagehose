"""****************************** Pràctica 5 - Detecció del Sol *************************************
    ESP32-CAM amb servidor web.
    LED vermell (GPIO 18) → Sol detectat
    LED integrat (GPIO 2) sempre encès = status
    Punt d'accés: ESP32-S3_SAP / 12345678
***************************************************************************************"""
import network
import socket
from machine import Pin
from camera import Camera, FrameSize, PixelFormat

# -------- Configuració WiFi (Access Point) ----------
ap_if = network.WLAN(network.AP_IF)
ap_if.active(True)
ap_if.config(
    essid="ESP32-S3_SAP",
    password="12345678",
    authmode=network.AUTH_WPA2_PSK,
    max_clients=4,
    channel=6,
    hidden=False
)

print("\n--- Informació del Punt d'Accés ---")
print("✅ Activat:", ap_if.active())
print("ESSID:", ap_if.config('essid'))
print("IP:", ap_if.ifconfig()[0])  # 192.168.4.1

# -------- Configuració LEDs ----------
led_status  = Pin(2,  Pin.OUT)
led_status.on()

led_verd    = Pin(4,  Pin.OUT)   # no s'utilitza en aquesta pràctica
led_groc    = Pin(5,  Pin.OUT)   # no s'utilitza en aquesta pràctica
led_vermell = Pin(18, Pin.OUT)   # s'encén quan el PC detecta el sol

led_verd.off()
led_groc.off()
led_vermell.off()

# -------- Configuració càmera ----------
cam = Camera(frame_size=FrameSize.QVGA, pixel_format=PixelFormat.JPEG)
cam.init()

# -------- Funció pàgina web HTML ----------
def web_page():
    html = """<html>
    <head>
        <title>ESP32-CAM Sun Detection</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body { font-family: Helvetica; text-align: center; margin-top: 30px; }
            img  { width: 320px; border: 1px solid #ccc; }
        </style>
    </head>
    <body>
        <h1>ESP32-CAM - Detecció del Sol ☀️</h1>
        <img src="/frame">
        <p>LED vermell (GPIO 18) s'encén quan el sol és detectat pel PC</p>
    </body>
    </html>"""
    return html

# -------- Servidor HTTP ----------
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(('', 80))
s.listen(5)
print("🌐 Servidor HTTP actiu a http://192.168.4.1")

while True:
    try:
        client, addr = s.accept()
        print("🔗 Connexió des de:", addr)
        request = client.recv(1024).decode()
        path = request.split(' ')[1] if ' ' in request else "/"
        print("📥 Petició:", path)

        if path == "/frame":
            frame = cam.capture()
            if frame:
                client.send(b'HTTP/1.1 200 OK\r\nContent-Type: image/jpeg\r\n\r\n')
                client.sendall(frame)
            else:
                client.send(b'HTTP/1.1 500 Internal Server Error\r\n\r\nError captura')

        # --- LEDs no usats (mantinguts per compatibilitat amb el codi PC) ---
        elif path == "/led/on":
            led_groc.on()
            client.send(b'HTTP/1.1 200 OK\r\n\r\nLED groc ON')
        elif path == "/led/off":
            led_groc.off()
            client.send(b'HTTP/1.1 200 OK\r\n\r\nLED groc OFF')

        elif path == "/lg/on":
            led_verd.on()
            client.send(b'HTTP/1.1 200 OK\r\n\r\nLED verd ON')
        elif path == "/lg/off":
            led_verd.off()
            client.send(b'HTTP/1.1 200 OK\r\n\r\nLED verd OFF')

        # --- LED vermell → Sol detectat ---
        elif path == "/lr/on":
            led_vermell.on()
            print("☀️  Sol detectat -> LED vermell ON")
            client.send(b'HTTP/1.1 200 OK\r\n\r\nLED vermell (Sol) ON')
        elif path == "/lr/off":
            led_vermell.off()
            print("🌑 Sol no detectat -> LED vermell OFF")
            client.send(b'HTTP/1.1 200 OK\r\n\r\nLED vermell (Sol) OFF')

        else:
            client.sendall(web_page().encode())

        client.close()

    except Exception as e:
        print("❌ Error:", e)
        try:
            client.close()
        except:
            pass

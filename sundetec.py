import cv2
import numpy as np
import requests
import time

# --- Configuració ESP32-CAM ---
ESP32_IP = "192.168.4.1"
FRAME_URL = f"http://{ESP32_IP}/frame"

# Triangle -> groc (unused now, kept for structure)
LED_TRIANGLE_ON_URL  = f"http://{ESP32_IP}/led/on"
LED_TRIANGLE_OFF_URL = f"http://{ESP32_IP}/led/off"
# Quadrat -> verd (unused now)
LED_SQUARE_ON_URL  = f"http://{ESP32_IP}/lg/on"
LED_SQUARE_OFF_URL = f"http://{ESP32_IP}/lg/off"
# Cercle (Sol) -> vermell
LED_CIRCLE_ON_URL  = f"http://{ESP32_IP}/lr/on"
LED_CIRCLE_OFF_URL = f"http://{ESP32_IP}/lr/off"

current_shape = None

def get_frame(url):
    try:
        r = requests.get(url, timeout=3)
        if r.status_code == 200:
            return cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR)
    except Exception as e:
        print(f"Error obtenint frame: {e}")
    return None

def detect_sun(frame):
    """
    Detects a bright circular object (the sun).
    Returns (True, contour, cx, cy, radius) or (False, None, 0, 0, 0)

    Strategy (multi-pass, priority order):
      1. Brightness mask  – isolate overexposed/very bright regions
      2. Hough circles    – look for circular shape in bright mask
      3. Contour fallback – if Hough fails, check contour circularity
    """
    h, w = frame.shape[:2]

    # ── 1. Isolate bright regions ─────────────────────────────────────────────
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    # Keep only pixels above brightness threshold (sun is very bright)
    _, bright_mask = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)

    # Also use saturation: sun in daylight is low-saturation white/yellow blob
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    # Low saturation (white/yellow) + high value → sun candidate
    low_sat_bright = cv2.inRange(hsv, (0, 0, 200), (180, 80, 255))

    # Combine both masks
    combined_mask = cv2.bitwise_or(bright_mask, low_sat_bright)

    # Morphological cleanup – close small holes, remove tiny noise
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_CLOSE, kernel)
    combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_OPEN, kernel)

    # ── 2. Hough Circle detection on bright mask ──────────────────────────────
    blurred = cv2.GaussianBlur(combined_mask, (9, 9), 2)
    min_r = int(min(h, w) * 0.02)   # at least 2% of frame
    max_r = int(min(h, w) * 0.48)   # at most ~half frame

    circles = cv2.HoughCircles(
        blurred,
        cv2.HOUGH_GRADIENT,
        dp=1,
        minDist=min(h, w) // 4,
        param1=50,
        param2=15,          # lower = more sensitive (bright blobs are easy)
        minRadius=min_r,
        maxRadius=max_r
    )

    if circles is not None:
        circles = np.uint16(np.around(circles))
        # Pick the circle whose center has the highest brightness
        best = max(circles[0], key=lambda c: int(gray[min(c[1], h-1), min(c[0], w-1)]))
        cx, cy, r = int(best[0]), int(best[1]), int(best[2])
        # Validate: centre must actually be bright
        center_brightness = int(gray[min(cy, h-1), min(cx, w-1)])
        if center_brightness > 180:
            # Build a fake circular contour for drawing
            pts = cv2.ellipse2Poly((cx, cy), (r, r), 0, 0, 360, 5)
            contour = pts.reshape((-1, 1, 2)).astype(np.int32)
            return True, contour, cx, cy, r

    # ── 3. Contour fallback ───────────────────────────────────────────────────
    contours, _ = cv2.findContours(combined_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best_score = 0
    best_data  = None

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < 300:
            continue
        peri = cv2.arcLength(cnt, True)
        if peri == 0:
            continue

        # Circularity: 1.0 = perfect circle
        circularity = (4 * np.pi * area) / (peri * peri)
        if circularity < 0.65:
            continue

        # Check that the region is actually bright
        mask_cnt = np.zeros(gray.shape, dtype=np.uint8)
        cv2.drawContours(mask_cnt, [cnt], -1, 255, -1)
        mean_bright = cv2.mean(gray, mask=mask_cnt)[0]
        if mean_bright < 180:
            continue

        score = circularity * mean_bright * area
        if score > best_score:
            best_score = score
            (cx, cy), r = cv2.minEnclosingCircle(cnt)
            best_data = (cnt, int(cx), int(cy), int(r))

    if best_data:
        cnt, cx, cy, r = best_data
        return True, cnt, cx, cy, r

    return False, None, 0, 0, 0


print("Connecta el teu PC a la xarxa 'ESP32-S3_SAP' (clau: 12345678)")
print("Iniciant detecció del SOL. Prem 'q' per sortir.")
time.sleep(2)

while True:
    frame = get_frame(FRAME_URL)
    if frame is None:
        print("❌ No s'ha pogut obtenir el fotograma. Comprova la connexió WiFi.")
        time.sleep(1)
        continue

    original = frame.copy()
    found, contour, cx, cy, radius = detect_sun(frame)

    detected_shape = "Sun" if found else None

    # ── Draw result ───────────────────────────────────────────────────────────
    if found:
        cv2.circle(original, (cx, cy), radius, (0, 215, 255), 3)       # orange ring
        cv2.circle(original, (cx, cy), 4, (0, 0, 255), -1)             # red centre dot
        cv2.putText(original, f"SOL ({radius}px)", (cx - 40, cy - radius - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 215, 255), 2)

    # ── LED control (same pattern as original) ────────────────────────────────
    if detected_shape != current_shape:
        try:
            requests.get(LED_TRIANGLE_OFF_URL, timeout=0.5)
            requests.get(LED_SQUARE_OFF_URL,   timeout=0.5)
            requests.get(LED_CIRCLE_OFF_URL,   timeout=0.5)
        except:
            pass

        if detected_shape == "Sun":
            print(f"☀️  Sol detectat (r={radius}px, centre=({cx},{cy})) -> LED vermell ON")
            try:
                requests.get(LED_CIRCLE_ON_URL, timeout=0.5)
            except:
                pass
        else:
            print("Cap sol -> tots els LEDs apagats")

        current_shape = detected_shape

    cv2.imshow("ESP32-CAM - Detecció del Sol", cv2.resize(original, (800, 600)))
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cv2.destroyAllWindows()

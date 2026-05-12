import math
import time
from machine import UART

# UART SETUP (Confirmed working configuration)
gps_uart = UART(2, baudrate=9600, tx=17, rx=16)

# ── SOLAR MATH (From J. Matas Slides) ──────────────────────────────────────
def d2r(d): return d * math.pi / 180.0
def r2d(r): return r * 180.0 / math.pi

def get_sun_pos_matas(lat_deg, lon_deg, dn, utc_h, utc_m, utc_s):
    # 1. Declination (delta) [cite: 65, 83]
    # Simple formula: approx 23.45 * sin(...)
    delta = 23.45 * math.sin(d2r(360 * (dn + 284) / 365))
    
    phi = d2r(lat_deg)   # Latitude (phi) [cite: 65, 81]
    delta_r = d2r(delta) # Declination (delta)
    
    # 2. Hour Angle (h) [cite: 66, 82]
    # Solar noon (12:00) is 0°. Each hour is 15°.
    # We calculate Local Solar Time using UTC + Longitude offset
    lst_h = utc_h + utc_m / 60.0 + utc_s / 3600.0 + lon_deg / 15.0
    h_deg = (lst_h - 12.0) * 15.0
    h_r = d2r(h_deg)

    # 3. Elevation (alpha) formula[cite: 62, 84]:
    # sin(alpha) = cos(phi)*cos(delta)*cos(h) + sin(phi)*sin(delta)
    sin_alpha = (math.cos(phi) * math.cos(delta_r) * math.cos(h_r) + 
                 math.sin(phi) * math.sin(delta_r))
    alpha_r = math.asin(max(-1.0, min(1.0, sin_alpha)))
    alpha = r2d(alpha_r)
    
    # 4. Azimuth (theta_z) formula[cite: 60, 79]:
    # cos(theta_z) = [cos(phi)*sin(delta) - cos(h)*sin(phi)*cos(delta)] / cos(alpha)
    num = (math.cos(phi) * math.sin(delta_r) - math.cos(h_r) * math.sin(phi) * math.cos(delta_r))
    den = math.cos(alpha_r)
    
    # Safety check for division by zero (sun at Zenith)
    if abs(den) < 1e-6:
        theta_z = 0.0
    else:
        cos_theta_z = num / den
        theta_z = r2d(math.acos(max(-1.0, min(1.0, cos_theta_z))))
    
    # Direction correction: if hour angle is positive (afternoon), 
    # the sun is in the West[cite: 43, 44].
    if h_deg > 0:
        theta_z = 360 - theta_z
        
    return alpha, theta_z

# ── GPS PARSER ──────────────────────────────────────────────────────────────
def process_gps_line(line):
    try:
        if line.startswith('$GPRMC'):
            p = line.split(',')
            if len(p) > 9 and p[2] == 'A':
                # Parse Time, Date, and Location
                t, d = p[1], p[9]
                hh, mm, ss = int(t[0:2]), int(t[2:4]), float(t[4:])
                lat = (int(float(p[3])/100)) + (float(p[3])%100)/60 * (1 if p[4]=='N' else -1)
                lon = (int(float(p[5])/100)) + (float(p[5])%100)/60 * (1 if p[6]=='E' else -1)
                
                # Use April 28 (dn = 118)
                elev, azim = get_sun_pos_matas(lat, lon, 118, hh, mm, ss)
                
                print(f"\n--- SOLAR DATA (MATAS REF) ---")
                print(f"Location: {lat:.4f}, {lon:.4f}")
                print(f"Elevation (alpha): {elev:.2f}°")
                print(f"Azimuth (theta_z): {azim:.2f}°")
    except:
        pass

# ── MAIN LOOP ───────────────────────────────────────────────────────────────
print("Reading GPS...")
buffer = ""
while True:
    if gps_uart.any():
        chunk = gps_uart.read().decode('utf-8', 'ignore')
        buffer += chunk
        if "\n" in buffer:
            lines = buffer.split("\n")
            for i in range(len(lines) - 1):
                process_gps_line(lines[i].strip())
            buffer = lines[-1]
    time.sleep(0.1)

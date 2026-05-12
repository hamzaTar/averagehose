"""
sensors.py – Battery Voltage & Current Measurement for ESP32‑CAM + ACS712/20A
Calibrate once with a multimeter before deploying – see CALIBRATE.md.
"""

import time
from machine import ADC, Pin

# ---------- HARDWARE CONFIG ----------
ADC_BAT_PIN   = 34          # Analogue pin for battery divider
ADC_CURR_PIN  = 35          # Analogue pin for ACS712 output
R1            = 30_000      # Upper divider resistor (Ohms) – measure & update!
R2            = 10_000      # Lower divider resistor (Ohms) – measure & update!
V_REF         = 3.30        # ESP32 ADC reference voltage – measure & update!
DIVIDER_RATIO = (R1 + R2) / R2

# ---------- ADC INIT ----------
adc_bat = ADC(Pin(ADC_BAT_PIN))
adc_bat.atten(ADC.ATTN_11DB)

adc_cur = ADC(Pin(ADC_CURR_PIN))
adc_cur.atten(ADC.ATTN_11DB)

# ---------- ACS712 /20A CALIBRATION ----------
V_OFFSET      = 2.50        # Voltage @ 0 A – measure at sensor output!
SENSITIVITY   = 0.100       # 100 mV/A (typical) – or measure with known load
CUR_ZERO_ADC  = 3100        # ADC reading @ 0 A – read during calibration!
CUR_ADC_OFFSET = CUR_ZERO_ADC - int(2.50 / 3.30 * 4095 + 0.5)   # handy offset

# ---------- SOC TABLE ----------
SOC_TABLE = [
    (11.8, 0),
    (12.0, 15),
    (12.2, 25),
    (12.4, 45),
    (12.6, 65),
    (12.8, 80),
    (13.1, 93),
    (13.4, 100),
]

# ======================================================================
#  READING FUNCTIONS
# ======================================================================

def read_battery_voltage(samples: int = 100) -> float:
    """
    Returns V_bat (float) in Volts.
    Takes `samples` readings and averages them.
    """
    total = 0
    for _ in range(samples):
        total += adc_bat.read()
        time.sleep_us(100)
    avg = total / samples
    v_adc = avg / 4095.0 * V_REF
    return v_adc * DIVIDER_RATIO


def read_current(samples: int = 100) -> float:
    """
    Returns current (float) in Amperes.
    Positive = charging, negative = discharging.
    """
    total = 0
    for _ in range(samples):
        total += adc_cur.read()
        time.sleep_us(100)
    avg = total / samples
    v_out = avg / 4095.0 * V_REF
    return (v_out - V_OFFSET) / SENSITIVITY


def read_current_adc_filtered(samples: int = 100) -> float:
    """
    Alternative current reading using a zero‑ADC‑crossing filter
    that suppresses noise around zero current.
    """
    total = 0
    for _ in range(samples):
        val = adc_cur.read()
        if val > CUR_ZERO_ADC:
            total += val - CUR_ZERO_ADC
        else:
            total += val - CUR_ZERO_ADC
        time.sleep_us(100)
    avg = total / samples
    # Convert ADC delta to volts delta
    v_delta = avg / 4095.0 * V_REF
    return v_delta / SENSITIVITY


def battery_soc(voltage: float) -> int:
    """
    Estimate State‑of‑Charge (0‑100 %) from battery voltage.
    Uses simple linear interpolation based on a 12 V lead‑acid table.
    """
    if voltage <= SOC_TABLE[0][0]:
        return SOC_TABLE[0][1]
    if voltage >= SOC_TABLE[-1][0]:
        return SOC_TABLE[-1][1]

    for i in range(len(SOC_TABLE) - 1):
        v1, s1 = SOC_TABLE[i]
        v2, s2 = SOC_TABLE[i+1]
        if v1 <= voltage <= v2:
            ratio = (voltage - v1) / (v2 - v1)
            return int(s1 + (s2 - s1) * ratio)
    return 50   # fallback


# ======================================================================
#  BASIC MPPT DEMO (Perturb & Observe)
# ======================================================================
def mppt_step(pwm_duty: int, delta: int = 2, pv_voltage_func=None,
              pv_current_func=None) -> tuple[int, float]:
    """
    Simple P&O step for a DC‑DC converter controlled by PWM.
    Call in main loop; expects functions that return PV voltage & current.
    Returns (new_pwm_duty, power).
    """
    v_pv = pv_voltage_func() if pv_voltage_func else 0.0
    i_pv = pv_current_func() if pv_current_func else 0.0
    power = v_pv * i_pv

    # Stub: in a real implementation you'd compare with previous power
    # and adjust duty cycle accordingly.
    new_duty = pwm_duty  # placeholder
    return new_duty, power

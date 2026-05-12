# Batery & Current Sensor Calibration Guide
## What You Need
* Multimeter (DC volts, DC amps)
* Fully charged 12 V battery (or stable power supply)
* Known resistive load (e.g. 12 V halogen bulb ~2‑4 A)
* USB cable + Thonny (to run the calibration script)

## 1. Find Your Real V_REF
1) Power the ESP32‑CAM normally (5 V pin).
2) Measure the voltage between the **3.3 V pin** and **GND** with your multimeter.
3) Write that value as `V_REF` in `sensors.py` (e.g. `V_REF = 3.27`).
   → If you can’t measure it, leave 3.30 and skip to step 2.

## 2. Calibrate the Battery Divider
*Requirement: you must know two different true battery voltages.*
a) Measure the battery voltage directly with your multimeter → `V_bat_true`.
b) Run `read_battery_voltage()` once and note the raw average ADC value.
c) Calculate the **real ratio**:
   > **ratio = V_bat_true / (adc_avg / 4095 * V_REF)**
d) Repeat steps a–c at a different battery state (e.g. half‑charged vs. full).
e) Take the **average of the two ratios** and store it as `DIVIDER_RATIO`.
   → You no longer need to update R1,R2 – the ratio replaces them directly.

## 3. Calibrate the ACS712 /20A
a) **Zero‑current test**: disconnect all loads → read `adc_cur.read()` 200×,
   average it → write that number as `CUR_ZERO_ADC`.
   Measure the ACS712 output voltage (pin OUT) → write as `V_OFFSET`.
b) **Known‑current test**: connect a known resistive load in series with your
   multimeter (DC Amps mode). Read the current on the multimeter (`I_true`).
   At the same time, note the average ADC value.
   Compute sensitivity:
   > **SENSITIVITY = ((adc_avg / 4095 * V_REF) – V_OFFSET) / I_true**
c) If you can’t do the known‑current test, use the datasheet typical value
   (0.100 V/A) and rely on the zero‑offset calibration only – this will be
   accurate enough for MPPT.

## 4. Verify Everything
Run this snippet in Thonny **after** updating `sensors.py`:
```python
import sensors
print("Voltage :", sensors.read_battery_voltage(), "V")
print("Current :", sensors.read_current(), "A")
print("SoC     :", sensors.battery_soc(sensors.read_battery_voltage()), "%")

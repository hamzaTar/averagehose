# test_sensors.py
import time
import sensors_prebatt_m

print("Battery & Current Sensor Test")
print("==============================")
print("Make sure sensors.py has been calibrated (V_REF, DIVIDER_RATIO, etc.)\n")

while True:
    # Read raw ADC values (you can also add adc_bat.read() directly)
    raw_bat = sensors.adc_bat.read()
    raw_cur = sensors.adc_cur.read()

    # Calibrated values
    v_bat = sensors.read_battery_voltage()
    i_cur = sensors.read_current()
    soc = sensors.battery_soc(v_bat)

    print("-----------------------------")
    print(f"RAW ADC  Battery: {raw_bat:4d}   Current: {raw_cur:4d}")
    print(f"Battery  {v_bat:.2f} V   SoC: {soc:3d} %")
    print(f"Current  {i_cur:+.2f} A  (negative = discharging)")

    time.sleep(1)

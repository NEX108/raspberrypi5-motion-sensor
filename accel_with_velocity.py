# Datei: accel_velocity_autocal.py
import time
import json
from pathlib import Path

try:
    import smbus2 as smbus
except ImportError:
    import smbus

# --- Konstanten ---
MPU_ADDRS = (0x68, 0x69)
REG_PWR_MGMT_1   = 0x6B
REG_SMPLRT_DIV   = 0x19
REG_CONFIG       = 0x1A
REG_ACCEL_CFG    = 0x1C
REG_WHO_AM_I     = 0x75
REG_ACCEL_XOUT_H = 0x3B

ACC_LSB_PER_G = 16384.0
G = 9.81
OFFSETS_FILE = Path("mpu6050_offsets.json")

# Kalibrier-Parameter
CALIB_SAMPLES = 250   # ~2 s bei ~125 Hz
GSIGN_SAMPLES = 80    # kurze Mittelung für Grav.-Richtung

bus = smbus.SMBus(1)

def read_word_2c(addr, reg):
    hi = bus.read_byte_data(addr, reg)
    lo = bus.read_byte_data(addr, reg + 1)
    v = (hi << 8) | lo
    if v & 0x8000:
        v = -((0xFFFF - v) + 1)
    return v

def find_addr():
    for a in MPU_ADDRS:
        try:
            who = bus.read_byte_data(a, REG_WHO_AM_I)
            if who in (0x68, 0x69):
                return a
        except OSError:
            pass
    raise RuntimeError("MPU-6050 nicht gefunden.")

def init_mpu(addr):
    # Soft-Reset
    bus.write_byte_data(addr, REG_PWR_MGMT_1, 0x80)
    time.sleep(0.05)
    # Clock: X-Gyro PLL, Sleep aus
    bus.write_byte_data(addr, REG_PWR_MGMT_1, 0x01)
    time.sleep(0.05)
    # ~125 Hz + DLPF ~44 Hz, ±2g
    bus.write_byte_data(addr, REG_SMPLRT_DIV, 7)
    bus.write_byte_data(addr, REG_CONFIG, 0x03)
    bus.write_byte_data(addr, REG_ACCEL_CFG, 0x00)
    time.sleep(0.05)

def read_accel_raw(addr):
    ax = read_word_2c(addr, REG_ACCEL_XOUT_H)
    ay = read_word_2c(addr, REG_ACCEL_XOUT_H + 2)
    az = read_word_2c(addr, REG_ACCEL_XOUT_H + 4)
    return ax, ay, az

def raw_to_mps2(x, y, z):
    return (x/ACC_LSB_PER_G*G, y/ACC_LSB_PER_G*G, z/ACC_LSB_PER_G*G)

def save_offsets(offsets):
    OFFSETS_FILE.write_text(json.dumps(offsets, indent=2))

def load_offsets():
    if OFFSETS_FILE.exists():
        return json.loads(OFFSETS_FILE.read_text())
    return None

def calibrate(addr):
    """
    Ermittelt Roh-Offsets so, dass X/Y ~ 0 g, Z ~ ±1 g im Stillstand.
    Sensor/Fahrzeug währenddessen NICHT bewegen.
    """
    print("Kalibriere (~2 s)… bitte NICHT bewegen.")
    ax_sum = ay_sum = az_sum = 0
    for _ in range(CALIB_SAMPLES):
        ax, ay, az = read_accel_raw(addr)
        ax_sum += ax; ay_sum += ay; az_sum += az
        time.sleep(0.008)  # ~125 Hz

    ax0 = ax_sum / CALIB_SAMPLES
    ay0 = ay_sum / CALIB_SAMPLES
    az0 = az_sum / CALIB_SAMPLES

    # Erwartete Z: +1g oder -1g je nach Einbaulage
    expected_z_raw = ACC_LSB_PER_G if az0 >= 0 else -ACC_LSB_PER_G

    offsets = {
        "ax": ax0,
        "ay": ay0,
        # so, dass nach Abzug Z≈±1g bleibt
        "az": az0 - expected_z_raw
    }
    print("Kalibrierung fertig. Offsets:", {k: round(v,1) for k,v in offsets.items()})
    return offsets

def determine_gravity_sign(addr, offsets):
    """
    Bestimmt, ob +Z oder -Z der Schwerkraft entspricht (nach Offset-Abzug),
    indem kurz gemittelt wird.
    """
    s = 0.0
    for _ in range(GSIGN_SAMPLES):
        rx, ry, rz = read_accel_raw(addr)
        ax, ay, az = raw_to_mps2(
            rx - offsets["ax"],
            ry - offsets["ay"],
            rz - offsets["az"]
        )
        s += az
        time.sleep(0.008)
    az_mean = s / GSIGN_SAMPLES
    return 1.0 if az_mean >= 0 else -1.0  # +1 => Grav. nach +Z, -1 => nach -Z

def main():
    addr = find_addr()
    init_mpu(addr)

    offsets = load_offsets()
    if offsets is None:
        offsets = calibrate(addr)
        save_offsets(offsets)
    else:
        print("Offsets geladen:", {k: round(v,1) for k,v in offsets.items()})

    print("Bestimme Gravitationsrichtung… kurz NICHT bewegen.")
    gsign = determine_gravity_sign(addr, offsets)
    g_z = gsign * G
    print("OK. Messung startet. Strg+C zum Beenden\n")

    vx = vy = vz = 0.0
    last_t = time.time()

    while True:
        now = time.time()
        dt = now - last_t
        if dt <= 0:
            dt = 1e-3
        last_t = now

        rx, ry, rz = read_accel_raw(addr)
        ax, ay, az = raw_to_mps2(
            rx - offsets["ax"],
            ry - offsets["ay"],
            rz - offsets["az"]
        )

        # Gravitation entlang Z abziehen (auf Basis der gemessenen Richtung)
        az_lin = az - g_z

        # Geschwindigkeit integrieren (einfach, ohne Fusion)
        vx += ax * dt
        vy += ay * dt
        vz += az_lin * dt

        # Ausgabe: 2 Zeilen pro Messung (wie gewünscht)
        print(f"X(Vorwärts/Rückwärts): {ax:+.2f} m/s² | "
              f"Y(Links/Rechts): {ay:+.2f} m/s² | "
              f"Z(Hoch/Runter): {az_lin:+.2f} m/s²")
        print(f"X(Vorwärts/Rückwärts): {vx:+.2f} m/s | "
              f"Y(Links/Rechts): {vy:+.2f} m/s | "
              f"Z(Hoch/Runter): {vz:+.2f} m/s\n")

        time.sleep(0.2)

if __name__ == "__main__":
    main()


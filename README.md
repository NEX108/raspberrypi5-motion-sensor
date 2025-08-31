# accel-velocity-mpu6050 (GY-521) on Raspberry Pi 5 (Ubuntu 24.04)

A small Python script that reads a **GY-521 (MPU-6050)** via **I²C** on a Raspberry Pi 5, performs **automatic calibration** at startup, and then continuously outputs **accelerations (m/s²)** and the **integrated velocities (m/s)** in a two-line layout:

```
X(Forward/Backward): +0.45 m/s² | Y(Left/Right): +0.59 m/s² | Z(Up/Down): -10.76 m/s²
X(Forward/Backward): +0.12 m/s  | Y(Left/Right): +0.05 m/s  | Z(Up/Down): -0.01 m/s
```

---

## Table of Contents

- [Requirements](#requirements)  
- [Wiring](#wiring)  
- [Prepare Ubuntu 24.04](#prepare-ubuntu-2404)  
- [Clone Repository](#clone-repository)  
- [Installation](#installation)  
- [Run & Usage](#run--usage)  
- [How Calibration Works](#how-calibration-works)  
- [Drift Reduction Tips](#drift-reduction-tips)  
- [Troubleshooting](#troubleshooting)  
- [FAQ](#faq)  

---

## Requirements

- **Raspberry Pi 5** running **Ubuntu 24.04** (server or desktop)  
- **GY-521** (MPU-6050 breakout)  
- Jumper cables (M–F)  
- Python 3 (preinstalled on Ubuntu 24.04)  

---

## Wiring

GY-521 → Raspberry Pi 5 GPIO header:

| GY-521 Pin | Raspberry Pi 5 | Note |
|------------|----------------|------|
| **VCC**    | **5V**         | GY-521 includes regulator & level shifters → 5V safe |
| **GND**    | **GND**        | Common ground |
| **SDA**    | **GPIO 2 (SDA1)** | I²C data |
| **SCL**    | **GPIO 3 (SCL1)** | I²C clock |
| **AD0**    | (floating/LOW) | Address **0x68**; HIGH → **0x69** |

---

## Prepare Ubuntu 24.04

### 1) Enable I²C

```bash
sudo apt update
sudo apt install -y raspi-config
sudo raspi-config
```

- Go to **Interface Options → I2C → Enable**  
- Reboot if prompted  

> Alternative: edit `/boot/firmware/config.txt` to include:  
> ```
> dtparam=i2c_arm=on
> # optional slower bus (more stable):
> # dtparam=i2c_arm_baudrate=100000
> ```

### 2) Add user to I²C group (no `sudo` needed)

```bash
sudo adduser $USER i2c
# log out/in or reboot
```

---

## Clone Repository

```bash
cd ~
git clone https://github.com/<your-user>/<your-repo>.git
cd <your-repo>
```

*(Replace `<your-user>` / `<your-repo>` with your GitHub username and repo name.)*

---

## Installation

Ubuntu 24.04 protects system Python (PEP 668). Use **APT packages** (recommended) or a **virtual environment**.

### Option A — System-wide (recommended)

```bash
sudo apt update
sudo apt install -y python3-smbus python3-smbus2 i2c-tools
```

### Option B — Virtual Environment

```bash
sudo apt install -y python3-venv i2c-tools
python3 -m venv .venv
source .venv/bin/activate
pip install smbus2
```

---

## Run & Usage

1) **Check I²C device:**

```bash
i2cdetect -y 1
```

Expected: `0x68` (or `0x69` if AD0 is HIGH).

2) **Run script** (auto-calibration + measurement):

```bash
python3 accel_velocity_autocal.py
```

- Place sensor/car **still for ~2 seconds** (calibration & gravity detection).  
- Then it will continuously output two lines:  
  - Line 1: **Accelerations (m/s²)** in car axes  
  - Line 2: **Velocities (m/s)** integrated from accelerations  

**Files created:**  
- `accel_velocity_autocal.py` – main script  
- `mpu6050_offsets.json` – calibration file saved on first run  

**Stop:** `Ctrl+C`

---

## How Calibration Works

- Collects ~**250 samples** while still.  
- Offsets chosen so that **X≈0 g**, **Y≈0 g**, **Z≈±1 g** (depending on orientation).  
- Determines **gravity direction** (±Z) and subtracts g accordingly.  
- Offsets are saved in `mpu6050_offsets.json` for reuse.  

---

## Drift Reduction Tips

- Pure accelerometer integration → **drift inevitable**.  
- Simple fixes:  
  - Add **deadbands** (ignore small residuals).  
  - Use **zero-velocity updates** (reset velocity to 0 when clearly at rest).  
- For better results:  
  - Use **IMU fusion** (e.g., Madgwick/Mahony) for orientation & gravity compensation.  
  - Add external references (wheel encoders, GPS).  

---

## Troubleshooting

**“Remote I/O error (121)” at startup**  
- Check wiring (VCC, GND, SDA=GPIO2, SCL=GPIO3).  
- Run `i2cdetect -y 1` → expect `0x68`/`0x69`.  
- Reload I²C driver:  
  ```bash
  sudo modprobe -r i2c_bcm2835
  sudo modprobe i2c_bcm2835
  ```
- Power-cycle sensor (unplug/replug).  

**`i2cdetect` shows nothing**  
- Enable I²C in `raspi-config`.  
- Check solder joints, wires, breadboard.  

**Wrong address**  
- AD0=HIGH → `0x69`. Script automatically tries both.  

**PEP 668: `externally-managed-environment`**  
- Use APT (`python3-smbus2`) or venv.  

**Z ≈ −9.8 m/s² while still**  
- Sensor mounted upside down → fine. Calibration handles direction.  

**Velocities drift away**  
- Normal for raw integration. Use zero-velocity reset or external references.  

---

## FAQ

**Units printed?**  
- Line 1: **m/s²** (accelerations)  
- Line 2: **m/s** (velocities)  

**VCC 5V or 3.3V?**  
- Use **5V**. GY-521 has regulator + level shifting.  

**Scaling factor?**  
- ±2 g → **16,384 LSB/g**, 1 g ≈ 9.81 m/s².  

**Recalibration?**  
- Delete `mpu6050_offsets.json` and restart script.  

---

Happy hacking 🚀

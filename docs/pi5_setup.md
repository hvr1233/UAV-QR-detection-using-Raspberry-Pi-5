# Raspberry Pi 5 setup

Steps to bring up the camera and the autopilot link. Camera overlay names and defaults change between OS images,
so check them against the Arducam and Raspberry Pi docs for your module and release.

## 1. OS and packages

Raspberry Pi OS (Bookworm, 64-bit) on the Pi 5.

```bash
sudo apt update && sudo apt install -y python3-picamera2 python3-opencv libzbar0 python3-venv
python3 -m venv --system-site-packages .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Arducam 64MP autofocus camera

- Add the overlay for the 64MP module in `/boot/firmware/config.txt` (use the `dtoverlay=` line from Arducam's docs for your module and the Pi 5 camera port), then reboot.
- Check that it is detected and focuses:

```bash
rpicam-hello --list-cameras
rpicam-hello -t 5000 --autofocus-mode continuous
```

- Do not stream at the full 64MP. QR decoding does not need it and the frame rate collapses. Pick a lower mode (the example config uses 1920x1080 at 30 fps) and write down what you used.

## 3. UART link to the Pixhawk

- Enable the serial port without a login shell: `sudo raspi-config`, Interface Options, Serial Port. On the Pi 5 the header UART on GPIO14/15 appears as `/dev/ttyAMA0`. If it is missing after a reboot, check the UART overlay name for your OS image in the Raspberry Pi docs, and confirm with `ls -l /dev/ttyAMA0`.
- Add your user to the `dialout` group (`sudo usermod -aG dialout $USER`, then log out and in) so the port opens without sudo.
- Wire Pi TX/RX/GND to a Pixhawk TELEM port (TX to RX, RX to TX, common ground). Power the Pi from its own regulator, not from the Pixhawk port. Pin details are in [wiring.md](wiring.md).
- On the autopilot set that port's `SERIALx_PROTOCOL` to MAVLink 2 and `SERIALx_BAUD` to match `mavlink.baud`.
- Check the link before flying:

```bash
python3 - <<'PY'
from pymavlink import mavutil
m = mavutil.mavlink_connection("/dev/ttyAMA0", baud=921600)
print(m.wait_heartbeat(timeout=10))
PY
```

## 4. Bench test the camera and detector

No autopilot needed.

```bash
cp config.example.yaml config.yaml
python -m src.main --config config.yaml --bench 30
```

Hold a printed QR code at different distances and angles. Make one with
`python tools/make_test_qr.py PAYLOAD-A1 media/payload_a1.png`. The summary line at the end of the run (frames,
detection rate, mean latency, FPS) is the data for the README results table.

## 5. Before any flight

- Test the release servo on the ground with propellers removed.
- Rehearse the pilot override: switch out of AUTO during a scan and confirm the Pi stops acting.
- Run the unit tests: `python -m pytest -q`.

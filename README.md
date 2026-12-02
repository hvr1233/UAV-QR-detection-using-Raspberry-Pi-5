# Onboard QR Code Detection for a Semi-Autonomous Quadcopter

A Raspberry Pi 5 with an Arducam 64MP autofocus camera rides on our competition quadcopter. At the delivery
waypoint it holds the drone in LOITER, reads a QR code, releases the payload if the code is on an allow-list, and
sends the drone back to AUTO. Built for the National Drone Grand Prix 2026 and SAE ADDC.

Author: Harshavardhana Venkatraman, Department of Mechanical Engineering, SRM Institute of Science and Technology, Chennai.

![Demo flight preview](media/demo_preview.gif)

## Status

This repository is a reference implementation of the pipeline from our ADDC 2026 design report (OpenCV + ZBar
QR check, MAVLink mission pause, servo payload release). It is not the exact script flown on competition day, and
it has not been run on the drone yet. The delivery logic is unit-tested against a simulated camera and flight
controller (`tests/`). The results table below stays empty until I have bench and flight numbers.

## What it does

1. The Pixhawk flies the mission in `AUTO`. Camera and detector stay off.
2. At the delivery waypoint the Pi switches the autopilot to `LOITER` to hold position.
3. The camera starts and scans. A code only counts if its text is on the allow-list, and it has to be read on
   several consecutive scans (debounce) before anything moves.
4. On success the Pi opens the release servo, waits, closes it and switches back to `AUTO`. With no valid code it
   never releases, and by default it resumes the mission.
5. If the pilot changes the flight mode at any point, the Pi stops acting.

More detail and diagrams: [docs/architecture.md](docs/architecture.md)

## Hardware

| Part | Model |
|---|---|
| Companion computer | Raspberry Pi 5, 8 GB |
| Camera | Arducam 64MP autofocus |
| Flight controller | Pixhawk 2.4.8 (ArduPilot Copter) |
| GPS | Radiolink SE100 |
| Rangefinder | Benewake TFmini-S LiDAR |
| Telemetry | 433 MHz radio telemetry kit |
| RC | FlySky FS-i6X with FS-iA10B receiver |
| Pi to Pixhawk | MAVLink 2 over the Pi 5 header UART, `/dev/ttyAMA0` at 921600 baud (see `config.example.yaml`) |

Wiring notes: [docs/wiring.md](docs/wiring.md)

## Software

Raspberry Pi OS (Bookworm), Python 3, Picamera2 / libcamera, OpenCV, ZBar (pyzbar), pymavlink.
Setup steps: [docs/pi5_setup.md](docs/pi5_setup.md)

```bash
pip install -r requirements.txt                      # see the header of that file for the apt packages on the Pi
cp config.example.yaml config.yaml                   # set waypoint, servo channel, allowed QR contents
python -m src.main --config config.yaml --bench 30   # camera and detector only, no autopilot
python -m src.main --config config.yaml              # mission mode
python -m pytest -q                                  # logic tests, no hardware needed
```

## Repository layout

```
config.example.yaml  every setting with its default (matches src/config.py)
requirements.txt     Python dependencies, apt notes for the Pi
src/
  camera.py        Picamera2 (Pi) / OpenCV (laptop) capture, autofocus control
  qr_detector.py   ZBar with OpenCV fallback, CLAHE retry on hard frames
  mavlink_link.py  mode changes, servo command, status text, waypoint events
  mission.py       delivery state machine (pause, check code, release, resume)
  config.py        typed YAML config
  logger.py        CSV event log
  main.py          CLI: mission mode and --bench mode
tests/             state machine and detector tests with fakes
tools/             decode_image.py, make_test_qr.py
docs/              architecture, Pi 5 setup, wiring
media/             demo preview
LICENSE            MIT
```

## Results

Not measured yet. `--bench` on the Pi writes a CSV to `logs/`, and these numbers will come from there:

| Metric | Value |
|---|---|
| Capture resolution / FPS | not measured |
| Autofocus mode | not measured |
| Detector backend | not measured |
| Mean detection latency | not measured |
| Detection rate by distance and lighting | not measured |
| Max reliable scan distance | not measured |
| Flight test: authenticated drops | not measured |

## Competition

- 1st place, National Drone Grand Prix 2026
- Participated in SAE ADDC (team Aeronexis, SRM Institute of Science and Technology, Ramapuram)

## My role

Vice Captain and pilot (flight operations and UAV tuning) on a team project. My work covered ESC tuning, flight
controller calibration, QR-based detection and its flight application, CAD frame design iterations, and payload
transport and release testing.

## Next steps

- Run on the drone and publish measured results
- Use the detected QR position to correct hover position before release
- Test low light and fast motion
- Optional GPIO-driven release for setups where the servo is on the Pi instead of the autopilot

## Limitations

- Not flight-validated. Do ground tests with propellers removed before any flight.
- The waypoint number, servo channel and PWM values in `config.example.yaml` are the ones from my bench setup. Set them to match your mission and wiring.

## License

MIT, see [LICENSE](LICENSE).

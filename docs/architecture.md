# Architecture

The Pixhawk handles stabilisation, navigation and failsafes. The Raspberry Pi is a companion computer: it does
the vision and decides when to pause, release and resume.

```mermaid
flowchart LR
    CAM[Arducam 64MP AF] -->|CSI, Picamera2| PI[Raspberry Pi 5<br/>OpenCV / ZBar]
    PI -->|MAVLink over UART<br/>mode change, DO_SET_SERVO, STATUSTEXT| FC[Pixhawk 2.4.8<br/>ArduPilot Copter]
    FC -->|MISSION_ITEM_REACHED, HEARTBEAT| PI
    FC --> ESC[ESCs + motors]
    FC --> SRV[Release servo]
    RC[RC transmitter] -->|manual override| FC
```

## Delivery sequence

```mermaid
stateDiagram-v2
    [*] --> Cruise: mission in AUTO, camera off
    Cruise --> CheckMode: MISSION_ITEM_REACHED (delivery waypoint)
    CheckMode --> Aborted: not in AUTO (pilot flying)
    CheckMode --> Pausing: in AUTO
    Pausing --> Aborted: LOITER not confirmed
    Pausing --> Scanning: LOITER confirmed, camera on
    Scanning --> Aborted: mode changed (pilot override)
    Scanning --> Release: allow-listed code seen on N consecutive scans
    Scanning --> Timeout: scan timeout
    Release --> Resume: servo open, hold, close
    Timeout --> Resume: if resume_on_timeout
    Resume --> [*]: back to AUTO
    Aborted --> [*]: Pi does nothing further
```

## Design choices

- **Scan only at the delivery point.** Camera and detector are off during cruise, which saves CPU, power and heat on the Pi.
- **Allow-list, not any QR.** A code only authorises a drop if its text is in `expected_payload_ids`. The program refuses to start with an empty list, and it checks this before opening the serial port.
- **Debounce.** The same valid code must decode on `confirm_frames` consecutive scans before the servo moves, so one bad frame cannot trigger a release.
- **Pilot always wins.** The Pi only changes mode when the autopilot is in AUTO, and it stops touching anything as soon as the mode changes under it.
- **Fail safe.** No valid code means no release. By default the mission then resumes.
- **Logged.** Every event goes to a CSV in `logs/`. Bench mode records detection latency and FPS, mission mode records the latency of each valid read.
- **Testable.** The state machine only needs a small camera / detector / flight controller interface, so `tests/` runs it with fakes.

## Open items

- Release servo wiring: the code sends `MAV_CMD_DO_SET_SERVO` to an autopilot output. If the servo ends up on a Pi GPIO pin, replace `FlightController.release_payload`.
- Delivery waypoint number, servo channel and PWM values in the example config come from my bench setup. Change them for your mission and release mechanism.

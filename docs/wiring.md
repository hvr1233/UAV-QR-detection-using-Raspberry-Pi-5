# Wiring

Only the Pi to Pixhawk link and the release servo are covered here. Check every connection against your own
board revision before powering up.

## Pi 5 to Pixhawk 2.4.8 (MAVLink)

Pi header UART (`/dev/ttyAMA0`) to a Pixhawk TELEM port. Both sides are 3.3 V logic.

| Pi 5 header | Pixhawk TELEM |
|---|---|
| GPIO14 / TXD (pin 8) | RX |
| GPIO15 / RXD (pin 10) | TX |
| GND (pin 6) | GND |

- Leave the Pixhawk 5 V pin unconnected. The Pi has its own regulator.
- Set `SERIALx_PROTOCOL` = 2 (MAVLink 2) and `SERIALx_BAUD` = 921 for that port (921600 baud) to match `mavlink.baud`.

## Camera

Arducam 64MP on a Pi 5 CSI port. The Pi 5 connector is the small 22-pin type, so a 15-pin module needs the
matching adapter cable. Power the Pi off before plugging or unplugging the ribbon.

## Release servo

The code sends `MAV_CMD_DO_SET_SERVO`, so the servo plugs into a Pixhawk output, not the Pi.

- Default is channel 9 (AUX1, `SERVO9`). Set `mavlink.release_servo_channel` to whatever output you use.
- Set that output's `SERVOx_FUNCTION` to 0 (disabled) so the autopilot does not drive it itself.
- The Pixhawk 2.4.8 does not power the servo rail. Feed the rail from a BEC or the power module's supply, and keep grounds common.
- Closed and open pulse widths are `release_pwm_closed` (1100 us) and `release_pwm_open` (1900 us). Adjust to your release mechanism and test it on the bench first.

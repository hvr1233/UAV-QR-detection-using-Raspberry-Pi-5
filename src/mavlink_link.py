"""MAVLink link to the Pixhawk (ArduPilot Copter).

The Pi only changes flight mode, moves the release servo and sends status text.
Stabilisation and failsafes stay on the Pixhawk.
"""
from __future__ import annotations

import time
from typing import Optional

from pymavlink import mavutil

from .config import MavlinkConfig


class FlightController:
    def __init__(self, cfg: MavlinkConfig):
        self.cfg = cfg
        self._m = mavutil.mavlink_connection(
            cfg.port, baud=cfg.baud,
            source_system=1, source_component=mavutil.mavlink.MAV_COMP_ID_ONBOARD_COMPUTER)
        self._mode: Optional[str] = None
        self._id_to_name: dict[int, str] = {}      # filled in connect() once the vehicle type is known
        self._reached: list[int] = []

    def connect(self, timeout: float = 30.0) -> None:
        if self._m.wait_heartbeat(timeout=timeout) is None:
            raise TimeoutError("No heartbeat from autopilot: check wiring, port, baud and SERIALx_PROTOCOL")
        self._id_to_name = {v: k for k, v in self._m.mode_mapping().items()}

    def _handle(self, msg) -> None:
        kind = msg.get_type()
        # Only the autopilot's heartbeat carries the flight mode; GCS and companion heartbeats are ignored.
        if kind == "HEARTBEAT" and msg.autopilot != mavutil.mavlink.MAV_AUTOPILOT_INVALID:
            self._mode = self._id_to_name.get(msg.custom_mode, f"MODE_{msg.custom_mode}")
        elif kind == "MISSION_ITEM_REACHED":
            self._reached.append(msg.seq)

    def _drain(self) -> None:
        while True:
            msg = self._m.recv_match(blocking=False)
            if msg is None:
                return
            self._handle(msg)

    def get_mode(self) -> Optional[str]:
        self._drain()
        return self._mode

    def wait_waypoint_reached(self, seq: int, timeout: Optional[float] = None) -> bool:
        deadline = None if timeout is None else time.monotonic() + timeout
        while deadline is None or time.monotonic() < deadline:
            msg = self._m.recv_match(blocking=True, timeout=0.5)
            if msg is not None:
                self._handle(msg)
            if seq in self._reached:
                return True
        return False

    def set_mode(self, name: str, timeout: Optional[float] = None) -> bool:
        """Request a flight mode and wait for a heartbeat that confirms it."""
        timeout = self.cfg.mode_confirm_timeout_s if timeout is None else timeout
        mapping = self._m.mode_mapping()
        if name not in mapping:
            raise ValueError(f"Unknown mode {name}; available: {sorted(mapping)}")
        self._m.mav.set_mode_send(self._m.target_system,
                                  mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, mapping[name])
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            msg = self._m.recv_match(blocking=True, timeout=0.5)
            if msg is not None:
                self._handle(msg)
            if self._mode == name:
                return True
        return False

    def release_payload(self, open_: bool) -> None:
        """Drive the release servo to its open or closed PWM via MAV_CMD_DO_SET_SERVO."""
        pwm = self.cfg.release_pwm_open if open_ else self.cfg.release_pwm_closed
        self._m.mav.command_long_send(
            self._m.target_system, self._m.target_component,
            mavutil.mavlink.MAV_CMD_DO_SET_SERVO, 0,
            self.cfg.release_servo_channel, pwm, 0, 0, 0, 0, 0)

    def statustext(self, text: str) -> None:
        """Message for the ground station log. STATUSTEXT is limited to 50 characters."""
        self._m.mav.statustext_send(mavutil.mavlink.MAV_SEVERITY_INFO, text[:50].encode())

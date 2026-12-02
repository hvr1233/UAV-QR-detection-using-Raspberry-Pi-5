"""Delivery state machine: pause at the waypoint, check the QR code, release, resume.

Takes camera, detector and flight controller as plain objects so tests can pass fakes.
"""
from __future__ import annotations

import time
from enum import Enum

from .config import Config


class Outcome(str, Enum):
    DELIVERED = "delivered"
    TIMEOUT_NO_VALID_CODE = "timeout_no_valid_code"
    ABORTED_NOT_IN_AUTO = "aborted_not_in_auto"
    ABORTED_PAUSE_FAILED = "aborted_pause_failed"
    ABORTED_PILOT_OVERRIDE = "aborted_pilot_override"


class DeliveryMission:
    def __init__(self, fc, camera, detector, cfg: Config, log, sleep=time.sleep, clock=time.monotonic):
        if not cfg.mission.expected_payload_ids:
            raise ValueError("mission.expected_payload_ids is empty: refusing to run without an allow-list")
        self.fc, self.camera, self.detector, self.cfg, self.log = fc, camera, detector, cfg, log
        self._sleep, self._clock = sleep, clock

    def run(self) -> Outcome:
        m, mav = self.cfg.mission, self.cfg.mavlink
        self.log.write("waiting_waypoint", f"seq={m.delivery_waypoint_seq}")
        self.fc.wait_waypoint_reached(m.delivery_waypoint_seq)
        self.log.write("waypoint_reached", f"seq={m.delivery_waypoint_seq}")

        # Pilot already flying manually: do not touch anything.
        if self.fc.get_mode() != mav.resume_mode:
            self.log.write("abort", f"mode is {self.fc.get_mode()}, not {mav.resume_mode}")
            return Outcome.ABORTED_NOT_IN_AUTO

        if not self.fc.set_mode(mav.pause_mode):
            self.log.write("abort", "pause mode not confirmed by autopilot")
            return Outcome.ABORTED_PAUSE_FAILED
        self.log.write("paused", mav.pause_mode)
        self.fc.statustext("QR scan started")

        try:
            outcome = self._scan_and_release()
        finally:
            self.camera.stop()           # never leave the camera running if the scan raises

        # Resume only if the mode is still the one we set. Pilot override wins.
        if outcome != Outcome.ABORTED_PILOT_OVERRIDE and self.fc.get_mode() == mav.pause_mode:
            if outcome == Outcome.DELIVERED or m.resume_on_timeout:
                ok = self.fc.set_mode(mav.resume_mode)
                self.log.write("resumed" if ok else "resume_failed", mav.resume_mode)
        self.log.write("outcome", outcome.value)
        return outcome

    def _scan_and_release(self) -> Outcome:
        m, mav = self.cfg.mission, self.cfg.mavlink
        self.camera.start()
        deadline = self._clock() + m.scan_timeout_s
        streak_code, streak = None, 0
        rejected = set()

        while self._clock() < deadline:
            if self.fc.get_mode() != mav.pause_mode:
                self.log.write("abort", f"mode changed to {self.fc.get_mode()} during scan")
                return Outcome.ABORTED_PILOT_OVERRIDE

            t0 = self._clock()
            detections = self.detector.detect(self.camera.read())
            latency_ms = (self._clock() - t0) * 1000.0
            codes = {d.data for d in detections}

            valid = sorted(c for c in codes if c in m.expected_payload_ids)
            for c in codes - set(valid) - rejected:
                rejected.add(c)
                self.log.write("rejected_code", c)

            if valid:
                code = valid[0]
                streak = streak + 1 if code == streak_code else 1
                streak_code = code
                self.log.write("valid_seen", f"{code} streak={streak} latency_ms={latency_ms:.1f}")
                if streak >= m.confirm_frames:
                    return self._release(code)
            else:
                streak_code, streak = None, 0

        self.log.write("scan_timeout", f"{m.scan_timeout_s}s")
        return Outcome.TIMEOUT_NO_VALID_CODE

    def _release(self, code: str) -> Outcome:
        self.log.write("authenticated", code)
        self.fc.statustext("QR OK - releasing")
        self.fc.release_payload(open_=True)
        self.log.write("release_open", f"channel={self.cfg.mavlink.release_servo_channel}")
        self._sleep(self.cfg.mission.release_hold_s)
        self.fc.release_payload(open_=False)
        self.log.write("release_closed")
        return Outcome.DELIVERED

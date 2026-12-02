"""Config dataclasses and YAML loader."""
from __future__ import annotations

from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import List

import yaml


@dataclass
class CameraConfig:
    backend: str = "picamera2"        # "picamera2" (Pi camera stack) or "opencv" (USB/laptop testing)
    width: int = 1920                 # far below the sensor's 64MP: QR decoding does not need it and FPS drops
    height: int = 1080
    fps: int = 30
    autofocus: str = "continuous"     # "continuous" or "manual"
    lens_position: float = 0.5        # dioptres (1/distance in m); only used when autofocus == "manual"
    opencv_index: int = 0             # only used when backend == "opencv"


@dataclass
class DetectorConfig:
    backend: str = "auto"             # "auto" (ZBar if installed, else OpenCV), "zbar" or "opencv"
    clahe_retry: bool = True          # retry on contrast-enhanced frame when the first pass finds nothing


@dataclass
class MavlinkConfig:
    port: str = "/dev/ttyAMA0"        # Pi 5 header UART (GPIO14/15) wired to a Pixhawk TELEM port
    baud: int = 921600                # must match SERIALx_BAUD on the autopilot
    pause_mode: str = "LOITER"        # mode used to hold position while scanning
    resume_mode: str = "AUTO"         # mode used to continue the mission
    mode_confirm_timeout_s: float = 3.0
    release_servo_channel: int = 9    # SERVO9 = AUX1 on a Pixhawk 2.4.8; CHANGE to match your wiring
    release_pwm_closed: int = 1100    # servo PWM (us) holding the payload
    release_pwm_open: int = 1900      # servo PWM (us) releasing the payload


@dataclass
class MissionConfig:
    delivery_waypoint_seq: int = 3    # mission item at which scanning starts (set to your delivery waypoint)
    scan_timeout_s: float = 20.0
    confirm_frames: int = 3           # same code must be seen on N consecutive scans before release
    release_hold_s: float = 2.0       # how long the release servo stays open
    resume_on_timeout: bool = True    # continue mission (without release) if nothing valid is scanned
    expected_payload_ids: List[str] = field(default_factory=list)  # allow-list; must not be empty in mission mode


@dataclass
class Config:
    camera: CameraConfig = field(default_factory=CameraConfig)
    detector: DetectorConfig = field(default_factory=DetectorConfig)
    mavlink: MavlinkConfig = field(default_factory=MavlinkConfig)
    mission: MissionConfig = field(default_factory=MissionConfig)
    log_dir: str = "logs"


def _merge(obj, data: dict, path: str = ""):
    """Copy `data` onto dataclass `obj`. Unknown keys raise so typos do not pass silently."""
    valid = {f.name for f in fields(obj)}
    for key, value in data.items():
        if key not in valid:
            raise ValueError(f"Unknown config key: {path}{key}")
        current = getattr(obj, key)
        if is_dataclass(current):
            _merge(current, value or {}, f"{path}{key}.")
        else:
            setattr(obj, key, value)
    return obj


def validate(cfg: Config, mission_mode: bool = False) -> None:
    """Reject values that would fail late (or silently misbehave) in the air."""
    if cfg.camera.backend not in ("picamera2", "opencv"):
        raise ValueError(f"camera.backend must be picamera2 or opencv, got {cfg.camera.backend!r}")
    if cfg.camera.autofocus not in ("continuous", "manual"):
        raise ValueError(f"camera.autofocus must be continuous or manual, got {cfg.camera.autofocus!r}")
    if cfg.detector.backend not in ("auto", "zbar", "opencv"):
        raise ValueError(f"detector.backend must be auto, zbar or opencv, got {cfg.detector.backend!r}")
    if cfg.mission.confirm_frames < 1:
        raise ValueError("mission.confirm_frames must be at least 1")
    if cfg.mavlink.release_pwm_closed == cfg.mavlink.release_pwm_open:
        raise ValueError("mavlink.release_pwm_closed and release_pwm_open must differ")
    if mission_mode:
        ids = cfg.mission.expected_payload_ids
        # A bare string would make `code in ids` a substring test, so insist on a real list.
        if not isinstance(ids, list) or not ids:
            raise ValueError("mission.expected_payload_ids must be a non-empty list of QR contents")
        cfg.mission.expected_payload_ids = [str(i) for i in ids]


def load_config(path: str | None) -> Config:
    cfg = Config()
    if path:
        data = yaml.safe_load(Path(path).read_text()) or {}
        _merge(cfg, data)
    return cfg

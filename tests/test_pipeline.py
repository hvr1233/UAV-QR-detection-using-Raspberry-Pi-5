"""Delivery logic tests using a fake camera and flight controller. No hardware needed.

Run from the repository root: python -m pytest -q
"""
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.config import Config, _merge, validate  # noqa: E402
from src.mission import DeliveryMission, Outcome  # noqa: E402
from src.qr_detector import QRDetector  # noqa: E402


def make_qr(text: str) -> np.ndarray:
    img = cv2.QRCodeEncoder.create().encode(text)
    img = cv2.resize(img, None, fx=10, fy=10, interpolation=cv2.INTER_NEAREST)
    img = cv2.copyMakeBorder(img, 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=255)
    return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)


class FakeCamera:
    def __init__(self, frame):
        self.frame = frame
        self.started = False
        self.stopped = False

    def start(self):
        self.started = True

    def read(self):
        return self.frame

    def stop(self):
        self.stopped = True


class FakeFC:
    """Records every command. Can refuse the pause mode or simulate the pilot taking over."""

    def __init__(self, mode="AUTO", pause_ok=True, pilot_takes_over_after=None):
        self.mode = mode
        self.pause_ok = pause_ok
        self.calls = []
        self._reads = 0
        self._takeover = pilot_takes_over_after

    def wait_waypoint_reached(self, seq, timeout=None):
        self.calls.append(("wp", seq))
        return True

    def get_mode(self):
        self._reads += 1
        if self._takeover is not None and self._reads > self._takeover:
            self.mode = "STABILIZE"
        return self.mode

    def set_mode(self, name, timeout=None):
        self.calls.append(("mode", name))
        if name == "LOITER" and not self.pause_ok:
            return False
        self.mode = name
        return True

    def release_payload(self, open_):
        self.calls.append(("release", open_))

    def statustext(self, text):
        self.calls.append(("text", text))


class ListLog:
    def __init__(self):
        self.events = []

    def write(self, event, detail=""):
        self.events.append((event, detail))


def build(frame, fc, ids=("PAYLOAD-A1",), timeout=0.3, resume_on_timeout=True):
    cfg = Config()
    cfg.mission.expected_payload_ids = list(ids)
    cfg.mission.scan_timeout_s = timeout
    cfg.mission.release_hold_s = 0
    cfg.mission.resume_on_timeout = resume_on_timeout
    cam, log = FakeCamera(frame), ListLog()
    mission = DeliveryMission(fc, cam, QRDetector("opencv"), cfg, log, sleep=lambda s: None)
    return mission, cam, log


def test_detector_decodes_qr():
    assert [d.data for d in QRDetector("opencv").detect(make_qr("PAYLOAD-A1"))] == ["PAYLOAD-A1"]


def test_detector_accepts_four_channel_frame():
    bgra = cv2.cvtColor(make_qr("PAYLOAD-A1"), cv2.COLOR_BGR2BGRA)
    assert [d.data for d in QRDetector("opencv").detect(bgra)] == ["PAYLOAD-A1"]


def test_detector_returns_nothing_on_blank_frame():
    assert QRDetector("opencv").detect(np.full((480, 640, 3), 255, np.uint8)) == []


def test_zbar_backend_matches_opencv_when_installed():
    pytest.importorskip("pyzbar")
    try:
        detector = QRDetector("zbar")
    except ImportError:
        pytest.skip("libzbar shared library not available")
    assert [d.data for d in detector.detect(make_qr("PAYLOAD-A1"))] == ["PAYLOAD-A1"]


def test_valid_code_releases_and_resumes():
    fc = FakeFC()
    mission, cam, _ = build(make_qr("PAYLOAD-A1"), fc, timeout=5)
    assert mission.run() == Outcome.DELIVERED
    assert ("release", True) in fc.calls and ("release", False) in fc.calls
    assert fc.calls[-1] == ("mode", "AUTO") and cam.stopped


def test_wrong_code_never_releases():
    fc = FakeFC()
    mission, _, log = build(make_qr("SOMEONE-ELSE"), fc)
    assert mission.run() == Outcome.TIMEOUT_NO_VALID_CODE
    assert not any(c[0] == "release" for c in fc.calls)
    assert ("rejected_code", "SOMEONE-ELSE") in log.events
    assert fc.calls[-1] == ("mode", "AUTO")          # resumes the mission without releasing


def test_timeout_stays_in_loiter_when_resume_disabled():
    fc = FakeFC()
    mission, _, _ = build(make_qr("SOMEONE-ELSE"), fc, resume_on_timeout=False)
    assert mission.run() == Outcome.TIMEOUT_NO_VALID_CODE
    assert ("mode", "AUTO") not in fc.calls


def test_no_intervention_if_pilot_already_flying():
    fc = FakeFC(mode="STABILIZE")
    mission, cam, _ = build(make_qr("PAYLOAD-A1"), fc)
    assert mission.run() == Outcome.ABORTED_NOT_IN_AUTO
    assert not any(c[0] in ("mode", "release") for c in fc.calls) and not cam.started


def test_pause_failure_aborts():
    fc = FakeFC(pause_ok=False)
    mission, cam, _ = build(make_qr("PAYLOAD-A1"), fc)
    assert mission.run() == Outcome.ABORTED_PAUSE_FAILED and not cam.started


def test_pilot_override_during_scan_stops_everything():
    fc = FakeFC(pilot_takes_over_after=3)
    mission, _, _ = build(np.full((480, 640, 3), 255, np.uint8), fc, timeout=5)
    assert mission.run() == Outcome.ABORTED_PILOT_OVERRIDE
    assert not any(c[0] == "release" for c in fc.calls)
    assert ("mode", "AUTO") not in fc.calls          # does not fight the pilot


def test_camera_is_stopped_if_scan_raises():
    class BrokenCamera(FakeCamera):
        def read(self):
            raise RuntimeError("camera read failed")

    fc = FakeFC()
    mission, _, _ = build(None, fc)
    mission.camera = BrokenCamera(None)
    with pytest.raises(RuntimeError):
        mission.run()
    assert mission.camera.stopped


def test_empty_allow_list_is_refused():
    with pytest.raises(ValueError):
        DeliveryMission(FakeFC(), FakeCamera(None), QRDetector("opencv"), Config(), ListLog())


def test_config_rejects_unknown_keys():
    with pytest.raises(ValueError):
        _merge(Config(), {"mission": {"scan_timout_s": 5}})


def test_validate_rejects_string_allow_list():
    cfg = Config()
    cfg.mission.expected_payload_ids = "PAYLOAD-A1"   # would turn `code in ids` into a substring test
    with pytest.raises(ValueError):
        validate(cfg, mission_mode=True)


def test_validate_accepts_defaults_for_bench():
    validate(Config())


def test_example_config_loads_and_validates():
    from src.config import load_config
    path = Path(__file__).resolve().parent.parent / "config.example.yaml"
    cfg = load_config(str(path))
    validate(cfg, mission_mode=True)
    assert cfg == _expected_example_defaults(cfg)


def _expected_example_defaults(cfg):
    """The example file only sets the allow-list on top of the code defaults, so everything else must match."""
    default = Config()
    default.mission.expected_payload_ids = cfg.mission.expected_payload_ids
    return default

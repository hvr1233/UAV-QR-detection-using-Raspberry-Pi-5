"""Camera backends: Picamera2 on the Pi, OpenCV VideoCapture for laptop testing."""
from __future__ import annotations

from .config import CameraConfig


class PiCamera:
    """Arducam 64MP autofocus module through libcamera/Picamera2 (Raspberry Pi OS Bookworm)."""

    def __init__(self, cfg: CameraConfig):
        self.cfg = cfg
        self._cam = None

    def start(self) -> None:
        from picamera2 import Picamera2          # imported here: only present on the Pi
        from libcamera import controls

        self._cam = Picamera2()
        # Picamera2's "RGB888" format yields BGR-ordered arrays, which is the order OpenCV expects.
        config = self._cam.create_video_configuration(
            main={"size": (self.cfg.width, self.cfg.height), "format": "RGB888"},
            controls={"FrameRate": self.cfg.fps},
        )
        self._cam.configure(config)
        self._cam.start()
        if self.cfg.autofocus == "continuous":
            self._cam.set_controls({"AfMode": controls.AfModeEnum.Continuous})
        else:
            self._cam.set_controls({"AfMode": controls.AfModeEnum.Manual,
                                    "LensPosition": self.cfg.lens_position})

    def read(self):
        return self._cam.capture_array()

    def stop(self) -> None:
        if self._cam is not None:
            self._cam.stop()
            self._cam.close()
            self._cam = None


class OpenCVCamera:
    """USB / laptop webcam, for testing without the Pi."""

    def __init__(self, cfg: CameraConfig):
        self.cfg = cfg
        self._cap = None

    def start(self) -> None:
        import cv2
        self._cap = cv2.VideoCapture(self.cfg.opencv_index)
        if not self._cap.isOpened():
            self._cap = None
            raise RuntimeError(f"Could not open camera index {self.cfg.opencv_index}")
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.cfg.width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.cfg.height)
        self._cap.set(cv2.CAP_PROP_FPS, self.cfg.fps)

    def read(self):
        ok, frame = self._cap.read()
        if not ok:
            raise RuntimeError("Camera read failed")
        return frame

    def stop(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


def open_camera(cfg: CameraConfig):
    if cfg.backend == "picamera2":
        return PiCamera(cfg)
    if cfg.backend == "opencv":
        return OpenCVCamera(cfg)
    raise ValueError(f"Unknown camera backend: {cfg.backend}")

"""QR detection with ZBar (pyzbar) if installed, otherwise the OpenCV detector."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

import cv2


@dataclass(frozen=True)
class Detection:
    data: str
    backend: str


class QRDetector:
    def __init__(self, backend: str = "auto", clahe_retry: bool = True):
        self._zbar = None
        self._symbol = None
        if backend in ("auto", "zbar"):
            try:
                from pyzbar import pyzbar
                self._zbar = pyzbar
                self._symbol = pyzbar.ZBarSymbol.QRCODE
            except ImportError:
                if backend == "zbar":
                    raise
        self._cv = cv2.QRCodeDetector()
        self.backend = "zbar" if self._zbar else "opencv"
        self._clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        self.clahe_retry = clahe_retry

    def detect(self, frame) -> List[Detection]:
        if frame.ndim == 2:
            gray = frame
        elif frame.shape[2] == 4:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGRA2GRAY)
        else:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        found = self._decode(gray)
        # Second pass on a contrast-equalised frame helps in glare and shadow.
        if not found and self.clahe_retry:
            found = self._decode(self._clahe.apply(gray))
        return found

    def _decode(self, gray) -> List[Detection]:
        if self._zbar is not None:
            results = self._zbar.decode(gray, symbols=[self._symbol])
            return [Detection(r.data.decode("utf-8", errors="replace"), "zbar") for r in results]
        data, _points, _ = self._cv.detectAndDecode(gray)
        return [Detection(data, "opencv")] if data else []

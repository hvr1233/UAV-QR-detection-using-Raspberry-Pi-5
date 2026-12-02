"""Decode QR codes in image files, e.g. a photo of a printed payload tag.

Usage: python tools/decode_image.py img.jpg [more.jpg ...]
"""
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.qr_detector import QRDetector  # noqa: E402


def main(paths: list[str]) -> int:
    if not paths:
        print(__doc__)
        return 1
    detector = QRDetector()
    for path in paths:
        img = cv2.imread(path)
        if img is None:
            print(path, "-> unreadable")
        else:
            print(path, "->", [d.data for d in detector.detect(img)])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

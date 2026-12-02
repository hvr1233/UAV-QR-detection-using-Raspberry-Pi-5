"""Generate a QR code PNG for bench testing.

Usage: python tools/make_test_qr.py PAYLOAD-A1 media/payload_a1.png
"""
import sys
from pathlib import Path

import cv2


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 1
    text, out = argv
    img = cv2.QRCodeEncoder.create().encode(text)
    # Large modules plus a white quiet zone so the code decodes at bench distances.
    img = cv2.resize(img, None, fx=10, fy=10, interpolation=cv2.INTER_NEAREST)
    img = cv2.copyMakeBorder(img, 50, 50, 50, 50, cv2.BORDER_CONSTANT, value=255)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(out, img):
        print("could not write", out)
        return 1
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

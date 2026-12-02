"""Entry point.

  python -m src.main --config config.yaml            # mission mode (waits for the delivery waypoint)
  python -m src.main --config config.yaml --bench 30 # bench mode: camera + detector only, no autopilot
"""
from __future__ import annotations

import argparse
import time

from .camera import open_camera
from .config import load_config, validate
from .logger import EventLog
from .qr_detector import QRDetector


def run_bench(cfg, seconds: float, log: EventLog) -> None:
    """Measure detection rate, latency and FPS with the real camera. Numbers go to the CSV log."""
    camera, detector = open_camera(cfg.camera), QRDetector(cfg.detector.backend, cfg.detector.clahe_retry)
    log.write("bench_start", f"{cfg.camera.width}x{cfg.camera.height}@{cfg.camera.fps} backend={detector.backend}")
    camera.start()
    frames = hits = 0
    latencies = []
    end = time.monotonic() + seconds
    try:
        while time.monotonic() < end:
            frame = camera.read()
            t0 = time.monotonic()
            found = detector.detect(frame)
            latencies.append((time.monotonic() - t0) * 1000.0)
            frames += 1
            if found:
                hits += 1
                log.write("detect", ";".join(d.data for d in found))
    finally:
        camera.stop()
    if frames:
        mean = sum(latencies) / len(latencies)
        log.write("bench_summary",
                  f"frames={frames} detect_rate={hits / frames:.2%} mean_latency_ms={mean:.1f} "
                  f"loop_fps={frames / seconds:.1f}")


def run_mission(cfg, log: EventLog) -> None:
    from .mavlink_link import FlightController      # imported here so bench mode needs no pymavlink
    from .mission import DeliveryMission

    validate(cfg, mission_mode=True)                 # fail on a bad allow-list before opening the serial port
    fc = FlightController(cfg.mavlink)
    fc.connect()
    log.write("connected", f"{cfg.mavlink.port}@{cfg.mavlink.baud}")
    detector = QRDetector(cfg.detector.backend, cfg.detector.clahe_retry)
    DeliveryMission(fc, open_camera(cfg.camera), detector, cfg, log).run()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", help="YAML config (see config.example.yaml)")
    p.add_argument("--bench", type=float, metavar="SECONDS", help="camera + detector only, for N seconds")
    args = p.parse_args()

    cfg = load_config(args.config)
    validate(cfg)
    bench = args.bench is not None
    log = EventLog(cfg.log_dir, prefix="bench" if bench else "mission")
    try:
        if bench:
            run_bench(cfg, args.bench, log)
        else:
            run_mission(cfg, log)
    finally:
        log.close()


if __name__ == "__main__":
    main()

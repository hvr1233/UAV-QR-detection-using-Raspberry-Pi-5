"""CSV event log, one file per run. Source for the numbers in the README results table."""
from __future__ import annotations

import csv
import time
from datetime import datetime
from pathlib import Path


class EventLog:
    def __init__(self, log_dir: str, prefix: str = "run"):
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.path = Path(log_dir) / f"{prefix}_{stamp}.csv"
        self._fh = open(self.path, "w", newline="")
        self._writer = csv.writer(self._fh)
        self._writer.writerow(["wall_time", "monotonic_s", "event", "detail"])
        self._t0 = time.monotonic()

    def write(self, event: str, detail: str = "") -> None:
        self._writer.writerow([datetime.now().isoformat(timespec="milliseconds"),
                               f"{time.monotonic() - self._t0:.3f}", event, detail])
        self._fh.flush()
        print(f"[{event}] {detail}")

    def close(self) -> None:
        self._fh.close()

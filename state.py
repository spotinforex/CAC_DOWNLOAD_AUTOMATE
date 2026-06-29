import json
import logging
from pathlib import Path
from datetime import date

LOG_FILE   = "downloader.log"
STATE_FILE = "state.json"

# --- Logger setup ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(),
    ]
)
log = logging.getLogger("cac")


# --- State: tracks what has been completed so we can resume ---
class State:
    def __init__(self):
        self.path = Path(STATE_FILE)
        self.data = self._load()

    def _load(self):
        if self.path.exists():
            with open(self.path) as f:
                return json.load(f)
        return {"completed_dates": [], "failed": []}

    def _save(self):
        with open(self.path, "w") as f:
            json.dump(self.data, f, indent=2)

    def is_date_done(self, d: date) -> bool:
        return d.isoformat() in self.data["completed_dates"]

    def mark_date_done(self, d: date):
        key = d.isoformat()
        if key not in self.data["completed_dates"]:
            self.data["completed_dates"].append(key)
        self._save()
        log.info(f"✓ Date {key} completed")

    def log_failure(self, d: date, detail: str):
        self.data["failed"].append({"date": d.isoformat(), "detail": detail})
        self._save()
        log.error(f"✗ Failure on {d.isoformat()}: {detail}")
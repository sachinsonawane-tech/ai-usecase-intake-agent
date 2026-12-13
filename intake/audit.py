"""Append-only audit log. Each event carries the hash of the one before it,
so editing or deleting an earlier line is detectable."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def _digest(prev_hash, body):
    return hashlib.sha256((prev_hash + json.dumps(body, sort_keys=True, separators=(",", ":"))).encode()).hexdigest()


class AuditLog:
    def __init__(self, path, clock=None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock or (lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))

    def _last_hash(self):
        if not self.path.exists():
            return "0" * 64
        last = None
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    last = line
        return json.loads(last)["hash"] if last else "0" * 64

    def record(self, event, rec_id=None, actor="system", **details):
        body = {"ts": self._clock(), "event": event, "rec_id": rec_id, "actor": actor, "details": details}
        prev = self._last_hash()
        entry = dict(body, prev=prev, hash=_digest(prev, body))
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, sort_keys=True) + "\n")
        return entry

    def events(self, rec_id=None):
        if not self.path.exists():
            return []
        with open(self.path, "r", encoding="utf-8") as f:
            items = [json.loads(line) for line in f if line.strip()]
        return [e for e in items if rec_id is None or e["rec_id"] == rec_id]

    def verify(self):
        """Return (ok, index_of_first_bad_entry_or_None)."""
        prev = "0" * 64
        for i, e in enumerate(self.events()):
            body = {k: e[k] for k in ("ts", "event", "rec_id", "actor", "details")}
            if e.get("prev") != prev or e.get("hash") != _digest(prev, body):
                return False, i
            prev = e["hash"]
        return True, None

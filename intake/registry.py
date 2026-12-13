"""Register of approved AI use cases. A use case is added only after full approval.

It records what each agent was approved for, so later checks can ask:
is this agent using only the data it was approved to use, and is its review overdue?
"""
import json
from datetime import date
from pathlib import Path


def add_months(d, months):
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    day = min(d.day, [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1])
    return date(y, m, day)


class Registry:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self):
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else []

    def _save(self, items):
        self.path.write_text(json.dumps(items, indent=1, sort_keys=True), encoding="utf-8")

    def add(self, rec, approved_on):
        items = self._load()
        entry = {
            "agent_id": "AG-%04d" % (len(items) + 1),
            "submission_id": rec["id"],
            "title": rec["intake"]["title"],
            "owner": rec["intake"]["business_owner"],
            "purpose": rec["intake"]["purpose"],
            "tier": rec["tier"],
            "data_types": rec["intake"]["data_types"],
            "approved_sources": rec["intake"]["data_sources"],
            "approved_by_roles": sorted(rec["approvals"]),
            "approved_on": approved_on.isoformat(),
            "next_review": add_months(approved_on, rec["review_months"]).isoformat(),
            "status": "active",
        }
        items.append(entry)
        self._save(items)
        return entry

    def list(self):
        return self._load()

    def get(self, agent_id):
        for e in self._load():
            if e["agent_id"].lower() == agent_id.lower():
                return e
        raise KeyError("unknown agent: %s" % agent_id)

    def retire(self, agent_id):
        items = self._load()
        for e in items:
            if e["agent_id"].lower() == agent_id.lower():
                e["status"] = "retired"
                self._save(items)
                return e
        raise KeyError("unknown agent: %s" % agent_id)

    def check_use(self, agent_id, source=None, data_type=None):
        """Is this agent using a source or data type it was approved for? Returns a list of problems."""
        e = self.get(agent_id)
        problems = []
        if e["status"] != "active":
            problems.append("agent is %s" % e["status"])
        if source is not None and source.strip().lower() not in [s.lower() for s in e["approved_sources"]]:
            problems.append("source '%s' was not approved for this agent" % source)
        if data_type is not None and data_type.strip().lower() not in e["data_types"]:
            problems.append("data type '%s' was not approved for this agent" % data_type)
        return problems

    def summary(self, today):
        items = [e for e in self._load() if e["status"] == "active"]
        by_tier = {}
        for e in items:
            by_tier[e["tier"]] = by_tier.get(e["tier"], 0) + 1
        overdue = [e["agent_id"] for e in items if date.fromisoformat(e["next_review"]) < today]
        return {"active": len(items), "by_tier": by_tier, "review_overdue": overdue}

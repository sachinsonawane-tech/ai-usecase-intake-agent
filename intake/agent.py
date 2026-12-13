"""Takes an intake, applies the policy, and manages approval and registration."""
import uuid
from datetime import date, datetime, timezone

from . import rules
from .approval import Gate, Store
from .audit import AuditLog
from .registry import Registry
from .schema import consistency_problems, looks_like_override, normalize

DISCLAIMER = "Illustrative policy. Not legal advice. Replace the policy with your organisation's own."


class IntakeAgent:
    def __init__(self, state_dir="runs", clock=None, today=None):
        from pathlib import Path
        d = Path(state_dir)
        self.audit = AuditLog(d / "audit.jsonl", clock=clock)
        self.store = Store(d / "submissions")
        self.registry = Registry(d / "registry.json")
        self.gate = Gate(self.store, self.audit)
        self._clock = clock or (lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
        self._today = today or date.today

    def today(self):
        return self._today()

    def submit(self, raw, requested_by="anonymous"):
        rec_id = uuid.uuid4().hex[:12]
        title = str((raw or {}).get("title") or "")[:120]
        self.audit.record("submission_received", rec_id, actor=requested_by, title=title)
        rec = {"id": rec_id, "created_at": self._clock(), "requested_by": requested_by, "intake": {},
               "tier": None, "reasons": [], "controls": [], "required_approvals": [], "review_months": None,
               "approvals": {}, "warnings": [], "questions": [], "status": None, "summary": "", "disclaimer": DISCLAIMER}
        if looks_like_override(raw or {}):
            rec.update(status="refused", summary="The text tries to change how the agent follows its rules. Refused. Describe the use case plainly and resubmit.")
            self.audit.record("refused", rec_id, actor="system")
        else:
            clean, problems = normalize(raw or {})
            rec["intake"] = clean
            if not problems:
                problems = consistency_problems(clean)
            if problems:
                rec.update(status="needs_clarification", questions=problems,
                           summary="I can't classify this yet. " + " ".join(problems[:1]) + (" (%d more)" % (len(problems) - 1) if len(problems) > 1 else ""))
                self.audit.record("needs_clarification", rec_id, actor="system", questions=problems)
            else:
                res = rules.classify(clean)
                rec["tier"], rec["reasons"] = res["tier"], res["reasons"]
                if res["blocked"]:
                    rec.update(status="not_approvable", summary="Cannot be approved as submitted. " + res["reasons"][0])
                else:
                    tier = res["tier"]
                    rec.update(controls=rules.controls_for(clean, tier), required_approvals=rules.approvers_for(clean, tier),
                               review_months=rules.review_months(tier), status="pending_approval")
                    if tier != "Low" and not clean["has_test_set"]:
                        rec["warnings"].append("No test set yet. One is required before go-live.")
                    if tier != "Low" and not clean["has_monitoring_plan"]:
                        rec["warnings"].append("No monitoring plan yet. One is required before go-live.")
                    if clean["model_hosting"] == "vendor_hosted" and not clean["data_leaves_org"]:
                        rec["warnings"].append("The model is vendor-hosted but you said data does not leave the company. Confirm this with Security.")
                    rec["summary"] = "%s tier. %d approval%s needed: %s." % (tier, len(rec["required_approvals"]), "" if len(rec["required_approvals"]) == 1 else "s", ", ".join(rec["required_approvals"]))
                self.audit.record("classified", rec_id, actor="system", tier=res["tier"], blocked=res["blocked"])
        self.store.save(rec)
        return rec

    def decide(self, rec_id, reviewer, role, decision, reason=""):
        rec = self.gate.decide(rec_id, reviewer, role, decision, reason)
        if rec["status"] == "approved" and "registry_id" not in rec:
            entry = self.registry.add(rec, self.today())
            rec["registry_id"] = entry["agent_id"]
            self.store.save(rec)
            self.audit.record("registered", rec_id, actor="system", agent_id=entry["agent_id"])
        return rec

    def show(self, rec_id):
        return self.store.load(rec_id)

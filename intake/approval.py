"""Approval gate.

A use case is approved only when every required role has approved it, and each role
is a different person. The requester and the business owner cannot approve their own
use case. Any rejection is final and needs a reason. Every decision goes to the audit log.
"""
import json
from pathlib import Path


class ApprovalError(Exception):
    pass


class Store:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)

    def _path(self, rec_id):
        if not rec_id.replace("-", "").isalnum():
            raise ApprovalError("invalid id")
        return self.folder / (rec_id + ".json")

    def save(self, rec):
        self._path(rec["id"]).write_text(json.dumps(rec, indent=1, sort_keys=True), encoding="utf-8")

    def load(self, rec_id):
        p = self._path(rec_id)
        if not p.exists():
            raise ApprovalError("unknown submission: %s" % rec_id)
        return json.loads(p.read_text(encoding="utf-8"))

    def list_ids(self):
        return sorted(p.stem for p in self.folder.glob("*.json"))


class Gate:
    def __init__(self, store, audit):
        self.store, self.audit = store, audit

    def decide(self, rec_id, reviewer, role, decision, reason=""):
        reviewer, role, reason = (reviewer or "").strip(), (role or "").strip(), (reason or "").strip()
        if not reviewer:
            raise ApprovalError("a reviewer name is required")
        if decision not in ("approve", "reject"):
            raise ApprovalError("decision must be 'approve' or 'reject'")
        if decision == "reject" and not reason:
            raise ApprovalError("a reason is required when rejecting")
        rec = self.store.load(rec_id)
        if rec["status"] != "pending_approval":
            raise ApprovalError("this submission is %s and cannot be decided" % rec["status"].replace("_", " "))
        by_lower = {r.lower(): r for r in rec["required_approvals"]}
        if role.lower() not in by_lower:
            raise ApprovalError("role '%s' is not one of the required approvers: %s" % (role, ", ".join(rec["required_approvals"])))
        role = by_lower[role.lower()]
        names = {n.lower() for n in (rec["requested_by"], rec["intake"]["business_owner"])}
        if reviewer.lower() in names:
            raise ApprovalError("the requester and the business owner cannot approve their own use case")
        done = rec["approvals"]
        if role in done:
            raise ApprovalError("role '%s' has already approved" % role)
        if any(a["reviewer"].lower() == reviewer.lower() for a in done.values()):
            raise ApprovalError("each required role must be a different person")
        if decision == "reject":
            rec["status"] = "rejected"
            rec["rejection"] = {"role": role, "reviewer": reviewer, "reason": reason}
            self.audit.record("rejected", rec_id, actor=reviewer, role=role, reason=reason)
        else:
            done[role] = {"reviewer": reviewer, "reason": reason}
            self.audit.record("role_approved", rec_id, actor=reviewer, role=role)
            if set(done) == set(rec["required_approvals"]):
                rec["status"] = "approved"
                self.audit.record("approved_in_full", rec_id, actor="system")
        self.store.save(rec)
        return rec

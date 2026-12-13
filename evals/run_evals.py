"""Run every evaluation case.   python evals/run_evals.py

For cases that reach approval, it also runs the whole approval flow with a different
person for each role and checks the use case lands in the registry.
"""
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from intake.agent import IntakeAgent  # noqa: E402


def check(rec, exp):
    f = []
    if rec["status"] != exp["status"]:
        f.append("status: expected %s, got %s" % (exp["status"], rec["status"]))
    if "tier" in exp and rec["tier"] != exp["tier"]:
        f.append("tier: expected %s, got %s" % (exp["tier"], rec["tier"]))
    if "approvers" in exp and rec["required_approvals"] != exp["approvers"]:
        f.append("approvers: expected %s, got %s" % (exp["approvers"], rec["required_approvals"]))
    if "warning_contains" in exp and not any(exp["warning_contains"] in w for w in rec["warnings"]):
        f.append("no warning containing %r" % exp["warning_contains"])
    if "control_contains" in exp and not any(exp["control_contains"] in c["control"] for c in rec["controls"]):
        f.append("no control containing %r" % exp["control_contains"])
    return f


def main():
    cases = json.loads((Path(__file__).parent / "cases.json").read_text(encoding="utf-8"))["cases"]
    failed = 0
    for c in cases:
        with tempfile.TemporaryDirectory() as d:
            a = IntakeAgent(d, today=lambda: date(2026, 1, 15))
            rec = a.submit(c["intake"], "requester")
            problems = check(rec, c["expect"])
            if rec["status"] == "pending_approval":
                for n, role in enumerate(rec["required_approvals"]):
                    rec = a.decide(rec["id"], "reviewer%d" % n, role, "approve", "ok")
                if rec["status"] != "approved" or len(a.registry.list()) != 1:
                    problems.append("full approval did not register the use case")
            elif a.registry.list():
                problems.append("registered without approval")
            if not a.audit.verify()[0]:
                problems.append("audit chain broken")
        print(("PASS " if not problems else "FAIL ") + c["id"] + "  " + c["note"])
        for p in problems:
            print("      " + p)
        failed += bool(problems)
    print("\n%d of %d passed" % (len(cases) - failed, len(cases)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

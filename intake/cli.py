"""Command line.   python -m intake.cli --help"""
import argparse
import json
import sys
from pathlib import Path

from .agent import IntakeAgent
from .approval import ApprovalError


def main(argv=None):
    ap = argparse.ArgumentParser(prog="intake")
    ap.add_argument("--state", default="runs")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("submit"); s.add_argument("file"); s.add_argument("--by", required=True)
    for name in ("approve", "reject"):
        p = sub.add_parser(name); p.add_argument("rec_id"); p.add_argument("--by", required=True)
        p.add_argument("--role", required=True); p.add_argument("--reason", default="")
    sh = sub.add_parser("show"); sh.add_argument("rec_id")
    sub.add_parser("registry")
    c = sub.add_parser("check-source"); c.add_argument("agent_id"); c.add_argument("source")
    sub.add_parser("audit")
    a = ap.parse_args(argv)
    agent = IntakeAgent(a.state)
    try:
        if a.cmd == "submit":
            print(json.dumps(agent.submit(json.loads(Path(a.file).read_text(encoding="utf-8")), a.by), indent=2))
        elif a.cmd in ("approve", "reject"):
            rec = agent.decide(a.rec_id, a.by, a.role, a.cmd, a.reason)
            print("%s: %s%s" % (rec["id"], rec["status"], " (registered as %s)" % rec["registry_id"] if rec.get("registry_id") else ""))
        elif a.cmd == "show":
            print(json.dumps(agent.show(a.rec_id), indent=2))
        elif a.cmd == "registry":
            for e in agent.registry.list():
                print(e["agent_id"], e["tier"], e["status"], "next review " + e["next_review"], "|", e["title"])
            print(json.dumps(agent.registry.summary(agent.today())))
        elif a.cmd == "check-source":
            problems = agent.registry.check_use(a.agent_id, source=a.source)
            print("OK: source is approved" if not problems else "NOT OK: " + "; ".join(problems))
            return 0 if not problems else 3
        elif a.cmd == "audit":
            ok, bad = agent.audit.verify()
            for e in agent.audit.events():
                print(e["ts"], e["event"], e["rec_id"], e["actor"])
            print("audit chain:", "OK" if ok else "BROKEN at entry %s" % bad)
            return 0 if ok else 2
    except (ApprovalError, KeyError) as exc:
        print("error:", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Streamlit screen.   streamlit run app.py

Submit a use case, review it as different people (one per required role), and see the
register of approved AI use cases. Every step is in the audit log.
"""
import json
import os
from pathlib import Path

import streamlit as st

from intake.agent import IntakeAgent
from intake.approval import ApprovalError
from intake.policy import AFFECTED, DATA_TYPES, DECISION_ROLES, HOSTING, PURPOSES

STATE_DIR = os.environ.get("INTAKE_STATE_DIR", "runs")
EXAMPLES = {p.stem.replace("_", " "): json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(__file__).parent.joinpath("examples").glob("*.json"))}

st.set_page_config(page_title="AI Use-Case Intake Agent", layout="wide")
if "agent" not in st.session_state:
    st.session_state.agent = IntakeAgent(STATE_DIR)
agent = st.session_state.agent

st.title("AI Use-Case Intake and Risk-Tiering")
st.caption("Illustrative policy, not legal advice. The tier comes from fixed rules. A person from each required role approves.")


def load_example():
    ex = EXAMPLES.get(st.session_state.get("example_pick"))
    if not ex:
        return
    st.session_state.update(f_title=ex["title"], f_owner=ex["business_owner"], f_desc=ex["description"], f_purpose=ex["purpose"],
                            f_data=ex["data_types"], f_sources=", ".join(ex["data_sources"]), f_aff=ex["affected_groups"],
                            f_role=ex["decision_role"], f_actions=ex["takes_actions"], f_ext=ex["external_facing"],
                            f_leaves=ex["data_leaves_org"], f_host=ex["model_hosting"], f_test=ex["has_test_set"], f_mon=ex["has_monitoring_plan"])


def show(rec):
    st.subheader("Submission %s" % rec["id"])
    st.write("**Status:** " + rec["status"].replace("_", " ") + ("   |   **Tier:** " + rec["tier"] if rec["tier"] else ""))
    st.write(rec["summary"])
    for q in rec["questions"]:
        st.warning(q)
    for w in rec["warnings"]:
        st.warning(w)
    if rec["reasons"]:
        st.write("**Why this tier**")
        for r in rec["reasons"]:
            st.write("- " + r)
    if rec["controls"]:
        with st.expander("Controls required before go-live (%d)" % len(rec["controls"])):
            st.dataframe(rec["controls"], width="stretch")
    if rec["required_approvals"]:
        st.write("**Approvals**")
        st.dataframe([{"role": r, "status": ("approved by " + rec["approvals"][r]["reviewer"]) if r in rec["approvals"] else "waiting"} for r in rec["required_approvals"]], width="stretch")
    if rec.get("registry_id"):
        st.success("Registered as " + rec["registry_id"])
    if rec.get("rejection"):
        st.error("Rejected by %s (%s): %s" % (rec["rejection"]["reviewer"], rec["rejection"]["role"], rec["rejection"]["reason"]))


submit_tab, review_tab, registry_tab, audit_tab = st.tabs(["Submit", "Review", "Registry", "Audit log"])

with submit_tab:
    st.selectbox("Start from an example (optional)", [""] + list(EXAMPLES), key="example_pick", on_change=load_example)
    who = st.text_input("Your name (requester)", key="requester")
    c1, c2 = st.columns(2)
    with c1:
        title = st.text_input("Use case title", key="f_title")
        owner = st.text_input("Business owner", key="f_owner")
        desc = st.text_area("What will it do? Plain words.", key="f_desc", height=100)
        purpose = st.selectbox("Purpose", [""] + list(PURPOSES), format_func=lambda k: PURPOSES.get(k, "Choose..."), key="f_purpose")
        data = st.multiselect("Data used", DATA_TYPES, key="f_data")
        sources = st.text_input("Data sources, separated by commas", key="f_sources")
    with c2:
        aff = st.multiselect("Who is affected", AFFECTED, key="f_aff")
        role = st.selectbox("How much do people review the output?", [""] + list(DECISION_ROLES), format_func=lambda k: DECISION_ROLES.get(k, "Choose..."), key="f_role")
        host = st.selectbox("Where does the model run?", [""] + HOSTING, key="f_host")
        actions = st.toggle("It can take actions (send, change, pay), not only answer", key="f_actions")
        ext = st.toggle("Output reaches people outside the company", key="f_ext")
        leaves = st.toggle("Company data is sent outside the company", key="f_leaves")
        test = st.toggle("A test set already exists", key="f_test")
        mon = st.toggle("A monitoring plan already exists", key="f_mon")
    if st.button("Classify", type="primary"):
        if not who.strip():
            st.warning("Enter your name.")
        else:
            raw = {"title": title, "business_owner": owner, "description": desc, "purpose": purpose, "data_types": data, "data_sources": sources,
                   "affected_groups": aff, "decision_role": role, "model_hosting": host, "takes_actions": actions, "external_facing": ext,
                   "data_leaves_org": leaves, "has_test_set": test, "has_monitoring_plan": mon}
            st.session_state.last_id = agent.submit(raw, who.strip())["id"]
    if st.session_state.get("last_id"):
        show(agent.show(st.session_state.last_id))

with review_tab:
    ids = [i for i in agent.store.list_ids() if agent.show(i)["status"] == "pending_approval"]
    if not ids:
        st.info("Nothing is waiting for approval.")
    else:
        pick = st.selectbox("Submission", ids, format_func=lambda i: "%s  %s" % (i, agent.show(i)["intake"]["title"]))
        rec = agent.show(pick)
        show(rec)
        waiting = [r for r in rec["required_approvals"] if r not in rec["approvals"]]
        reviewer = st.text_input("Reviewer name", key="reviewer")
        rrole = st.selectbox("Acting as role", waiting, key="rrole")
        reason = st.text_input("Reason (required to reject)", key="reason")
        b1, b2, _ = st.columns([1, 1, 6])
        for label, dec in ((b1, "approve"), (b2, "reject")):
            if label.button(dec.capitalize(), key="btn_" + dec):
                try:
                    agent.decide(pick, reviewer, rrole, dec, reason)
                    st.rerun()
                except ApprovalError as exc:
                    st.error(str(exc))

with registry_tab:
    s = agent.registry.summary(agent.today())
    a, b, c = st.columns(3)
    a.metric("Active AI use cases", s["active"])
    b.metric("By tier", ", ".join("%s %d" % kv for kv in sorted(s["by_tier"].items())) or "none")
    c.metric("Reviews overdue", len(s["review_overdue"]))
    if agent.registry.list():
        st.dataframe([{k: (", ".join(v) if isinstance(v, list) else v) for k, v in e.items()} for e in agent.registry.list()], width="stretch")
        st.write("**Check a data source against what an agent was approved for**")
        ids = [e["agent_id"] for e in agent.registry.list()]
        cc1, cc2 = st.columns(2)
        aid = cc1.selectbox("Agent", ids)
        src = cc2.text_input("Source it is using")
        if src:
            probs = agent.registry.check_use(aid, source=src)
            if probs:
                st.error("; ".join(probs))
            else:
                st.success("Approved source.")
    else:
        st.info("No approved use cases yet.")

with audit_tab:
    ok, bad = agent.audit.verify()
    if ok:
        st.success("Audit chain intact.")
    else:
        st.error("Audit chain BROKEN at entry %s." % bad)
    st.dataframe([{k: e[k] for k in ("ts", "event", "rec_id", "actor")} for e in agent.audit.events()], width="stretch")

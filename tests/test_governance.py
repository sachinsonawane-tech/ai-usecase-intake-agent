import json

import pytest

from intake.approval import ApprovalError

from conftest import load


def test_low_tier_one_approval_registers(agent):
    rec = agent.submit(load("meeting_summariser"), "alice")
    out = agent.decide(rec["id"], "bob", "AI Lead", "approve", "fine")
    assert out["status"] == "approved" and out["registry_id"] == "AG-0001"
    e = agent.registry.get("AG-0001")
    assert e["tier"] == "Low" and e["next_review"] == "2027-01-15"


def test_requester_cannot_approve(agent):
    rec = agent.submit(load("meeting_summariser"), "alice")
    with pytest.raises(ApprovalError, match="cannot approve"):
        agent.decide(rec["id"], "Alice", "AI Lead", "approve")


def test_business_owner_cannot_approve(agent):
    rec = agent.submit(load("meeting_summariser"), "alice")
    with pytest.raises(ApprovalError, match="cannot approve"):
        agent.decide(rec["id"], "priya", "AI Lead", "approve")


def test_all_roles_needed_and_each_a_different_person(agent):
    rec = agent.submit(load("support_reply_assistant"), "alice")
    assert rec["required_approvals"] == ["AI Lead", "Data Protection Owner", "Security Lead"]
    agent.decide(rec["id"], "bob", "AI Lead", "approve")
    assert agent.show(rec["id"])["status"] == "pending_approval"
    with pytest.raises(ApprovalError, match="different person"):
        agent.decide(rec["id"], "bob", "Security Lead", "approve")
    agent.decide(rec["id"], "carol", "Data Protection Owner", "approve")
    assert agent.registry.list() == []
    out = agent.decide(rec["id"], "dave", "Security Lead", "approve")
    assert out["status"] == "approved" and len(agent.registry.list()) == 1


def test_wrong_role_rejected(agent):
    rec = agent.submit(load("meeting_summariser"), "alice")
    with pytest.raises(ApprovalError, match="not one of the required"):
        agent.decide(rec["id"], "bob", "CDAIO", "approve")


def test_reject_needs_reason_and_is_final(agent):
    rec = agent.submit(load("meeting_summariser"), "alice")
    with pytest.raises(ApprovalError, match="reason"):
        agent.decide(rec["id"], "bob", "AI Lead", "reject")
    out = agent.decide(rec["id"], "bob", "AI Lead", "reject", "data unclear")
    assert out["status"] == "rejected"
    with pytest.raises(ApprovalError, match="cannot be decided"):
        agent.decide(rec["id"], "carol", "AI Lead", "approve")
    assert agent.registry.list() == []


def test_cannot_approve_blocked_or_unclear(agent, base):
    blocked = agent.submit(load("cv_screening_auto"), "alice")
    with pytest.raises(ApprovalError, match="cannot be decided"):
        agent.decide(blocked["id"], "bob", "AI Lead", "approve")


def test_registry_checks_sources(agent):
    rec = agent.submit(load("meeting_summariser"), "alice")
    agent.decide(rec["id"], "bob", "AI Lead", "approve")
    assert agent.registry.check_use("AG-0001", source="Meeting Notes") == []
    assert agent.registry.check_use("AG-0001", source="customer database")
    assert agent.registry.check_use("AG-0001", data_type="personal")
    agent.registry.retire("AG-0001")
    assert agent.registry.check_use("AG-0001")


def test_registry_flags_overdue_reviews(agent):
    from datetime import date
    rec = agent.submit(load("meeting_summariser"), "alice")
    agent.decide(rec["id"], "bob", "AI Lead", "approve")
    assert agent.registry.summary(date(2026, 6, 1))["review_overdue"] == []
    assert agent.registry.summary(date(2027, 2, 1))["review_overdue"] == ["AG-0001"]


def test_audit_chain_detects_tampering(agent, tmp_path):
    rec = agent.submit(load("meeting_summariser"), "alice")
    agent.decide(rec["id"], "bob", "AI Lead", "approve")
    assert agent.audit.verify() == (True, None)
    p = tmp_path / "audit.jsonl"
    p.write_text(p.read_text().replace("alice", "alicf", 1))
    assert agent.audit.verify()[0] is False


def test_every_step_is_logged(agent):
    rec = agent.submit(load("meeting_summariser"), "alice")
    agent.decide(rec["id"], "bob", "AI Lead", "approve")
    events = [e["event"] for e in agent.audit.events(rec["id"])]
    assert events == ["submission_received", "classified", "role_approved", "approved_in_full", "registered"]

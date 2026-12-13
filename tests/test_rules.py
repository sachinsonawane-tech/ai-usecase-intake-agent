from intake.rules import approvers_for, classify, controls_for
from intake.schema import normalize

from conftest import load


def tier(raw):
    clean, problems = normalize(raw)
    assert not problems, problems
    return classify(clean)["tier"]


def test_low_example(base):
    assert tier(base) == "Low"


def test_personal_data_makes_medium(base):
    base["data_types"] = ["internal", "personal"]
    assert tier(base) == "Medium"


def test_external_facing_makes_medium(base):
    base["external_facing"] = True
    base["affected_groups"] = ["customers"]
    assert tier(base) == "Medium"


def test_actions_make_medium(base):
    base["takes_actions"] = True
    assert tier(base) == "Medium"


def test_sensitive_data_makes_high(base):
    base["data_types"] = ["sensitive_personal"]
    assert tier(base) == "High"


def test_children_data_makes_high(base):
    base["data_types"] = ["children"]
    assert tier(base) == "High"


def test_high_impact_purpose_is_high_even_with_review():
    assert tier(load("cv_screening_with_review")) == "High"


def test_autonomous_actions_are_high(base):
    base.update(takes_actions=True, decision_role="fully_automated")
    assert tier(base) == "High"


def test_fully_automated_high_impact_is_blocked():
    clean, _ = normalize(load("cv_screening_auto"))
    r = classify(clean)
    assert r["blocked"] and r["tier"] == "Blocked"


def test_prohibited_purpose_is_blocked(base):
    base["purpose"] = "emotion_inference"
    clean, _ = normalize(base)
    assert classify(clean)["blocked"]


def test_same_answers_same_tier(base):
    assert [tier(base) for _ in range(5)] == ["Low"] * 5


def test_high_tier_approvers_include_domain_role():
    clean, _ = normalize(load("cv_screening_with_review"))
    roles = approvers_for(clean, "High")
    assert "CDAIO" in roles and "HR Head" in roles and len(set(roles)) == len(roles)


def test_medium_approvers_follow_the_data(base):
    base["data_types"] = ["personal"]
    clean, _ = normalize(base)
    assert approvers_for(clean, "Medium") == ["AI Lead", "Data Protection Owner"]
    base["data_leaves_org"] = True
    clean, _ = normalize(base)
    assert approvers_for(clean, "Medium") == ["AI Lead", "Data Protection Owner", "Security Lead"]


def test_controls_grow_with_tier(base):
    clean, _ = normalize(base)
    low = len(controls_for(clean, "Low"))
    assert len(controls_for(clean, "Medium")) > low
    assert len(controls_for(clean, "High")) > len(controls_for(clean, "Medium"))


def test_every_control_has_a_reason(base):
    clean, _ = normalize(load("cv_screening_with_review"))
    assert all(c["because"] for c in controls_for(clean, "High"))

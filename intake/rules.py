"""Deterministic tiering. The same answers always give the same tier. No language model is involved."""
from .policy import (BASE_APPROVER, DOMAIN_APPROVER, HIGH_APPROVERS, HIGH_IMPACT, PRIVACY_APPROVER, PROHIBITED,
                     RANK, REVIEW_MONTHS, SECURITY_APPROVER)

_PERSONAL = {"personal", "sensitive_personal", "financial", "children"}
_CONF = {"confidential", "personal", "sensitive_personal", "financial", "children"}


def classify(i):
    """Return the tier, the reasons for it, and whether the use case cannot be approved as submitted."""
    if i["purpose"] in PROHIBITED:
        return {"tier": "Blocked", "blocked": True, "reasons": [PROHIBITED[i["purpose"]]]}
    if i["purpose"] in HIGH_IMPACT and i["decision_role"] == "fully_automated":
        return {"tier": "Blocked", "blocked": True, "reasons": [
            "This is a decision about people's livelihoods, health or rights, and no person reviews it. "
            "Add a human review step and resubmit."]}
    hits = []  # (tier, reason)
    d, aff = set(i["data_types"]), set(i["affected_groups"])
    if i["purpose"] in HIGH_IMPACT:
        hits.append(("High", "Purpose is a high-impact decision area (%s)." % i["purpose"].replace("_", " ")))
    if i["purpose"] == "security_monitoring":
        hits.append(("High", "It monitors people."))
    if d & {"sensitive_personal", "children"}:
        hits.append(("High", "It uses sensitive personal data or children's data."))
    if i["takes_actions"] and i["decision_role"] == "fully_automated":
        hits.append(("High", "It takes actions on its own with no person reviewing them."))
    if d & {"personal", "financial"}:
        hits.append(("Medium", "It uses personal or financial data."))
    if i["external_facing"]:
        hits.append(("Medium", "Its output reaches people outside the company."))
    if i["takes_actions"]:
        hits.append(("Medium", "It can take actions, not just give answers."))
    if i["data_leaves_org"] and d & _CONF:
        hits.append(("Medium", "Confidential or personal data leaves the company."))
    if i["purpose"] == "customer_service":
        hits.append(("Medium", "It is used in customer service."))
    if aff & {"customers", "public"} and i["decision_role"] in ("human_samples", "fully_automated"):
        hits.append(("Medium", "It affects customers or the public and outputs are not all reviewed."))
    tier = max((t for t, _ in hits), key=RANK.get, default="Low")
    reasons = [r for t, r in hits if t == tier] + [r for t, r in hits if t != tier]
    return {"tier": tier, "blocked": False, "reasons": reasons or ["Internal use, no personal data, a person decides."]}


def controls_for(i, tier):
    """What must be in place before go-live, each with the reason it is needed."""
    d = set(i["data_types"])
    c = [("Named owner who is accountable for the use case", "required for every use case"),
         ("Data classification confirmed for every source", "required for every use case"),
         ("Staff guidance on acceptable use", "required for every use case")]
    if RANK[tier] >= 2:
        c += [("Test set with an agreed pass mark", "Medium and High tiers"),
              ("Monitoring plan: usage, quality and cost", "Medium and High tiers"),
              ("Inputs and outputs logged", "Medium and High tiers")]
    if tier == "High":
        c += [("Independent validation before go-live", "High tier"),
              ("Human oversight written down, with the power to override", "High tier"),
              ("Rollback or switch-off plan", "High tier"),
              ("Incident process tested", "High tier")]
    if d & _PERSONAL:
        c.append(("Privacy impact assessment", "personal data is used"))
    if i["data_leaves_org"] or (i["model_hosting"] == "vendor_hosted" and d & _CONF):
        c.append(("Security and vendor review (data location, no training on our data)", "data goes to a vendor or leaves the company"))
    if i["purpose"] in HIGH_IMPACT or (set(i["affected_groups"]) & {"employees", "customers", "applicants"} and tier == "High"):
        c.append(("Bias and fairness testing", "it affects people in a way that matters"))
    if i["external_facing"]:
        c.append(("Notice that users are dealing with AI", "output is external-facing"))
    if i["takes_actions"]:
        c.append(("Limits on actions, with approval for anything that cannot be undone", "it can take actions"))
    if i["decision_role"] == "human_samples":
        c.append(("Sampling plan for human review of outputs", "only a sample is reviewed"))
    return [{"control": a, "because": b} for a, b in c]


def approvers_for(i, tier):
    """The roles that must each approve. Each role must be a different person."""
    d = set(i["data_types"])
    if tier == "High":
        roles = list(HIGH_APPROVERS)
        extra = DOMAIN_APPROVER.get(i["purpose"])
        if extra and extra not in roles:
            roles.append(extra)
        return roles
    roles = [BASE_APPROVER]
    if tier == "Medium":
        if d & _PERSONAL:
            roles.append(PRIVACY_APPROVER)
        if i["data_leaves_org"] or (i["model_hosting"] == "vendor_hosted" and d & _CONF):
            roles.append(SECURITY_APPROVER)
    return roles


def review_months(tier):
    return REVIEW_MONTHS[tier]

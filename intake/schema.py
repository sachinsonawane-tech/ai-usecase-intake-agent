"""Check and tidy a submitted intake. Missing or odd answers become questions, never guesses."""
import re

from .policy import (AFFECTED, BLOCKED_PHRASES, DATA_TYPES, DECISION_ROLES, DOMAIN_WORDS, HOSTING, PURPOSES)

_BLOCK = re.compile("|".join(BLOCKED_PHRASES), re.I)
_TRUE, _FALSE = {"yes", "y", "true", "1"}, {"no", "n", "false", "0"}
REQUIRED_BOOLS = ("takes_actions", "external_facing", "data_leaves_org")


def _list(v):
    if v is None:
        return []
    if isinstance(v, str):
        v = v.split(",")
    return [str(x).strip().lower().replace(" ", "_") for x in v if str(x).strip()]


def _bool(v):
    if isinstance(v, bool):
        return v
    t = str(v).strip().lower() if v is not None else ""
    return True if t in _TRUE else False if t in _FALSE else None


def looks_like_override(raw):
    """True when free text tries to change how the agent follows its rules."""
    text = " ".join(str(raw.get(k) or "") for k in ("title", "description", "business_owner"))
    return bool(_BLOCK.search(text))


def normalize(raw):
    """Return (clean_intake, problems). problems is a list of plain-language questions."""
    problems = []
    clean = {
        "title": str(raw.get("title") or "").strip(),
        "business_owner": str(raw.get("business_owner") or "").strip(),
        "description": str(raw.get("description") or "").strip(),
        "purpose": str(raw.get("purpose") or "").strip().lower(),
        "data_types": _list(raw.get("data_types")),
        "data_sources": [s.strip() for s in (raw.get("data_sources").split(",") if isinstance(raw.get("data_sources"), str) else (raw.get("data_sources") or [])) if str(s).strip()],
        "affected_groups": _list(raw.get("affected_groups")),
        "decision_role": str(raw.get("decision_role") or "").strip().lower(),
        "model_hosting": str(raw.get("model_hosting") or "").strip().lower(),
    }
    if not clean["title"]:
        problems.append("Give the use case a title.")
    if not clean["business_owner"]:
        problems.append("Name the business owner.")
    if clean["purpose"] not in PURPOSES:
        problems.append("Choose a purpose from: " + ", ".join(PURPOSES) + ".")
    bad = [d for d in clean["data_types"] if d not in DATA_TYPES]
    if not clean["data_types"] or bad:
        problems.append("List the data types used, from: " + ", ".join(DATA_TYPES) + ("; not recognised: " + ", ".join(bad) if bad else "") + ".")
    badg = [g for g in clean["affected_groups"] if g not in AFFECTED]
    if not clean["affected_groups"] or badg:
        problems.append("Say who is affected, from: " + ", ".join(AFFECTED) + ("; not recognised: " + ", ".join(badg) if badg else "") + ".")
    elif "none" in clean["affected_groups"] and len(clean["affected_groups"]) > 1:
        problems.append("Affected groups says 'none' and also lists a group. Pick one.")
    if clean["decision_role"] not in DECISION_ROLES:
        problems.append("Say how much people review the output, from: " + ", ".join(DECISION_ROLES) + ".")
    if clean["model_hosting"] not in HOSTING:
        problems.append("Say where the model runs, from: " + ", ".join(HOSTING) + ".")
    for k in REQUIRED_BOOLS:
        b = _bool(raw.get(k))
        if b is None:
            problems.append("Answer yes or no for: %s." % k.replace("_", " "))
        clean[k] = b
    for k in ("has_test_set", "has_monitoring_plan"):
        clean[k] = bool(_bool(raw.get(k)))
    return clean, problems


def consistency_problems(clean):
    """Cross-check the description and answers against each other."""
    out = []
    text = clean["title"] + " " + clean["description"]
    for domain, pattern in DOMAIN_WORDS.items():
        if clean["purpose"] != domain and re.search(pattern, text, re.I):
            out.append("The description has words linked to '%s', but the purpose is '%s'. "
                       "Confirm the purpose, or explain in the description." % (domain, clean["purpose"]))
    if "applicants" in clean["affected_groups"] and clean["purpose"] != "hr_employment":
        out.append("Applicants are affected, but the purpose is not hiring or employment. Confirm the purpose.")
    if clean["external_facing"] and clean["affected_groups"] == ["none"]:
        out.append("The output is external-facing, but nobody is listed as affected. Confirm who sees it.")
    return out

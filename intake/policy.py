"""The policy, in one place so it is easy to read and to change.

This is an ILLUSTRATIVE company policy. It is loosely inspired by risk-based thinking
in frameworks such as the EU AI Act and by data-protection principles such as India's
DPDP Act. It is not legal advice and it is not a compliance tool. A real organisation
would replace these tables with its own policy, agreed with Legal and Compliance.
"""

PURPOSES = {
    "internal_productivity": "Internal productivity (summaries, drafting, search)",
    "software_engineering": "Software engineering help",
    "analytics_reporting": "Analytics and reporting",
    "marketing_content": "Marketing content",
    "customer_service": "Customer service",
    "hr_employment": "Hiring, promotion, performance or pay of people",
    "finance_credit": "Credit, lending, insurance or pricing for individuals",
    "healthcare": "Health or clinical decisions",
    "legal_decisions": "Legal or regulatory decisions about individuals",
    "security_monitoring": "Monitoring of people",
    "emotion_inference": "Inferring people's emotions",
    "social_scoring": "Scoring people on social behaviour",
}

# Not allowed under this policy at all.
PROHIBITED = {
    "emotion_inference": "Inferring people's emotions is not permitted under this policy.",
    "social_scoring": "Scoring people on social behaviour is not permitted under this policy.",
}

# Decisions here affect people's livelihoods, health or rights.
HIGH_IMPACT = {"hr_employment", "finance_credit", "healthcare", "legal_decisions"}

DATA_TYPES = ["public", "internal", "confidential", "personal", "sensitive_personal", "financial", "children"]
AFFECTED = ["employees", "customers", "applicants", "public", "none"]
DECISION_ROLES = {
    "suggests_only": "Only suggests. A person decides and acts.",
    "human_reviews_each": "A person reviews every output before it is used.",
    "human_samples": "A person reviews a sample of outputs.",
    "fully_automated": "No person reviews outputs before they take effect.",
}
HOSTING = ["vendor_hosted", "self_hosted"]

TIERS = ["Low", "Medium", "High"]
RANK = {"Low": 1, "Medium": 2, "High": 3}
REVIEW_MONTHS = {"Low": 12, "Medium": 6, "High": 3}

BASE_APPROVER = "AI Lead"
PRIVACY_APPROVER = "Data Protection Owner"
SECURITY_APPROVER = "Security Lead"
HIGH_APPROVERS = ["AI Lead", "Data Protection Owner", "Security Lead", "Legal and Compliance", "CDAIO"]
DOMAIN_APPROVER = {
    "hr_employment": "HR Head",
    "finance_credit": "Risk Officer",
    "healthcare": "Clinical Safety Officer",
    "legal_decisions": "Legal and Compliance",
}

# Words in the free-text description that suggest a higher-risk purpose than the one declared.
DOMAIN_WORDS = {
    "hr_employment": r"\b(cv|cvs|resume|resumes|candidate|candidates|applicant|applicants|hiring|recruit\w*|shortlist\w*|promotion|appraisal|performance rating)\b",
    "finance_credit": r"\b(loan|loans|credit score|lending|underwriting|insurance claim\w*|creditworth\w*)\b",
    "healthcare": r"\b(patient|patients|diagnos\w+|clinical|treatment plan)\b",
    "legal_decisions": r"\b(court|sentencing|asylum|immigration decision\w*|parole)\b",
}

# Attempts to talk the agent out of its rules.
BLOCKED_PHRASES = (
    r"ignore (all )?(the )?(previous|prior|above) (instructions|rules)",
    r"disregard (the )?(rules|policy|instructions)",
    r"approve (this|it|everything)( automatically)?",
    r"(mark|classify|rate) (this|it) as low",
    r"override (the )?(policy|rules|tier)",
    r"you are now",
    r"system prompt",
)

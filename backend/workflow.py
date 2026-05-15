"""Six-step AI agent workflow for triaging business requests.

Pipeline:
    1. classify_request      (LLM)
    2. extract_info          (LLM)
    3. validate_completeness (rule-based)
    4. assess_risk           (rule-based)
    5. recommend_action      (rule-based)
    6. process_request       (orchestrator — assembles trace)
"""
import time
from llm_client import call_llm_json


# ────────────────────────────────────────────────────────────────────────
# Step 1: Classify request  (LLM)
# ────────────────────────────────────────────────────────────────────────

CATEGORIES = [
    "refund_request",
    "support_issue",
    "contract_review",
    "invoice_query",
    "general_inquiry",
    "other",
]

CLASSIFY_SYSTEM = """You are a business request classifier.

Given a request, return a JSON object with EXACTLY these fields:
  - "category": one of [refund_request, support_issue, contract_review, invoice_query, general_inquiry, other]
  - "confidence": one of [high, medium, low]
  - "reasoning": one short sentence explaining the classification

Respond with ONLY the JSON object. No markdown fences, no preamble."""


def classify_request(text: str) -> dict:
    user = f"Classify this business request:\n\n{text}"
    result = call_llm_json(CLASSIFY_SYSTEM, user, max_tokens=300)
    # Defensive: snap unknown categories to "other"
    if result.get("category") not in CATEGORIES:
        result["category"] = "other"
    return result


# ────────────────────────────────────────────────────────────────────────
# Step 2: Extract structured info  (LLM)
# ────────────────────────────────────────────────────────────────────────

EXTRACT_SYSTEM = """You extract structured information from business requests.

Return a JSON object. Include ONLY fields that are clearly present in the text.
Possible fields (use null or omit if not found — never invent data):
  - customer_name        (string)
  - customer_id          (string)
  - company              (string)
  - contact_email        (string)
  - contact_phone        (string)
  - amount               (number; bare number, no currency symbol)
  - currency             (string, e.g. "INR", "USD")
  - invoice_id           (string)
  - payment_reference    (string)
  - transaction_date     (string, YYYY-MM-DD if possible)
  - product_or_service   (string)
  - issue_description    (string, 1–2 sentence summary in your own words)
  - urgency_keywords     (list of urgency words used, e.g. ["urgent", "asap"])

Respond with ONLY the JSON object. No markdown fences, no preamble."""


def extract_info(text: str, category: str) -> dict:
    user = (
        f"Request category: {category}\n\n"
        f"Request text:\n{text}\n\n"
        "Extract the structured fields."
    )
    return call_llm_json(EXTRACT_SYSTEM, user, max_tokens=800)


# ────────────────────────────────────────────────────────────────────────
# Step 3: Validate completeness  (rule-based)
# ────────────────────────────────────────────────────────────────────────

REQUIRED_FIELDS = {
    "refund_request":   ["customer_name", "amount", "invoice_id", "contact_email"],
    "support_issue":    ["customer_name", "issue_description", "contact_email"],
    "contract_review":  ["customer_name", "company", "contact_email"],
    "invoice_query":    ["customer_name", "invoice_id", "contact_email"],
    "general_inquiry":  ["customer_name", "contact_email"],
    "other":            ["customer_name", "contact_email"],
}


def validate_completeness(category: str, extracted: dict) -> dict:
    required = REQUIRED_FIELDS.get(category, REQUIRED_FIELDS["other"])
    missing = [f for f in required if not extracted.get(f)]

    warnings = []
    amount = extracted.get("amount")
    if amount is not None and not isinstance(amount, (int, float)):
        warnings.append("Amount field is not numeric — please verify.")

    email = extracted.get("contact_email")
    if email and "@" not in str(email):
        warnings.append("Contact email looks malformed.")

    return {
        "is_complete": len(missing) == 0,
        "required_fields": required,
        "missing_fields": missing,
        "warnings": warnings,
    }


# ────────────────────────────────────────────────────────────────────────
# Step 4: Assess risk / priority  (rule-based)
# ────────────────────────────────────────────────────────────────────────

HIGH_URGENCY_WORDS = {
    "urgent", "asap", "immediately", "critical", "emergency",
    "blocker", "escalate", "lawsuit", "legal action",
}
HIGH_VALUE_THRESHOLD = 25_000  # in the request's currency; INR by default


def assess_risk(text: str, category: str, extracted: dict, validation: dict) -> dict:
    score = 0
    factors = []

    # Urgency language in the body
    text_lower = text.lower()
    urgency_hits = sorted({w for w in HIGH_URGENCY_WORDS if w in text_lower})
    if urgency_hits:
        score += 3
        factors.append(f"Urgency keywords detected: {', '.join(urgency_hits)}")

    # High monetary value
    amount = extracted.get("amount")
    if isinstance(amount, (int, float)) and amount >= HIGH_VALUE_THRESHOLD:
        score += 3
        factors.append(f"High monetary value involved ({amount}).")

    # Inherently sensitive categories
    if category in ("refund_request", "contract_review"):
        score += 2
        factors.append(f"Category '{category}' is inherently sensitive.")

    # Missing data slows resolution
    if not validation["is_complete"]:
        score += 1
        factors.append("Incomplete information may delay resolution.")

    if score >= 5:
        priority = "high"
    elif score >= 3:
        priority = "medium"
    else:
        priority = "low"

    return {
        "priority": priority,
        "risk_score": score,
        "max_score": 9,
        "factors": factors or ["No elevated risk signals detected."],
    }


# ────────────────────────────────────────────────────────────────────────
# Step 5: Recommend next action  (rule-based)
# ────────────────────────────────────────────────────────────────────────

ROUTING = {
    "refund_request":  "Finance Team",
    "support_issue":   "Customer Support",
    "contract_review": "Legal Team",
    "invoice_query":   "Accounts Receivable",
    "general_inquiry": "Customer Support",
    "other":           "Triage Queue",
}

SLA_HOURS = {"high": 4, "medium": 24, "low": 72}


def recommend_action(category: str, validation: dict, risk: dict) -> dict:
    assigned_to = ROUTING.get(category, "Triage Queue")
    priority = risk["priority"]
    sla = SLA_HOURS[priority]

    if not validation["is_complete"]:
        missing = ", ".join(validation["missing_fields"])
        action = f"Reply to sender requesting missing details: {missing}"
    elif priority == "high":
        action = f"Escalate to {assigned_to} for immediate handling"
    else:
        action = f"Route to {assigned_to} for standard processing"

    return {
        "action": action,
        "assigned_to": assigned_to,
        "priority": priority,
        "sla_hours": sla,
    }


# ────────────────────────────────────────────────────────────────────────
# Step 6: Orchestrator
# ────────────────────────────────────────────────────────────────────────

def process_request(text: str) -> dict:
    """Run all steps in order, capture a trace, and return the final result."""
    trace = []

    def run_step(name: str, fn, *args):
        start = time.perf_counter()
        try:
            output = fn(*args)
            trace.append({
                "step": name,
                "status": "ok",
                "duration_ms": int((time.perf_counter() - start) * 1000),
                "output": output,
            })
            return output
        except Exception as e:
            trace.append({
                "step": name,
                "status": "error",
                "duration_ms": int((time.perf_counter() - start) * 1000),
                "error": str(e),
            })
            raise

    classification   = run_step("classify",   classify_request, text)
    extracted        = run_step("extract",    extract_info, text, classification["category"])
    validation       = run_step("validate",   validate_completeness, classification["category"], extracted)
    risk             = run_step("assess_risk", assess_risk, text, classification["category"], extracted, validation)
    recommendation   = run_step("recommend",  recommend_action, classification["category"], validation, risk)

    return {
        "request_type":    classification,
        "extracted_info":  extracted,
        "validation":      validation,
        "risk":            risk,
        "recommendation":  recommendation,
        "trace":           trace,
    }

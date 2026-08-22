"""
Intent Classifier Engine with multi-intent scoring, entity extraction, and ambiguity detection.
"""
import re
from typing import Dict, List, Tuple, Any
from .models import Email, ClassificationResult, IntentCategory, ExtractedEntities, PriorityLevel

class IntentClassifier:
    """
    Intelligent Email Classifier combining pattern matching, keyphrase weighting,
    entity extraction, and confidence/ambiguity heuristics.
    """

    # Keyword weights for intent scoring
    KEYWORDS = {
        IntentCategory.INVOICE_SUBMISSION: {
            "attached invoice": 4.5,
            "tax invoice": 4.5,
            "billing statement": 4.0,
            "please find attached": 3.5,
            "remittance advice": 4.0,
            "please process for payment": 4.0,
            "services rendered": 2.5,
            "total amount due": 3.5,
            "due date": 2.0,
            "po number": 2.0,
            "po#": 2.0,
            "bank account": 2.0,
            "invoice": 1.0,
            "inv-": 1.0,
            "bill": 1.0
        },
        IntentCategory.PAYMENT_QUERY: {
            "payment status": 5.0,
            "status of invoice": 5.0,
            "check on payment": 4.5,
            "been paid": 4.5,
            "payout date": 4.0,
            "remittance date": 4.0,
            "disbursement": 4.0,
            "when will": 3.0,
            "payment timeline": 3.5,
            "tracking payment": 4.0,
            "confirm receipt": 3.0,
            "payment update": 3.5
        },
        IntentCategory.DISPUTE: {
            "dispute": 5.0,
            "incorrect charge": 4.5,
            "overcharged": 4.5,
            "billing error": 4.5,
            "wrong amount": 4.0,
            "unauthorized": 4.5,
            "penalty fee": 4.0,
            "double billed": 5.0,
            "discrepancy": 4.0,
            "refund": 3.5,
            "do not agree": 4.0,
            "formal complaint": 4.5,
            "halt processing": 3.5
        },
        IntentCategory.SPAM: {
            "seo ranking": 4.5,
            "crypto investment": 5.0,
            "guaranteed return": 4.5,
            "buy followers": 4.5,
            "wire money": 4.0,
            "click here": 3.5,
            "unclaimed funds": 4.5,
            "100% free": 3.5,
            "hot leads": 4.0,
            "work from home": 4.5,
            "prevent service lock": 4.0
        }
    }

    SUSPICIOUS_DOMAINS = ["@free-money.xyz", "@cheap-seo.biz", "@verify-bank-now.info", "@security-update-fix.top"]
    SUSPICIOUS_PATTERNS = [
        r"click (here|this link) to (verify|pay|view)",
        r"account (suspended|locked) unless",
        r"wire funds to account",
        r"prevent service lock",
        r"bitcoin|ethereum|crypto payout"
    ]

    def classify(self, email: Email) -> ClassificationResult:
        reasoning = []
        text = f"{email.subject} {email.body}".lower()

        # Step 1: Extract Entities
        entities = self._extract_entities(email)

        # Step 2: Score Intent Categories
        raw_scores: Dict[IntentCategory, float] = {
            IntentCategory.INVOICE_SUBMISSION: 0.0,
            IntentCategory.PAYMENT_QUERY: 0.0,
            IntentCategory.DISPUTE: 0.0,
            IntentCategory.SPAM: 0.0
        }

        matched_keywords_per_intent: Dict[IntentCategory, List[str]] = {
            cat: [] for cat in raw_scores
        }

        for category, keyword_map in self.KEYWORDS.items():
            for kw, weight in keyword_map.items():
                if kw in text:
                    raw_scores[category] += weight
                    matched_keywords_per_intent[category].append(kw)

        # Attachment bonus for Invoice Submission
        if email.attachments:
            for att in email.attachments:
                if any(att.lower().endswith(ext) for ext in ['.pdf', '.xlsx', '.csv']):
                    raw_scores[IntentCategory.INVOICE_SUBMISSION] += 3.5
                    reasoning.append(f"Detected relevant billing attachment: '{att}' (+3.5 score bonus)")

        # Phishing / Spam check heuristics
        if any(email.sender.lower().endswith(dom) for dom in self.SUSPICIOUS_DOMAINS):
            raw_scores[IntentCategory.SPAM] += 6.0
            reasoning.append(f"Sender domain '{email.sender.split('@')[-1]}' is flagged in untrusted domain blacklist (+6.0 SPAM score).")

        for pat in self.SUSPICIOUS_PATTERNS:
            if re.search(pat, text):
                raw_scores[IntentCategory.SPAM] += 4.0
                reasoning.append(f"Suspicious pattern matched: '{pat}' (+4.0 SPAM score)")

        # Normalize Scores
        total_score = sum(raw_scores.values())
        normalized_scores: Dict[str, float] = {}

        if total_score > 0:
            for cat, score in raw_scores.items():
                normalized_scores[cat.value] = round(score / total_score, 3)
        else:
            normalized_scores = {cat.value: 0.25 for cat in raw_scores}

        # Determine Primary & Secondary Intents
        sorted_intents = sorted(raw_scores.items(), key=lambda x: x[1], reverse=True)
        top_category, top_score = sorted_intents[0]
        second_category, second_score = sorted_intents[1]

        # Calculate Confidence Score (0.0 to 1.0)
        if total_score == 0:
            confidence = 0.30
            reasoning.append("No strong keyword matches found across intent categories.")
        else:
            margin = top_score - second_score
            confidence = min(0.98, max(0.40, round(0.50 + (margin / (top_score + 1.0)) * 0.45, 2)))

        for kw in matched_keywords_per_intent[top_category]:
            entities.keywords_matched.append(kw)

        reasoning.append(f"Primary intent candidate: '{top_category.value}' with raw score {top_score:.1f}")
        if matched_keywords_per_intent[top_category]:
            reasoning.append(f"Matched key terms: {', '.join(matched_keywords_per_intent[top_category])}")

        # Step 3: Ambiguity / Edge Case Detection
        is_ambiguous = False
        ambiguity_reasons = []

        # Dual Intent Ambiguity (e.g., Email contains strong Payment Query AND Dispute signals)
        if top_score >= 4.0 and second_score >= 4.0 and (second_score / top_score) >= 0.55:
            is_ambiguous = True
            ambiguity_reasons.append(
                f"Dual competing intent detected between '{top_category.value}' (score {top_score:.1f}) "
                f"and '{second_category.value}' (score {second_score:.1f})."
            )

        # Pseudo-Invoice Phishing Ambiguity
        if (top_category == IntentCategory.INVOICE_SUBMISSION and raw_scores[IntentCategory.SPAM] >= 3.0) or \
           (top_category == IntentCategory.SPAM and raw_scores[IntentCategory.INVOICE_SUBMISSION] >= 3.0):
            is_ambiguous = True
            ambiguity_reasons.append(
                "Email contains invoice elements but also triggered security/spam flags (potential pseudo-invoice phishing)."
            )

        # Low Confidence Threshold
        if confidence < 0.65 and not is_ambiguous:
            is_ambiguous = True
            ambiguity_reasons.append(f"Classification confidence score {confidence:.2f} is below safety threshold (0.65).")

        if is_ambiguous:
            reasoning.extend(ambiguity_reasons)
            primary_intent = IntentCategory.AMBIGUOUS
            reasoning.append("Flagged for Human-in-the-Loop (HITL) Triage due to classification ambiguity.")
        else:
            primary_intent = top_category

        return ClassificationResult(
            email_id=email.id,
            primary_intent=primary_intent,
            confidence_score=confidence if not is_ambiguous else round(confidence * 0.85, 2),
            reasoning=reasoning,
            entities=entities,
            is_ambiguous=is_ambiguous,
            secondary_intents=normalized_scores
        )

    def _extract_entities(self, email: Email) -> ExtractedEntities:
        text = f"{email.subject}\n{email.body}"

        # Invoice Number Regex: match INV-12345, INV-2026-881, INV#9042, etc. (avoid matching "INV-SUBMISSION")
        inv_match = re.search(r'\b(?:inv|invoice)[#\s:-]*([A-Z0-9]{2,6}(?:-[A-Z0-9]{2,6})+|\d{3,8})\b', text, re.IGNORECASE)
        invoice_number = None
        if inv_match:
            raw_inv = inv_match.group(1).upper()
            if not raw_inv.startswith("INV"):
                invoice_number = f"INV-{raw_inv}"
            else:
                invoice_number = raw_inv

        # PO Number Regex
        po_match = re.search(r'\b(?:po|p\.o\.)[#\s:-]*([A-Z0-9-]{3,12})\b', text, re.IGNORECASE)
        po_number = None
        if po_match:
            raw_po = po_match.group(1).upper()
            po_number = raw_po if raw_po.startswith("PO") else f"PO-{raw_po}"

        # Amount extraction
        amount_match = re.search(r'(?:\$|USD\s*|EUR\s*|GBP\s*)([0-9,]+\.[0-9]{2}|[0-9,]+)', text, re.IGNORECASE)
        amount = None
        if amount_match:
            try:
                raw_amt = amount_match.group(1).replace(',', '')
                amount = float(raw_amt)
            except ValueError:
                amount = None

        # Currency
        currency = "USD"
        if "EUR" in text or "€" in text:
            currency = "EUR"
        elif "GBP" in text or "£" in text:
            currency = "GBP"

        # Due date
        date_match = re.search(r'(?:due date|due by|payable by)[:\s]*([A-Z][a-z]+\s+\d{1,2},\s*\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})', text, re.IGNORECASE)
        due_date = date_match.group(1) if date_match else None

        # Vendor Name
        sender_parts = email.sender.split("<")
        vendor_name = sender_parts[0].strip().replace('"', '') if len(sender_parts) > 1 else email.sender.split("@")[0].title()

        # Urgency & Sentiment
        urgency = PriorityLevel.MEDIUM
        if any(term in text.lower() for term in ["urgent", "asap", "immediately", "past due", "overdue", "legal action"]):
            urgency = PriorityLevel.HIGH
        elif "dispute" in text.lower() or "breach" in text.lower():
            urgency = PriorityLevel.URGENT
        elif any(term in text.lower() for term in ["fyi", "routine", "monthly statement"]):
            urgency = PriorityLevel.LOW

        sentiment = "NEUTRAL"
        if any(term in text.lower() for term in ["disappointed", "angry", "frustrated", "unacceptable", "terrible"]):
            sentiment = "NEGATIVE"
        elif any(term in text.lower() for term in ["thank you", "thanks", "appreciated", "great"]):
            sentiment = "POSITIVE"

        return ExtractedEntities(
            invoice_number=invoice_number,
            po_number=po_number,
            amount=amount,
            currency=currency,
            due_date=due_date,
            vendor_name=vendor_name,
            sentiment=sentiment,
            urgency=urgency
        )

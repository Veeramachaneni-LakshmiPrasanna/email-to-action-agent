"""
Data models for Autonomous Email-to-Action Agent.
"""
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional
from enum import Enum
import datetime
import uuid

class IntentCategory(str, Enum):
    INVOICE_SUBMISSION = "INVOICE_SUBMISSION"
    PAYMENT_QUERY = "PAYMENT_QUERY"
    DISPUTE = "DISPUTE"
    SPAM = "SPAM"
    AMBIGUOUS = "AMBIGUOUS"

class ActionType(str, Enum):
    LOG_INVOICE = "LOG_INVOICE"
    DRAFT_REPLY = "DRAFT_REPLY"
    CREATE_DISPUTE_TICKET = "CREATE_DISPUTE_TICKET"
    QUARANTINE_SPAM = "QUARANTINE_SPAM"
    ESCALATE_TO_HITL = "ESCALATE_TO_HITL"

class PriorityLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    URGENT = "URGENT"

@dataclass
class Email:
    id: str
    sender: str
    recipient: str
    subject: str
    body: str
    timestamp: str
    attachments: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class ExtractedEntities:
    invoice_number: Optional[str] = None
    po_number: Optional[str] = None
    amount: Optional[float] = None
    currency: str = "USD"
    due_date: Optional[str] = None
    vendor_name: Optional[str] = None
    sentiment: str = "NEUTRAL"
    urgency: PriorityLevel = PriorityLevel.MEDIUM
    keywords_matched: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        res = asdict(self)
        res['urgency'] = self.urgency.value if isinstance(self.urgency, PriorityLevel) else self.urgency
        return res

@dataclass
class ClassificationResult:
    email_id: str
    primary_intent: IntentCategory
    confidence_score: float  # 0.0 to 1.0
    reasoning: List[str]
    entities: ExtractedEntities
    is_ambiguous: bool = False
    secondary_intents: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "email_id": self.email_id,
            "primary_intent": self.primary_intent.value if isinstance(self.primary_intent, IntentCategory) else self.primary_intent,
            "confidence_score": self.confidence_score,
            "reasoning": self.reasoning,
            "entities": self.entities.to_dict(),
            "is_ambiguous": self.is_ambiguous,
            "secondary_intents": self.secondary_intents
        }

@dataclass
class ActionResult:
    action_id: str
    email_id: str
    action_type: ActionType
    status: str  # EXECUTED, PENDING_REVIEW, QUARANTINED, DRAFTED
    summary: str
    details: Dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.datetime.now(datetime.timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_id": self.action_id,
            "email_id": self.email_id,
            "action_type": self.action_type.value if isinstance(self.action_type, ActionType) else self.action_type,
            "status": self.status,
            "summary": self.summary,
            "details": self.details,
            "timestamp": self.timestamp
        }

@dataclass
class AuditRecord:
    audit_id: str
    email_id: str
    sender: str
    subject: str
    classified_intent: str
    confidence_score: float
    reasoning: List[str]
    is_ambiguous: bool
    action_type: str
    action_status: str
    action_summary: str
    action_payload: Dict[str, Any]
    timestamp: str
    integrity_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

"""
Audit Trail Manager providing clear, verifiable audit records with cryptographic SHA-256 integrity hashes.
"""
import hashlib
import json
import csv
import io
import datetime
from typing import List, Dict, Any, Optional
from .models import AuditRecord, Email, ClassificationResult, ActionResult

class AuditTrailManager:
    """
    Manages audit records for all processed emails.
    """

    def __init__(self):
        self.records: List[AuditRecord] = []

    def record_transaction(self, email: Email, classification: ClassificationResult, action_result: ActionResult) -> AuditRecord:
        audit_id = f"AUD-{len(self.records) + 1:04d}"
        timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()

        # Build raw hash content
        raw_content = f"{audit_id}:{email.id}:{classification.primary_intent}:{action_result.action_type}:{timestamp}"
        integrity_hash = hashlib.sha256(raw_content.encode('utf-8')).hexdigest()

        record = AuditRecord(
            audit_id=audit_id,
            email_id=email.id,
            sender=email.sender,
            subject=email.subject,
            classified_intent=classification.primary_intent.value if hasattr(classification.primary_intent, 'value') else str(classification.primary_intent),
            confidence_score=classification.confidence_score,
            reasoning=classification.reasoning,
            is_ambiguous=classification.is_ambiguous,
            action_type=action_result.action_type.value if hasattr(action_result.action_type, 'value') else str(action_result.action_type),
            action_status=action_result.status,
            action_summary=action_result.summary,
            action_payload=action_result.details,
            timestamp=timestamp,
            integrity_hash=integrity_hash
        )

        self.records.append(record)
        return record

    def get_all_records(self) -> List[Dict[str, Any]]:
        return [r.to_dict() for r in self.records]

    def get_record_by_email_id(self, email_id: str) -> Optional[Dict[str, Any]]:
        for r in self.records:
            if r.email_id == email_id:
                return r.to_dict()
        return None

    def export_json(self) -> str:
        return json.dumps([r.to_dict() for r in self.records], indent=2)

    def export_csv(self) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Audit ID", "Email ID", "Timestamp", "Sender", "Subject",
            "Classified Intent", "Confidence", "Is Ambiguous",
            "Action Type", "Action Status", "Action Summary", "Integrity Hash"
        ])

        for r in self.records:
            writer.writerow([
                r.audit_id,
                r.email_id,
                r.timestamp,
                r.sender,
                r.subject,
                r.classified_intent,
                r.confidence_score,
                r.is_ambiguous,
                r.action_type,
                r.action_status,
                r.action_summary,
                r.integrity_hash
            ])

        return output.getvalue()

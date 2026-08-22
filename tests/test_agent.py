"""
Unit tests for Autonomous Email-to-Action Agent.
"""
import unittest
import json
import os
from agent.models import Email, IntentCategory, ActionType
from agent.classifier import IntentClassifier
from agent.executor import ActionExecutor
from agent.audit import AuditTrailManager

class TestEmailToActionAgent(unittest.TestCase):

    def setUp(self):
        self.classifier = IntentClassifier()
        self.executor = ActionExecutor()
        self.audit_manager = AuditTrailManager()

        # Load sample inbox
        sample_path = os.path.join("data", "sample_inbox.json")
        with open(sample_path, 'r', encoding='utf-8') as f:
            self.raw_data = json.load(f)

        self.emails = [
            Email(
                id=item["id"],
                sender=item["sender"],
                recipient=item["recipient"],
                subject=item["subject"],
                body=item["body"],
                timestamp=item["timestamp"],
                attachments=item.get("attachments", []),
                metadata=item.get("metadata", {})
            ) for item in self.raw_data
        ]

    def test_invoice_submission_classification(self):
        # EML-001 is a clear invoice submission
        email = self.emails[0]
        res = self.classifier.classify(email)
        self.assertEqual(res.primary_intent, IntentCategory.INVOICE_SUBMISSION)
        self.assertFalse(res.is_ambiguous)
        self.assertIsNotNone(res.entities.invoice_number)
        self.assertEqual(res.entities.amount, 3450.0)

        # Test Action
        action = self.executor.execute(email, res)
        self.assertEqual(action.action_type, ActionType.LOG_INVOICE)
        self.assertEqual(action.status, "EXECUTED")

    def test_payment_query_classification(self):
        # EML-002 is a payment query
        email = self.emails[1]
        res = self.classifier.classify(email)
        self.assertEqual(res.primary_intent, IntentCategory.PAYMENT_QUERY)

        action = self.executor.execute(email, res)
        self.assertEqual(action.action_type, ActionType.DRAFT_REPLY)
        self.assertEqual(action.status, "DRAFTED")
        self.assertIn("INV-9042", action.details["drafted_reply"]["body"])

    def test_dispute_classification(self):
        # EML-003 is a dispute
        email = self.emails[2]
        res = self.classifier.classify(email)
        self.assertEqual(res.primary_intent, IntentCategory.DISPUTE)

        action = self.executor.execute(email, res)
        self.assertEqual(action.action_type, ActionType.CREATE_DISPUTE_TICKET)
        self.assertEqual(action.status, "EXECUTED")
        self.assertIn("DSP-", action.details["ticket"]["ticket_id"])

    def test_spam_quarantine(self):
        # EML-004 is spam
        email = self.emails[3]
        res = self.classifier.classify(email)
        self.assertEqual(res.primary_intent, IntentCategory.SPAM)

        action = self.executor.execute(email, res)
        self.assertEqual(action.action_type, ActionType.QUARANTINE_SPAM)
        self.assertEqual(action.status, "QUARANTINED")

    def test_ambiguous_borderline_email(self):
        # EML-009 contains dual intent (Payment Query AND Dispute)
        email = self.emails[8]
        res = self.classifier.classify(email)
        self.assertTrue(res.is_ambiguous)
        self.assertEqual(res.primary_intent, IntentCategory.AMBIGUOUS)

        action = self.executor.execute(email, res)
        self.assertEqual(action.action_type, ActionType.ESCALATE_TO_HITL)
        self.assertEqual(action.status, "PENDING_REVIEW")

        # EML-010 is pseudo-invoice phishing (Invoice + Spam domain)
        email_phish = self.emails[9]
        res_phish = self.classifier.classify(email_phish)
        self.assertTrue(res_phish.is_ambiguous)
        self.assertEqual(res_phish.primary_intent, IntentCategory.AMBIGUOUS)

    def test_audit_trail_logging_and_integrity(self):
        email = self.emails[0]
        res = self.classifier.classify(email)
        action = self.executor.execute(email, res)
        audit_rec = self.audit_manager.record_transaction(email, res, action)

        self.assertIsNotNone(audit_rec.integrity_hash)
        self.assertEqual(len(audit_rec.integrity_hash), 64)  # SHA-256 hex length
        self.assertEqual(len(self.audit_manager.get_all_records()), 1)

        # Check export
        json_export = self.audit_manager.export_json()
        csv_export = self.audit_manager.export_csv()
        self.assertIn("INV-2026-881", json_export)
        self.assertIn("AUD-0001", csv_export)

if __name__ == "__main__":
    unittest.main()

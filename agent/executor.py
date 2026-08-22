"""
Autonomous Action Execution Engine for category-specific action processing.
"""
import uuid
import datetime
from typing import Dict, List, Any
from .models import Email, ClassificationResult, ActionResult, IntentCategory, ActionType, PriorityLevel

class ActionExecutor:
    """
    Executes specific autonomous actions based on email intent classification results.
    Maintains internal ledger state for Invoices, Disputes, Tasks, and Quarantine.
    """

    def __init__(self):
        # Simulated ERP / Internal Databases
        self.invoice_ledger: List[Dict[str, Any]] = [
            {
                "invoice_number": "INV-9042",
                "vendor_name": "Apex Consulting Ltd",
                "amount": 4200.00,
                "currency": "USD",
                "status": "APPROVED_SCHEDULED",
                "due_date": "2026-08-28",
                "payment_date": "2026-08-28",
                "po_number": "PO-8812"
            },
            {
                "invoice_number": "INV-8120",
                "vendor_name": "TechSupplies Corp",
                "amount": 1850.50,
                "currency": "USD",
                "status": "PAID",
                "due_date": "2026-08-10",
                "payment_date": "2026-08-12",
                "po_number": "PO-7741"
            }
        ]

        self.dispute_tickets: List[Dict[str, Any]] = []
        self.hitl_queue: List[Dict[str, Any]] = []
        self.quarantine_ledger: List[Dict[str, Any]] = []
        self.drafted_replies: List[Dict[str, Any]] = []

    def execute(self, email: Email, classification: ClassificationResult) -> ActionResult:
        intent = classification.primary_intent

        if intent == IntentCategory.INVOICE_SUBMISSION:
            return self._handle_invoice_submission(email, classification)
        elif intent == IntentCategory.PAYMENT_QUERY:
            return self._handle_payment_query(email, classification)
        elif intent == IntentCategory.DISPUTE:
            return self._handle_dispute(email, classification)
        elif intent == IntentCategory.SPAM:
            return self._handle_spam(email, classification)
        elif intent == IntentCategory.AMBIGUOUS or classification.is_ambiguous:
            return self._handle_ambiguous(email, classification)
        else:
            return self._handle_ambiguous(email, classification)

    def _handle_invoice_submission(self, email: Email, classification: ClassificationResult) -> ActionResult:
        entities = classification.entities
        inv_num = entities.invoice_number or f"INV-{uuid.uuid4().hex[:6].upper()}"
        amount = entities.amount or 0.0
        vendor = entities.vendor_name or email.sender.split("@")[0].title()
        due_date = entities.due_date or (datetime.date.today() + datetime.timedelta(days=30)).isoformat()

        ledger_entry = {
            "invoice_number": inv_num,
            "vendor_name": vendor,
            "amount": amount,
            "currency": entities.currency,
            "po_number": entities.po_number or "N/A",
            "due_date": due_date,
            "status": "LOGGED_PENDING_APPROVAL",
            "logged_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "source_email_id": email.id
        }
        self.invoice_ledger.append(ledger_entry)

        ack_reply = {
            "to": email.sender,
            "subject": f"Re: {email.subject} - Invoice Ingested [{inv_num}]",
            "body": (
                f"Dear {vendor},\n\n"
                f"Thank you for submitting invoice {inv_num}. We have successfully logged this invoice into our AP ledger.\n\n"
                f"Summary of Logged Details:\n"
                f" - Invoice #: {inv_num}\n"
                f" - Amount: {entities.currency} {amount:,.2f}\n"
                f" - Due Date: {due_date}\n\n"
                f"Your invoice is currently undergoing standard payment verification. You will receive payout notification upon approval.\n\n"
                f"Best regards,\nAccounts Payable Automated System"
            )
        }
        self.drafted_replies.append(ack_reply)

        return ActionResult(
            action_id=f"ACT-{uuid.uuid4().hex[:8].upper()}",
            email_id=email.id,
            action_type=ActionType.LOG_INVOICE,
            status="EXECUTED",
            summary=f"Logged Invoice {inv_num} (${amount:,.2f}) into AP Ledger & queued receipt acknowledgment.",
            details={
                "ledger_entry": ledger_entry,
                "drafted_acknowledgment": ack_reply
            }
        )

    def _handle_payment_query(self, email: Email, classification: ClassificationResult) -> ActionResult:
        entities = classification.entities
        inv_num = entities.invoice_number

        found_entry = None
        if inv_num:
            for entry in self.invoice_ledger:
                if entry["invoice_number"].upper() == inv_num.upper():
                    found_entry = entry
                    break

        if found_entry:
            reply_body = (
                f"Hello {found_entry['vendor_name']},\n\n"
                f"Regarding your query for Invoice {found_entry['invoice_number']}:\n"
                f" - Current Status: {found_entry['status']}\n"
                f" - Scheduled Disbursement Date: {found_entry.get('payment_date', found_entry['due_date'])}\n"
                f" - Total Amount: {found_entry['currency']} {found_entry['amount']:,.2f}\n\n"
                f"If you require further assistance or need remittance advice, please respond to this email thread.\n\n"
                f"Best regards,\nAccounts Receivable Team"
            )
        else:
            search_ref = inv_num or "referenced in your request"
            reply_body = (
                f"Hello,\n\n"
                f"Thank you for reaching out regarding payment status for {search_ref}.\n"
                f"We could not locate an active invoice record matching this exact reference in our immediate ledger.\n"
                f"Please verify the Invoice Number and PO Number, or attach a copy of the invoice so we can investigate promptly.\n\n"
                f"Best regards,\nAccounts Receivable Team"
            )

        reply_draft = {
            "to": email.sender,
            "subject": f"Re: {email.subject}",
            "body": reply_body
        }
        self.drafted_replies.append(reply_draft)

        return ActionResult(
            action_id=f"ACT-{uuid.uuid4().hex[:8].upper()}",
            email_id=email.id,
            action_type=ActionType.DRAFT_REPLY,
            status="DRAFTED",
            summary=f"Cross-referenced ledger and auto-drafted payment status reply for {inv_num or 'query'}.",
            details={
                "matched_ledger_record": found_entry,
                "drafted_reply": reply_draft
            }
        )

    def _handle_dispute(self, email: Email, classification: ClassificationResult) -> ActionResult:
        entities = classification.entities
        ticket_id = f"DSP-{uuid.uuid4().hex[:6].upper()}"

        ticket = {
            "ticket_id": ticket_id,
            "email_id": email.id,
            "sender": email.sender,
            "subject": email.subject,
            "priority": entities.urgency.value if hasattr(entities.urgency, 'value') else entities.urgency,
            "disputed_invoice": entities.invoice_number or "N/A",
            "disputed_amount": entities.amount,
            "status": "OPEN_ESCALATED",
            "assigned_team": "Billing Disputes & Compliance",
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "notes": f"Dispute signal identified. Sentiment: {entities.sentiment}."
        }
        self.dispute_tickets.append(ticket)

        interim_reply = {
            "to": email.sender,
            "subject": f"Re: {email.subject} [Dispute Ticket: {ticket_id}]",
            "body": (
                f"Dear Customer / Vendor,\n\n"
                f"We have formally received your notice regarding '{email.subject}'.\n"
                f"A high-priority Dispute Escalation Ticket [{ticket_id}] has been opened and assigned to our Billing Compliance Manager.\n\n"
                f"Ticket Reference: {ticket_id}\n"
                f"Assigned Team: Billing Disputes & Compliance\n"
                f"Resolution SLA: 24-48 Business Hours\n\n"
                f"We take billing discrepancies seriously and will investigate this matter immediately.\n\n"
                f"Best regards,\nCustomer Resolution Team"
            )
        }
        self.drafted_replies.append(interim_reply)

        return ActionResult(
            action_id=f"ACT-{uuid.uuid4().hex[:8].upper()}",
            email_id=email.id,
            action_type=ActionType.CREATE_DISPUTE_TICKET,
            status="EXECUTED",
            summary=f"Created Dispute Ticket {ticket_id} (Priority: {ticket['priority']}) and drafted interim acknowledgment.",
            details={
                "ticket": ticket,
                "drafted_acknowledgment": interim_reply
            }
        )

    def _handle_spam(self, email: Email, classification: ClassificationResult) -> ActionResult:
        quarantine_entry = {
            "quarantine_id": f"QRN-{uuid.uuid4().hex[:6].upper()}",
            "email_id": email.id,
            "sender": email.sender,
            "subject": email.subject,
            "confidence": classification.confidence_score,
            "quarantined_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "reason": classification.reasoning
        }
        self.quarantine_ledger.append(quarantine_entry)

        return ActionResult(
            action_id=f"ACT-{uuid.uuid4().hex[:8].upper()}",
            email_id=email.id,
            action_type=ActionType.QUARANTINE_SPAM,
            status="QUARANTINED",
            summary=f"Quarantined unsolicited/spam email from {email.sender}. Auto-replies suppressed.",
            details={
                "quarantine_record": quarantine_entry,
                "auto_reply_suppressed": True
            }
        )

    def _handle_ambiguous(self, email: Email, classification: ClassificationResult) -> ActionResult:
        hitl_id = f"HITL-{uuid.uuid4().hex[:6].upper()}"

        suggested_action = "MANUAL_REVIEW"
        top_intents = classification.secondary_intents

        triage_item = {
            "triage_id": hitl_id,
            "email_id": email.id,
            "sender": email.sender,
            "subject": email.subject,
            "confidence": classification.confidence_score,
            "secondary_intents": top_intents,
            "ambiguity_reason": classification.reasoning,
            "status": "PENDING_OPERATOR_REVIEW",
            "suggested_actions": ["APPROVE_AS_INVOICE", "APPROVE_AS_DISPUTE", "FLAG_AS_SPAM", "OVERRIDE_AND_REPLY"],
            "flagged_at": datetime.datetime.now(datetime.timezone.utc).isoformat()
        }
        self.hitl_queue.append(triage_item)

        return ActionResult(
            action_id=f"ACT-{uuid.uuid4().hex[:8].upper()}",
            email_id=email.id,
            action_type=ActionType.ESCALATE_TO_HITL,
            status="PENDING_REVIEW",
            summary=f"Escalated email to Human-in-the-Loop Triage Queue (Triage ID: {hitl_id}).",
            details={
                "triage_item": triage_item,
                "suggested_next_steps": "Human operator review required due to ambiguous intent triggers."
            }
        )

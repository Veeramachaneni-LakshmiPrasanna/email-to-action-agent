"""
Command-Line Interface (CLI) for Autonomous Email-to-Action Agent.
"""
import argparse
import json
import os
import sys
from typing import List

from .models import Email
from .classifier import IntentClassifier
from .executor import ActionExecutor
from .audit import AuditTrailManager

def process_inbox(inbox_path: str, export_json_path: str = None, export_csv_path: str = None):
    if not os.path.exists(inbox_path):
        print(f"[ERROR] Inbox file not found: {inbox_path}")
        sys.exit(1)

    with open(inbox_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    emails: List[Email] = []
    for item in data:
        emails.append(Email(
            id=item["id"],
            sender=item["sender"],
            recipient=item["recipient"],
            subject=item["subject"],
            body=item["body"],
            timestamp=item["timestamp"],
            attachments=item.get("attachments", []),
            metadata=item.get("metadata", {})
        ))

    classifier = IntentClassifier()
    executor = ActionExecutor()
    audit_manager = AuditTrailManager()

    print("\n" + "="*80)
    print(f" AUTONOMOUS EMAIL-TO-ACTION AGENT - BATCH PROCESSING ({len(emails)} emails)")
    print("="*80 + "\n")

    for email in emails:
        # Step 1: Classify
        classification = classifier.classify(email)

        # Step 2: Execute Action
        action_result = executor.execute(email, classification)

        # Step 3: Record Audit
        audit_record = audit_manager.record_transaction(email, classification, action_result)

        intent_str = classification.primary_intent.value if hasattr(classification.primary_intent, 'value') else str(classification.primary_intent)
        ambiguity_flag = " [HITL AMBIGUOUS]" if classification.is_ambiguous else ""

        print(f"[{audit_record.audit_id}] Email: {email.id} | Sender: {email.sender}")
        print(f"  Subject:     \"{email.subject}\"")
        print(f"  Intent:      {intent_str}{ambiguity_flag} (Confidence: {classification.confidence_score:.2f})")
        print(f"  Action:      {action_result.action_type} -> Status: {action_result.status}")
        print(f"  Summary:     {action_result.summary}")
        print(f"  Hash:        {audit_record.integrity_hash[:16]}...")
        print("-" * 80)

    print("\n" + "="*80)
    print(f" SUMMARY STATS")
    print("="*80)
    records = audit_manager.get_all_records()
    intents_count = {}
    actions_count = {}
    ambiguous_count = 0

    for r in records:
        intents_count[r["classified_intent"]] = intents_count.get(r["classified_intent"], 0) + 1
        actions_count[r["action_type"]] = actions_count.get(r["action_type"], 0) + 1
        if r["is_ambiguous"]:
            ambiguous_count += 1

    print(f" Total Emails Processed:  {len(records)}")
    print(f" Intent Breakdown:         {json.dumps(intents_count)}")
    print(f" Actions Executed:         {json.dumps(actions_count)}")
    print(f" Ambiguous (HITL Flagged): {ambiguous_count}")
    print("="*80 + "\n")

    if export_json_path:
        with open(export_json_path, 'w', encoding='utf-8') as f:
            f.write(audit_manager.export_json())
        print(f"[SUCCESS] Audit trail exported to JSON: {export_json_path}")

    if export_csv_path:
        with open(export_csv_path, 'w', encoding='utf-8') as f:
            f.write(audit_manager.export_csv())
        print(f"[SUCCESS] Audit trail exported to CSV: {export_csv_path}")

def main():
    parser = argparse.ArgumentParser(description="Autonomous Email-to-Action Agent CLI")
    parser.add_argument("--inbox", type=str, default="data/sample_inbox.json", help="Path to sample inbox JSON file")
    parser.add_argument("--export-json", type=str, default=None, help="Export audit log to JSON path")
    parser.add_argument("--export-csv", type=str, default=None, help="Export audit log to CSV path")

    args = parser.parse_args()
    process_inbox(args.inbox, args.export_json, args.export_csv)

if __name__ == "__main__":
    main()

"""
REST API and Web Server for Autonomous Email-to-Action Agent.
Serves static web files and provides REST endpoints for batch processing, live simulation, HITL triage, and audit trail export.
"""
import http.server
import socketserver
import json
import os
import urllib.parse
from typing import Dict, Any

from agent.models import Email
from agent.classifier import IntentClassifier
from agent.executor import ActionExecutor
from agent.audit import AuditTrailManager

PORT = 8080
PUBLIC_DIR = os.path.join(os.path.dirname(__file__), "public")
DATA_FILE = os.path.join(os.path.dirname(__file__), "data", "sample_inbox.json")

# Global Agent State
classifier = IntentClassifier()
executor = ActionExecutor()
audit_manager = AuditTrailManager()

def load_sample_emails():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

# Pre-run initial batch processing on server start
sample_data = load_sample_emails()
initial_emails = [
    Email(
        id=item["id"],
        sender=item["sender"],
        recipient=item["recipient"],
        subject=item["subject"],
        body=item["body"],
        timestamp=item["timestamp"],
        attachments=item.get("attachments", []),
        metadata=item.get("metadata", {})
    ) for item in sample_data
]

for email in initial_emails:
    cls_res = classifier.classify(email)
    act_res = executor.execute(email, cls_res)
    audit_manager.record_transaction(email, cls_res, act_res)

class AgentRequestHandler(http.server.SimpleHTTPRequestHandler):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=PUBLIC_DIR, **kwargs)

    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path

        if path == "/api/inbox":
            self._send_json(load_sample_emails())
        elif path == "/api/audit_trail":
            self._send_json(audit_manager.get_all_records())
        elif path == "/api/audit_trail/export_json":
            self._send_file(audit_manager.export_json(), "audit_trail.json", "application/json")
        elif path == "/api/audit_trail/export_csv":
            self._send_file(audit_manager.export_csv(), "audit_trail.csv", "text/csv")
        elif path == "/api/ledger":
            self._send_json({
                "invoice_ledger": executor.invoice_ledger,
                "dispute_tickets": executor.dispute_tickets,
                "hitl_queue": executor.hitl_queue,
                "quarantine_ledger": executor.quarantine_ledger,
                "drafted_replies": executor.drafted_replies
            })
        else:
            super().do_GET()

    def do_POST(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        content_length = int(self.headers.get('Content-Length', 0))
        body_data = self.rfile.read(content_length).decode('utf-8') if content_length > 0 else "{}"
        payload = json.loads(body_data) if body_data else {}

        if path == "/api/process_email":
            email_id = payload.get("id", f"EML-SIM-{os.urandom(3).hex().upper()}")
            email = Email(
                id=email_id,
                sender=payload.get("sender", "user@example.com"),
                recipient=payload.get("recipient", "ap@company.com"),
                subject=payload.get("subject", "No Subject"),
                body=payload.get("body", ""),
                timestamp=payload.get("timestamp", "2026-08-22T09:50:00Z"),
                attachments=payload.get("attachments", [])
            )

            cls_res = classifier.classify(email)
            act_res = executor.execute(email, cls_res)
            audit_rec = audit_manager.record_transaction(email, cls_res, act_res)

            self._send_json({
                "email": email.to_dict(),
                "classification": cls_res.to_dict(),
                "action": act_res.to_dict(),
                "audit_record": audit_rec.to_dict()
            })

        elif path == "/api/hitl/resolve":
            triage_id = payload.get("triage_id")
            decision = payload.get("decision", "APPROVED")
            notes = payload.get("notes", "Operator approved classification")

            found_item = None
            for item in executor.hitl_queue:
                if item["triage_id"] == triage_id:
                    item["status"] = f"RESOLVED_{decision.upper()}"
                    item["resolution_notes"] = notes
                    found_item = item
                    break

            self._send_json({
                "status": "SUCCESS",
                "message": f"HITL item {triage_id} resolved with decision: {decision}",
                "item": found_item
            })
        else:
            self.send_error(404, "Endpoint not found")

    def _send_json(self, data: Any, status: int = 200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        response_bytes = json.dumps(data, indent=2).encode('utf-8')
        self.send_header('Content-Length', str(len(response_bytes)))
        self.end_headers()
        self.wfile.write(response_bytes)

    def _send_file(self, content: str, filename: str, content_type: str):
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
        content_bytes = content.encode('utf-8')
        self.send_header('Content-Length', str(len(content_bytes)))
        self.end_headers()
        self.wfile.write(content_bytes)

class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True

def run_server():
    os.makedirs(PUBLIC_DIR, exist_ok=True)
    port = PORT
    httpd = None

    for p in range(PORT, PORT + 10):
        try:
            httpd = ReusableTCPServer(("", p), AgentRequestHandler)
            port = p
            break
        except OSError:
            continue

    if not httpd:
        print("[ERROR] Could not bind to any port in range 8080-8089.")
        return

    print(f"\n[SERVER] Autonomous Email-to-Action Agent Web Dashboard running at:")
    print(f"         http://localhost:{port}\n")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[SERVER] Server stopped.")

if __name__ == "__main__":
    run_server()

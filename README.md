# 🤖 AutoEmail AI - Autonomous Email-to-Action Agent

[![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![Test Suite](https://img.shields.io/badge/Tests-PASS%20(6%2F6)-success.svg)](https://github.com/)
[![Security](https://img.shields.io/badge/Security-Zero--Trust%20Phishing%20Defense-purple.svg)](https://github.com/)
[![Auditability](https://img.shields.io/badge/Audit-SHA--256%20Verifiable-emerald.svg)](https://github.com/)
[![UI Dashboard](https://img.shields.io/badge/UI-Interactive%20Web%20Dashboard-indigo.svg)](http://localhost:8080)

**AutoEmail AI** is an enterprise-grade **Autonomous Email-to-Action Agent** designed to ingest, classify, extract entities from, and execute automated business actions on incoming inbox emails. 

It automates accounts payable, customer service, billing compliance, and spam quarantine workflows with **zero manual intervention** for standard emails, while enforcing a **Human-in-the-Loop (HITL) safety threshold** for ambiguous, low-confidence, or pseudo-invoice phishing emails.

---

## 📐 System Architecture

```mermaid
graph TD
    A[Incoming Email / Stream / Webhook] --> B[Intent Classifier & Entity Extractor]
    B --> C{Confidence & Phishing Assessor}
    
    C -->|High Confidence ≥ 65%| D[Autonomous Action Executor]
    C -->|Low Conf < 65% / Dual Intent / Phishing Risk| E[Human-in-the-Loop Triage Queue]

    D -->|INVOICE_SUBMISSION| F[Log to AP Invoice Ledger & Draft Receipt]
    D -->|PAYMENT_QUERY| G[Query ERP Ledger & Draft Status Reply]
    D -->|DISPUTE| H[Create Dispute Ticket DSP-XXXX & Interim Reply]
    D -->|SPAM| I[Quarantine in Spam Ledger & Suppress Replies]

    E --> J[HITL Operator Review & Decision Sign-off]

    F --> K[Cryptographic SHA-256 Audit Trail]
    G --> K
    H --> K
    I --> K
    J --> K

    K --> L[Interactive Web Dashboard & JSON/CSV Export]
```

---

## ✨ Key Features & Intent Categories

### 1. Intent Categories & Autonomous Actions

| Category | Primary Intent | Autonomous Action Executed |
| :--- | :--- | :--- |
| 🧾 **Invoice Submission** | `INVOICE_SUBMISSION` | Parses Vendor Name, Invoice #, PO #, Amount, Due Date ➔ **Logs entry into Accounts Payable Ledger** ➔ Drafts receipt acknowledgment email. |
| 💬 **Payment Query** | `PAYMENT_QUERY` | Searches ERP Ledger for referenced invoice ➔ **Auto-drafts a personalized status reply** stating payout schedule & disbursement date. |
| ⚖️ **Dispute** | `DISPUTE` | Identifies billing errors/unauthorized fees ➔ **Opens a high-priority Dispute Ticket (`DSP-XXXX`)** ➔ Auto-drafts an interim response with SLA timelines. |
| 🚫 **Spam** | `SPAM` | Detects marketing blasts, crypto scams & untrusted domains ➔ **Quarantines email in Spam Ledger** ➔ Updates domain filters ➔ Suppresses auto-replies. |
| 🛡️ **Ambiguous / Borderline** | `AMBIGUOUS` *(HITL)* | Detects dual-intent emails (e.g. Payment Query + Late Fee Dispute) or pseudo-invoice phishing ➔ **Routes to Human-in-the-Loop Triage Queue** for operator sign-off. |

### 2. Enterprise Security & Anti-Phishing Guardrails
- **Pseudo-Invoice Phishing Defense**: Flags fake invoice scams (`@verify-bank-now.info`, suspicious wire demands) and routes them to human inspection.
- **Safety Confidence Threshold**: Any classification below **65% confidence** is blocked from automated execution and sent to the HITL Queue.
- **Auto-Reply Suppression**: Completely suppresses automated email responses for spam to protect corporate domain reputation.

### 3. Cryptographic SHA-256 Audit Trail
- Every transaction generates a **64-character SHA-256 integrity hash**, recording the exact input email, classification confidence, reasoning chain, action payload, and timestamp for SOC 2, ISO 27001, and SOX auditability.
- One-click export to **JSON** and **CSV**.

### 4. Dynamic Web Dashboard & Live Simulator
- Built with a sleek dark glassmorphism UI, animated numerical stat counters, real-time inbox search/filtering, sender initials avatars, glowing intent badges, visual AI confidence gauges, slide-in toast notifications, and an **Interactive Live Email Simulator**.

---

## 📁 Directory Structure

```text
email-to-action-agent/
├── agent/                      # Core AI Agent Package
│   ├── __init__.py
│   ├── models.py               # Dataclass models (Email, ClassificationResult, ActionResult, AuditRecord)
│   ├── classifier.py           # Multi-intent classifier, keyword weighting & entity regex
│   ├── executor.py             # Category-specific action execution engine & simulated ERP state
│   ├── audit.py                # Cryptographic SHA-256 audit trail manager & exporters
│   └── cli.py                  # Standalone CLI batch processing script
├── data/
│   └── sample_inbox.json       # Batch of 10 realistic test emails including edge cases
├── public/                     # Web Dashboard Assets
│   ├── index.html              # HTML5 single-page application
│   ├── css/
│   │   └── styles.css          # Glassmorphism theme, glowing badges, gauge meters
│   └── js/
│       └── app.js              # Real-time search, animated stats, toast alerts, simulator
├── tests/                      # Automated Unit Test Suite
│   ├── __init__.py
│   └── test_agent.py           # 6 comprehensive Pytest / unittest cases
├── server.py                   # REST API & Web Dashboard HTTP Server (Port 8080)
└── README.md                   # Project Documentation
```

---

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.8 or higher installed.

### 1. Launch the Web Dashboard & REST Server
Run the following command in your terminal:
```powershell
python server.py
```
Open your browser and navigate to:
👉 **[http://localhost:8080](http://localhost:8080)**

---

### 2. Run the Batch CLI Tool (Command Line Mode)
To process an inbox batch and export audit logs:
```powershell
python agent/cli.py --inbox data/sample_inbox.json --export-json audit.json --export-csv audit.csv
```

---

### 3. Run Automated Unit Tests
To run the full test suite:
```powershell
python -m unittest discover -s tests -v
```

---

## 🔌 REST API Specification

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/api/inbox` | `GET` | Returns list of sample inbox emails. |
| `/api/process_email` | `POST` | Processes a live custom email payload; classifies intent & executes autonomous action. |
| `/api/hitl/resolve` | `POST` | Resolves an ambiguous item in the HITL Queue with human operator sign-off. |
| `/api/ledger` | `GET` | Returns current state of Invoices DB, Dispute Tickets, Drafted Replies, and Quarantine. |
| `/api/audit_trail` | `GET` | Returns full system transaction log records. |
| `/api/audit_trail/export_json` | `GET` | Downloads complete audit log as a JSON file. |
| `/api/audit_trail/export_csv` | `GET` | Downloads complete audit log as a CSV file. |

---

## 🔐 Production Integration (OAuth 2.0 & Webhooks)

In a production environment, the agent connects to real email systems without storing passwords:
1. **Google Workspace / Microsoft 365 (OAuth 2.0)**: Connects via Gmail API or Microsoft Graph API using service accounts and OAuth 2.0 access tokens.
2. **Inbound Email Webhooks (SendGrid / AWS SES / Mailgun)**: Inbound emails sent to `ap@yourcompany.com` trigger HTTPS Webhooks directly to `/api/process_email`.

---

## 📜 License
Licensed under the MIT License. Developed for enterprise email automation & accounts payable intelligence.

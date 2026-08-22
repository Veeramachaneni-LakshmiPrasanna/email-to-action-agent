// Global Dashboard State
let globalAuditData = [];
let globalLedgerData = {};
let globalEmailsMap = {};
let selectedEmailId = null;
let autoStreamInterval = null;
let searchQuery = "";

document.addEventListener("DOMContentLoaded", () => {
  initNavigation();
  initSubtabs();
  fetchDashboardData();
});

// Fetch all system data
async function fetchDashboardData() {
  try {
    const auditRes = await fetch('/api/audit_trail');
    globalAuditData = await auditRes.json();

    const ledgerRes = await fetch('/api/ledger');
    globalLedgerData = await ledgerRes.json();

    globalEmailsMap = {};
    globalAuditData.forEach(item => {
      globalEmailsMap[item.email_id] = item;
    });

    updateStatsCounters();
    renderInboxList();
    renderHITLQueue();
    renderLedgers();
    renderAuditTable();
  } catch (err) {
    console.error("Error fetching dashboard data:", err);
  }
}

// Toast Notification System
function showToast(message, type = "success") {
  const container = document.getElementById("toast-container");
  if (!container) return;

  const icon = type === "success" ? "fa-circle-check" : type === "warning" ? "fa-triangle-exclamation" : "fa-info-circle";
  const iconColor = type === "success" ? "#10b981" : type === "warning" ? "#f59e0b" : "#6366f1";

  const toast = document.createElement("div");
  toast.className = "toast";
  toast.innerHTML = `<i class="fa-solid ${icon}" style="color: ${iconColor}; font-size: 16px;"></i> <span>${message}</span>`;
  
  container.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 4000);
}

// Copy to Clipboard with Toast feedback
function copyToClipboard(text, label = "Text") {
  navigator.clipboard.writeText(text).then(() => {
    showToast(`Copied ${label} to clipboard!`, "info");
  }).catch(err => {
    console.error("Copy error:", err);
  });
}

// Animated Numerical Stat Counters
function updateStatsCounters() {
  const setElemAnimated = (id, targetVal) => {
    const el = document.getElementById(id);
    if (!el) return;
    const startVal = parseInt(el.textContent) || 0;
    if (startVal === targetVal) return;

    let current = startVal;
    const increment = targetVal > startVal ? 1 : -1;
    const timer = setInterval(() => {
      current += increment;
      el.textContent = current;
      if (current === targetVal) clearInterval(timer);
    }, 40);
  };

  setElemAnimated("stat-total-emails", globalAuditData.length);

  let invoices = 0, queries = 0, disputes = 0, hitl = 0, spam = 0;
  globalAuditData.forEach(r => {
    if (r.is_ambiguous) hitl++;
    else if (r.classified_intent === "INVOICE_SUBMISSION") invoices++;
    else if (r.classified_intent === "PAYMENT_QUERY") queries++;
    else if (r.classified_intent === "DISPUTE") disputes++;
    else if (r.classified_intent === "SPAM") spam++;
  });

  setElemAnimated("stat-invoices", invoices);
  setElemAnimated("stat-queries", queries);
  setElemAnimated("stat-disputes", disputes);
  setElemAnimated("stat-hitl", hitl);
  setElemAnimated("stat-spam", spam);

  const hitlBadge = document.getElementById("badge-hitl-count");
  if (hitlBadge) hitlBadge.textContent = hitl;
}

// Live Search Input Handler
function onSearchInput() {
  const input = document.getElementById("search-inbox-input");
  searchQuery = input ? input.value.toLowerCase().trim() : "";
  renderInboxList();
}

// Render Inbox Stream with Search & Filter
function renderInboxList() {
  const container = document.getElementById("email-list-container");
  const filterElem = document.getElementById("intent-filter");
  if (!container) return;
  const filter = filterElem ? filterElem.value : "ALL";
  container.innerHTML = "";

  const filtered = globalAuditData.filter(item => {
    const matchesFilter = (filter === "ALL") || (filter === "AMBIGUOUS" ? item.is_ambiguous : item.classified_intent === filter);
    
    if (!matchesFilter) return false;
    if (!searchQuery) return true;

    const haystack = `${item.sender} ${item.subject} ${item.action_summary} ${item.classified_intent}`.toLowerCase();
    return haystack.includes(searchQuery);
  });

  const countElem = document.getElementById("inbox-count");
  if (countElem) countElem.textContent = `${filtered.length} emails`;

  if (filtered.length === 0) {
    container.innerHTML = `<div class="empty-state"><i class="fa-solid fa-magnifying-glass"></i><p>No emails match search/filter criteria.</p></div>`;
    return;
  }

  filtered.forEach(item => {
    const isSelected = item.email_id === selectedEmailId ? "selected" : "";
    const intentTagClass = `tag-${item.is_ambiguous ? "AMBIGUOUS" : item.classified_intent}`;
    const intentLabel = item.is_ambiguous ? "HITL AMBIGUOUS" : item.classified_intent.replace("_", " ");
    const initial = getInitials(item.sender);

    const div = document.createElement("div");
    div.className = `email-item ${isSelected}`;
    div.onclick = () => selectEmail(item.email_id);
    div.innerHTML = `
      <div class="email-item-header">
        <div class="email-avatar-group">
          <div class="sender-avatar">${initial}</div>
          <span class="email-sender">${escapeHtml(item.sender)}</span>
        </div>
        <span class="intent-tag ${intentTagClass}">${intentLabel}</span>
      </div>
      <div class="email-subject">${escapeHtml(item.subject)}</div>
      <div class="email-snippet">${escapeHtml(item.action_summary)}</div>
      <div class="email-item-footer">
        <span style="font-size: 11px; color: var(--text-muted);">${formatTime(item.timestamp)}</span>
        <span style="font-weight: 700; font-size: 11px; color: #a5b4fc;">Conf: ${(item.confidence_score * 100).toFixed(0)}%</span>
      </div>
    `;
    container.appendChild(div);
  });

  if (!selectedEmailId && filtered.length > 0) {
    selectEmail(filtered[0].email_id);
  }
}

// Select Email to Inspect
function selectEmail(emailId) {
  selectedEmailId = emailId;
  renderInboxList();
  const record = globalEmailsMap[emailId];
  if (!record) return;

  const container = document.getElementById("email-detail-container");
  if (!container) return;

  const payload = record.action_payload || {};
  const isAmbig = record.is_ambiguous;
  const confPct = Math.round(record.confidence_score * 100);

  let gaugeClass = "gauge-high";
  if (confPct < 65) gaugeClass = "gauge-low";
  else if (confPct < 85) gaugeClass = "gauge-medium";

  let actionDetailsHTML = "";
  if (record.action_type === "LOG_INVOICE") {
    const entry = payload.ledger_entry || {};
    const replyBody = payload.drafted_acknowledgment?.body || "";
    actionDetailsHTML = `
      <div class="action-box LOG_INVOICE">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;">
          <h4 style="color: var(--intent-invoice);"><i class="fa-solid fa-circle-check"></i> Logged into AP Invoice Ledger</h4>
          <button class="btn btn-chip" onclick="copyToClipboard('${escapeHtml(entry.invoice_number)}', 'Invoice Number')">Copy Inv #</button>
        </div>
        <div style="font-size: 12px; margin-bottom: 10px; line-height: 1.6;">
          <strong>Invoice Number:</strong> ${entry.invoice_number || 'N/A'}<br>
          <strong>Vendor Name:</strong> ${escapeHtml(entry.vendor_name || 'N/A')}<br>
          <strong>Amount:</strong> ${entry.currency || '$'} ${entry.amount ? entry.amount.toLocaleString('en-US', {minimumFractionDigits: 2}) : '0.00'}<br>
          <strong>Due Date:</strong> ${entry.due_date || 'N/A'}
        </div>
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px;">
          <span style="font-size: 11px; color: var(--text-muted); font-weight: 700;">Drafted Acknowledgment Reply:</span>
          <button class="btn btn-chip" onclick="copyToClipboard(\`${escapeHtml(replyBody)}\`, 'Drafted Reply')"><i class="fa-regular fa-copy"></i> Copy Reply</button>
        </div>
        <div class="draft-email-preview">${escapeHtml(replyBody)}</div>
      </div>
    `;
  } else if (record.action_type === "DRAFT_REPLY") {
    const reply = payload.drafted_reply || {};
    const replyBody = reply.body || "";
    actionDetailsHTML = `
      <div class="action-box DRAFT_REPLY">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;">
          <h4 style="color: var(--intent-query);"><i class="fa-solid fa-paper-plane"></i> Auto-Drafted Payment Status Reply</h4>
          <button class="btn btn-chip" onclick="copyToClipboard(\`${escapeHtml(replyBody)}\`, 'Draft Reply')"><i class="fa-regular fa-copy"></i> Copy Reply</button>
        </div>
        <div class="draft-email-preview">${escapeHtml(replyBody)}</div>
      </div>
    `;
  } else if (record.action_type === "CREATE_DISPUTE_TICKET") {
    const ticket = payload.ticket || {};
    const replyBody = payload.drafted_acknowledgment?.body || "";
    actionDetailsHTML = `
      <div class="action-box CREATE_DISPUTE_TICKET">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;">
          <h4 style="color: var(--intent-dispute);"><i class="fa-solid fa-gavel"></i> Dispute Ticket Created [${ticket.ticket_id || 'DSP-001'}]</h4>
          <button class="btn btn-chip" onclick="copyToClipboard('${ticket.ticket_id}', 'Ticket Reference')">Copy Ticket ID</button>
        </div>
        <div style="font-size: 12px; margin-bottom: 10px;">
          <strong>Assigned Team:</strong> ${ticket.assigned_team || 'Compliance'} | <strong>Priority:</strong> ${ticket.priority || 'HIGH'}
        </div>
        <div class="draft-email-preview">${escapeHtml(replyBody)}</div>
      </div>
    `;
  } else if (record.action_type === "QUARANTINE_SPAM") {
    actionDetailsHTML = `
      <div class="action-box QUARANTINE_SPAM">
        <h4 style="color: var(--intent-spam); margin-bottom: 8px;"><i class="fa-solid fa-shield-virus"></i> Quarantined in Spam Ledger</h4>
        <p style="font-size: 12px; color: var(--text-secondary);">Email domain and content flagged. Automated response suppressed to protect domain reputation.</p>
      </div>
    `;
  } else if (record.action_type === "ESCALATE_TO_HITL") {
    const triage = payload.triage_item || {};
    actionDetailsHTML = `
      <div class="action-box ESCALATE_TO_HITL">
        <h4 style="color: var(--intent-hitl); margin-bottom: 8px;"><i class="fa-solid fa-user-shield"></i> Flagged for Human-in-the-Loop Review</h4>
        <p style="font-size: 12px; margin-bottom: 8px;"><strong>Triage ID:</strong> ${triage.triage_id || 'HITL-001'} | Status: <strong>${triage.status || 'PENDING'}</strong></p>
        <button class="btn btn-primary" style="padding: 6px 14px; font-size: 11px;" onclick="switchTab('tab-hitl')">
          Go to HITL Queue <i class="fa-solid fa-arrow-right"></i>
        </button>
      </div>
    `;
  }

  container.innerHTML = `
    <div style="display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; margin-bottom: 14px;">
      <div>
        <h3 style="font-family: var(--font-heading); font-size: 20px; font-weight: 700; margin-bottom: 4px;">${escapeHtml(record.subject)}</h3>
        <p style="font-size: 12px; color: var(--text-secondary);">From: <strong>${escapeHtml(record.sender)}</strong> &bull; ${formatTime(record.timestamp)}</p>
      </div>
      <span class="intent-tag tag-${isAmbig ? 'AMBIGUOUS' : record.classified_intent}">
        ${isAmbig ? 'HITL AMBIGUOUS' : record.classified_intent}
      </span>
    </div>

    <!-- Visual Confidence Gauge -->
    <div class="confidence-container">
      <div style="display: flex; flex-direction: column;">
        <span style="font-size: 10px; text-transform: uppercase; color: var(--text-muted); font-weight: 700;">AI Confidence</span>
        <span style="font-family: var(--font-heading); font-weight: 800; font-size: 20px; color: var(--text-primary);">${confPct}%</span>
      </div>
      <div class="gauge-bar-wrapper">
        <div class="gauge-bar-fill ${gaugeClass}" style="width: ${confPct}%;"></div>
      </div>
      <span style="font-size: 11px; font-weight: 600; color: ${confPct >= 65 ? '#10b981' : '#f43f5e'};">
        ${confPct >= 65 ? 'Automated Execution' : 'Safety Triage Flag'}
      </span>
    </div>

    <!-- AI Reasoning Breakdown -->
    <div class="detail-section">
      <h4><i class="fa-solid fa-brain"></i> Intent Classification & Reasoning Chain</h4>
      <ul class="reasoning-list">
        ${record.reasoning ? record.reasoning.map(r => `<li><i class="fa-solid fa-chevron-right"></i> ${escapeHtml(r)}</li>`).join('') : ''}
      </ul>
    </div>

    <!-- Autonomous Action Executed -->
    <div class="detail-section">
      <h4><i class="fa-solid fa-bolt"></i> Autonomous Action Executed</h4>
      <p style="font-size: 13px; font-weight: 600; margin-bottom: 12px;">${escapeHtml(record.action_summary)}</p>
      ${actionDetailsHTML}
    </div>

    <!-- Audit Metadata -->
    <div style="font-size: 11px; color: var(--text-muted); font-family: var(--font-mono); display: flex; justify-content: space-between; border-top: 1px solid var(--border-color); padding-top: 12px;">
      <span>Audit ID: ${record.audit_id}</span>
      <span style="cursor: pointer;" onclick="copyToClipboard('${record.integrity_hash}', 'SHA-256 Hash')">
        SHA-256: ${record.integrity_hash ? record.integrity_hash.substring(0, 24) : ''}... <i class="fa-regular fa-copy"></i>
      </span>
    </div>
  `;
}

// Render HITL Triage Queue
function renderHITLQueue() {
  const container = document.getElementById("hitl-queue-container");
  if (!container) return;
  const hitlItems = globalLedgerData.hitl_queue || [];
  container.innerHTML = "";

  if (hitlItems.length === 0) {
    container.innerHTML = `<div class="empty-state"><i class="fa-solid fa-user-check"></i><p>No items pending human review.</p></div>`;
    return;
  }

  hitlItems.forEach(item => {
    const isResolved = item.status && item.status.startsWith("RESOLVED");
    const statusBadge = isResolved ? `<span class="intent-tag tag-INVOICE_SUBMISSION">${item.status}</span>` : `<span class="intent-tag tag-AMBIGUOUS">PENDING REVIEW</span>`;

    const div = document.createElement("div");
    div.className = "detail-section";
    div.style.marginBottom = "16px";
    div.innerHTML = `
      <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px;">
        <span style="font-weight: 800; font-size: 15px; color: var(--intent-hitl); font-family: var(--font-heading);">${item.triage_id}</span>
        ${statusBadge}
      </div>
      <p style="font-size: 14px; font-weight: 700; margin-bottom: 4px;">Subject: "${escapeHtml(item.subject)}"</p>
      <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 10px;">From: ${escapeHtml(item.sender)}</p>
      <p style="font-size: 12px; color: #f59e0b; margin-bottom: 16px; background: rgba(245, 158, 11, 0.1); padding: 10px 14px; border-radius: 8px; border: 1px solid rgba(245, 158, 11, 0.25);">
        <i class="fa-solid fa-triangle-exclamation"></i> <strong>Ambiguity Reason:</strong> ${escapeHtml(item.ambiguity_reason ? (Array.isArray(item.ambiguity_reason) ? item.ambiguity_reason.join(" ") : item.ambiguity_reason) : "")}
      </p>

      ${!isResolved ? `
        <div style="display: flex; gap: 10px; flex-wrap: wrap;">
          <button class="btn btn-primary" style="background: linear-gradient(135deg, #10b981, #059669);" onclick="resolveHITL('${item.triage_id}', 'APPROVE_AS_INVOICE')">
            <i class="fa-solid fa-check"></i> Approve as Invoice
          </button>
          <button class="btn btn-primary" style="background: linear-gradient(135deg, #f59e0b, #d97706);" onclick="resolveHITL('${item.triage_id}', 'APPROVE_AS_DISPUTE')">
            <i class="fa-solid fa-gavel"></i> Approve as Dispute
          </button>
          <button class="btn btn-primary" style="background: linear-gradient(135deg, #f43f5e, #e11d48);" onclick="resolveHITL('${item.triage_id}', 'FLAG_AS_SPAM')">
            <i class="fa-solid fa-ban"></i> Quarantine Spam
          </button>
        </div>
      ` : `<p style="font-size: 13px; color: var(--intent-invoice); font-weight: 600;">Resolution Notes: ${escapeHtml(item.resolution_notes || "")}</p>`}
    `;
    container.appendChild(div);
  });
}

// Resolve HITL Queue Item
async function resolveHITL(triageId, decision) {
  try {
    const res = await fetch('/api/hitl/resolve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        triage_id: triageId,
        decision: decision,
        notes: `Operator selected decision: ${decision}`
      })
    });
    await res.json();
    showToast(`HITL Item ${triageId} resolved: ${decision}`, "success");
    fetchDashboardData();
  } catch (err) {
    console.error("Error resolving HITL:", err);
  }
}

// Render Action Ledgers
function renderLedgers() {
  const invBody = document.querySelector("#table-invoices tbody");
  if (invBody) {
    const invoices = globalLedgerData.invoice_ledger || [];
    invBody.innerHTML = invoices.map(i => `
      <tr>
        <td><strong style="color: var(--intent-invoice);">${i.invoice_number}</strong></td>
        <td>${escapeHtml(i.vendor_name)}</td>
        <td>${i.po_number || 'N/A'}</td>
        <td><strong>${i.currency || '$'} ${i.amount ? i.amount.toLocaleString('en-US', {minimumFractionDigits: 2}) : '0.00'}</strong></td>
        <td>${i.due_date || 'N/A'}</td>
        <td><span class="intent-tag tag-INVOICE_SUBMISSION">${i.status}</span></td>
      </tr>
    `).join('');
  }

  const disBody = document.querySelector("#table-disputes tbody");
  if (disBody) {
    const disputes = globalLedgerData.dispute_tickets || [];
    disBody.innerHTML = disputes.map(d => `
      <tr>
        <td><strong style="color: var(--intent-dispute);">${d.ticket_id}</strong></td>
        <td>${escapeHtml(d.sender)}</td>
        <td>${escapeHtml(d.subject)}</td>
        <td>${d.disputed_amount ? `$${d.disputed_amount}` : 'N/A'}</td>
        <td><span class="intent-tag tag-DISPUTE">${d.priority}</span></td>
        <td><span class="intent-tag tag-DISPUTE">${d.status}</span></td>
      </tr>
    `).join('');
  }

  const repliesContainer = document.getElementById("container-replies");
  if (repliesContainer) {
    const replies = globalLedgerData.drafted_replies || [];
    repliesContainer.innerHTML = replies.map(r => `
      <div class="detail-section" style="margin-bottom: 14px;">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px;">
          <p style="font-size: 13px; font-weight: 700; color: var(--intent-query);">To: ${escapeHtml(r.to)} | Subject: "${escapeHtml(r.subject)}"</p>
          <button class="btn btn-chip" onclick="copyToClipboard(\`${escapeHtml(r.body)}\`, 'Reply Draft')">Copy Text</button>
        </div>
        <div class="draft-email-preview">${escapeHtml(r.body)}</div>
      </div>
    `).join('');
  }

  const qBody = document.querySelector("#table-quarantine tbody");
  if (qBody) {
    const quarantine = globalLedgerData.quarantine_ledger || [];
    qBody.innerHTML = quarantine.map(q => `
      <tr>
        <td><strong style="color: var(--intent-spam);">${q.quarantine_id}</strong></td>
        <td>${escapeHtml(q.sender)}</td>
        <td>${escapeHtml(q.subject)}</td>
        <td>${(q.confidence * 100).toFixed(0)}%</td>
        <td style="font-size: 11px; color: var(--text-muted);">${escapeHtml(q.reason ? (Array.isArray(q.reason) ? q.reason.join(', ') : q.reason) : '')}</td>
      </tr>
    `).join('');
  }
}

// Render Audit Trail Table
function renderAuditTable() {
  const tbody = document.querySelector("#table-audit tbody");
  if (!tbody) return;
  tbody.innerHTML = globalAuditData.map(r => `
    <tr>
      <td><strong>${r.audit_id}</strong></td>
      <td style="font-size: 11px; color: var(--text-muted);">${formatTime(r.timestamp)}</td>
      <td>${escapeHtml(r.sender)}</td>
      <td>${escapeHtml(r.subject)}</td>
      <td><span class="intent-tag tag-${r.is_ambiguous ? 'AMBIGUOUS' : r.classified_intent}">${r.is_ambiguous ? 'HITL AMBIGUOUS' : r.classified_intent}</span></td>
      <td><strong>${(r.confidence_score * 100).toFixed(0)}%</strong></td>
      <td>${r.action_type}</td>
      <td style="font-family: var(--font-mono); font-size: 11px; color: var(--text-muted); cursor: pointer;" onclick="copyToClipboard('${r.integrity_hash}', 'SHA-256 Hash')">
        ${r.integrity_hash ? r.integrity_hash.substring(0, 16) : ''}... <i class="fa-regular fa-copy"></i>
      </td>
    </tr>
  `).join('');
}

// Live Email Simulation with Processing Animation
async function runLiveSimulation() {
  const sender = document.getElementById("sim-sender")?.value || "user@example.com";
  const subject = document.getElementById("sim-subject")?.value || "Test Subject";
  const body = document.getElementById("sim-body")?.value || "";
  const attachment = document.getElementById("sim-attachment")?.value || "";

  const overlay = document.getElementById("sim-processing");
  const btn = document.getElementById("btn-run-sim");

  if (overlay) overlay.style.display = "flex";
  if (btn) btn.disabled = true;

  const payload = {
    sender,
    subject,
    body,
    attachments: attachment ? [attachment] : []
  };

  setTimeout(async () => {
    try {
      const res = await fetch('/api/process_email', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (overlay) overlay.style.display = "none";
      if (btn) btn.disabled = false;

      if (!res.ok) {
        alert("Server returned error: " + res.statusText);
        return;
      }

      const data = await res.json();
      closeSimulatorModal();
      await fetchDashboardData();

      if (data.email && data.email.id) {
        selectEmail(data.email.id);
        const intentStr = data.classification.is_ambiguous ? "HITL AMBIGUOUS" : data.classification.primary_intent;
        showToast(`⚡ Processed: ${intentStr} (Conf: ${Math.round(data.classification.confidence_score * 100)}%)`, "success");
      }
    } catch (err) {
      if (overlay) overlay.style.display = "none";
      if (btn) btn.disabled = false;
      console.error("Simulation error:", err);
      alert("Simulation failed. Make sure server.py is running!");
    }
  }, 750); // Realistic 750ms AI analysis delay
}

// Toggle Auto Stream simulation
function toggleAutoStream() {
  const btn = document.getElementById("btn-toggle-auto");
  if (autoStreamInterval) {
    clearInterval(autoStreamInterval);
    autoStreamInterval = null;
    if (btn) {
      btn.innerHTML = `<i class="fa-solid fa-play"></i> Auto-Stream: OFF`;
      btn.classList.remove("btn-primary");
      btn.classList.add("btn-secondary");
    }
    showToast("Auto-stream stopped", "warning");
  } else {
    autoStreamInterval = setInterval(() => {
      simulateRandomEmail();
    }, 6000);
    if (btn) {
      btn.innerHTML = `<i class="fa-solid fa-pause"></i> Auto-Stream: ON`;
      btn.classList.remove("btn-secondary");
      btn.classList.add("btn-primary");
    }
    showToast("Auto-stream started (simulating inbox emails every 6s)", "info");
  }
}

// Simulate Random Stream Email
async function simulateRandomEmail() {
  const presets = ['invoice', 'query', 'dispute', 'spam', 'ambiguous'];
  const p = presets[Math.floor(Math.random() * presets.length)];
  loadPreset(p);

  const sender = document.getElementById("sim-sender").value;
  const subject = document.getElementById("sim-subject").value + ` [Stream #${Math.floor(Math.random() * 900 + 100)}]`;
  const body = document.getElementById("sim-body").value;
  const attachment = document.getElementById("sim-attachment").value;

  try {
    const res = await fetch('/api/process_email', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ sender, subject, body, attachments: attachment ? [attachment] : [] })
    });
    const data = await res.json();
    await fetchDashboardData();
    showToast(`📩 Stream Ingested: ${subject}`, "success");
  } catch (err) {
    console.error("Stream error:", err);
  }
}

// Helper: Switch Tab programmatically
function switchTab(tabId) {
  document.querySelectorAll(".nav-item").forEach(b => b.classList.remove("active"));
  document.querySelectorAll(".tab-page").forEach(p => p.classList.remove("active"));

  const btn = document.querySelector(`.nav-item[data-tab="${tabId}"]`);
  const page = document.getElementById(tabId);
  if (btn) btn.classList.add("active");
  if (page) page.classList.add("active");
}

// Helper: Get Initials for Avatar
function getInitials(senderStr) {
  if (!senderStr) return "EM";
  const parts = senderStr.split("@")[0].replace(/[^a-zA-Z]/g, " ").trim().split(" ");
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  return senderStr.substring(0, 2).toUpperCase();
}

// Load Presets in Simulator
function loadPreset(type) {
  const s = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.value = val;
  };

  if (type === 'invoice') {
    s("sim-sender", "invoices@techservices.com");
    s("sim-subject", "Tax Invoice INV-2026-995");
    s("sim-body", "Please process attached invoice INV-2026-995 for $5,120.00 USD due on Sept 25, 2026 under PO-8891.");
    s("sim-attachment", "Invoice_INV-995.pdf");
  } else if (type === 'query') {
    s("sim-sender", "ar@partner.com");
    s("sim-subject", "Checking status of invoice INV-9042");
    s("sim-body", "Good morning, could you please update us on the disbursement timeline for invoice INV-9042?");
    s("sim-attachment", "");
  } else if (type === 'dispute') {
    s("sim-sender", "finance@client.com");
    s("sim-subject", "Dispute regarding overcharged billing error on PO-4400");
    s("sim-body", "We formally dispute the unauthorized penalty charge of $1,500. We delivered all contract milestones on time.");
    s("sim-attachment", "Proof_Of_Delivery.pdf");
  } else if (type === 'spam') {
    s("sim-sender", "promo@free-money.xyz");
    s("sim-subject", "Guaranteed 500% Returns in Crypto - Wire Money Now!");
    s("sim-body", "Unclaimed funds waiting for you. Click here to verify account and wire money immediately!");
    s("sim-attachment", "");
  } else if (type === 'ambiguous') {
    s("sim-sender", "accounts@vendor.com");
    s("sim-subject", "Payment status check for INV-9042 & Dispute on $400 penalty charge");
    s("sim-body", "When will invoice INV-9042 be paid? Also, we do not agree with the $400 late fee on this statement and demand it be removed.");
    s("sim-attachment", "");
  }
}

// Navigation Tab Switcher
function initNavigation() {
  document.querySelectorAll(".nav-item").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".nav-item").forEach(b => b.classList.remove("active"));
      document.querySelectorAll(".tab-page").forEach(p => p.classList.remove("active"));

      btn.classList.add("active");
      const tabId = btn.getAttribute("data-tab");
      const page = document.getElementById(tabId);
      if (page) page.classList.add("active");
    });
  });
}

// Subtab Switcher for Ledgers
function initSubtabs() {
  document.querySelectorAll(".subtab-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".subtab-btn").forEach(b => b.classList.remove("active"));
      document.querySelectorAll(".subtab-content").forEach(c => c.classList.remove("active"));

      btn.classList.add("active");
      const subtabId = btn.getAttribute("data-subtab");
      const subtab = document.getElementById(subtabId);
      if (subtab) subtab.classList.add("active");
    });
  });
}

// Modal Helpers
function openSimulatorModal() {
  const modal = document.getElementById("simulator-modal");
  if (modal) modal.classList.add("active");
}

function closeSimulatorModal() {
  const modal = document.getElementById("simulator-modal");
  if (modal) modal.classList.remove("active");
}

function escapeHtml(str) {
  if (!str) return '';
  return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function formatTime(isoStr) {
  if (!isoStr) return '';
  const dt = new Date(isoStr);
  return dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) + ' ' + dt.toLocaleDateString();
}

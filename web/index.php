<?php
if (!file_exists(__DIR__ . '/config.php')) {
    header('Location: install.php');
    exit;
}
require __DIR__ . '/config.php';
?>
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>PO Reconciliation Tool</title>
<link rel="stylesheet" href="assets/style.css">
<style>
  .upload-row { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  @media (max-width: 600px) { .upload-row { grid-template-columns: 1fr; } }
  .summary-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; margin-bottom: 24px; }
  .matched    { color: #4ade80; }
  .variance   { color: #fbbf24; }
  .orphan     { color: #f87171; }
  .unmatched  { color: #60a5fa; }
  tr.MATCHED td:first-child     { border-left: 3px solid #4ade80; }
  tr.VARIANCE td:first-child    { border-left: 3px solid #fbbf24; }
  tr.ORPHAN_INVOICE td:first-child { border-left: 3px solid #f87171; }
  tr.UNMATCHED_PO td:first-child   { border-left: 3px solid #60a5fa; }
</style>
</head>
<body>

<div class="topbar">
  <div>
    <h1>Purchase Order Reconciliation</h1>
    <div class="sub">Upload your POs and invoices — get a full reconciliation report</div>
  </div>
  <a href="install.php" class="text-muted" style="font-size:12px">Setup</a>
</div>

<div class="container">

  <div class="card">
    <h2>Upload Files</h2>
    <div class="upload-row">

      <div>
        <label>Purchase Orders CSV</label>
        <div class="drop-zone" id="pos-zone" onclick="document.getElementById('pos-input').click()">
          <div class="icon">📋</div>
          <strong id="pos-label">Click to select POs file</strong>
          <p>po_number, supplier, description, amount</p>
        </div>
        <input type="file" id="pos-input" accept=".csv">
      </div>

      <div>
        <label>Invoices CSV</label>
        <div class="drop-zone" id="inv-zone" onclick="document.getElementById('inv-input').click()">
          <div class="icon">🧾</div>
          <strong id="inv-label">Click to select invoices file</strong>
          <p>invoice_number, po_number, supplier, amount</p>
        </div>
        <input type="file" id="inv-input" accept=".csv">
      </div>

    </div>

    <div class="form-row" style="margin-top:16px">
      <div>
        <label>Variance Threshold</label>
        <input type="number" id="threshold" value="5" min="0" max="100" step="0.5" style="width:100px">
        <span class="text-muted" style="font-size:12px; margin-left:4px">%</span>
      </div>
      <div>
        <label>Currency</label>
        <select id="currency" style="width:100px">
          <option value="GBP">£ GBP</option>
          <option value="USD">$ USD</option>
          <option value="EUR">€ EUR</option>
        </select>
      </div>
      <div style="align-self:flex-end">
        <button class="btn btn-primary" id="run-btn" disabled onclick="runReconciliation()">Run Reconciliation</button>
      </div>
      <div style="align-self:flex-end">
        <button class="btn btn-secondary" onclick="loadSample()">Try Sample Data</button>
      </div>
    </div>
  </div>

  <div class="spinner" id="spinner">⏳ Running reconciliation...</div>
  <div id="results"></div>

</div>

<script>
let posFile = null, invFile = null;

function setupDrop(zoneId, inputId, labelId, varName) {
  const zone = document.getElementById(zoneId);
  const input = document.getElementById(inputId);
  zone.addEventListener('dragover', e => { e.preventDefault(); zone.classList.add('drag-over'); });
  zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
  zone.addEventListener('drop', e => {
    e.preventDefault(); zone.classList.remove('drag-over');
    if (e.dataTransfer.files[0]) setFile(e.dataTransfer.files[0], labelId, varName);
  });
  input.addEventListener('change', () => { if (input.files[0]) setFile(input.files[0], labelId, varName); });
}

setupDrop('pos-zone', 'pos-input', 'pos-label', 'pos');
setupDrop('inv-zone', 'inv-input', 'inv-label', 'inv');

function setFile(file, labelId, varName) {
  if (varName === 'pos') posFile = file;
  else invFile = file;
  document.getElementById(labelId).textContent = file.name;
  document.getElementById('run-btn').disabled = !(posFile && invFile);
}

function showSpinner() {
  document.getElementById('spinner').classList.add('show');
  document.getElementById('results').innerHTML = '';
}

function loadSample() {
  showSpinner();
  fetch('process.php?sample=1')
    .then(r => r.json()).then(renderResults)
    .catch(e => alert('Error: ' + e.message));
}

function runReconciliation() {
  if (!posFile || !invFile) return;
  const form = new FormData();
  form.append('pos', posFile);
  form.append('invoices', invFile);
  form.append('threshold', document.getElementById('threshold').value);
  form.append('currency', document.getElementById('currency').value);
  showSpinner();
  fetch('process.php', { method: 'POST', body: form })
    .then(r => r.json()).then(renderResults)
    .catch(e => { document.getElementById('spinner').classList.remove('show'); alert('Error: ' + e.message); });
}

function renderResults(d) {
  document.getElementById('spinner').classList.remove('show');
  if (d.error) { document.getElementById('results').innerHTML = `<div class="alert alert-error">${d.error}</div>`; return; }

  const s = d.summary;
  let html = `
  <div class="summary-grid">
    <div class="stat"><div class="val matched">${s.MATCHED}</div><div class="lbl">Matched</div></div>
    <div class="stat"><div class="val variance">${s.VARIANCE}</div><div class="lbl">Variances</div></div>
    <div class="stat"><div class="val orphan">${s.ORPHAN_INVOICE}</div><div class="lbl">Orphan Invoices</div></div>
    <div class="stat"><div class="val unmatched">${s.UNMATCHED_PO}</div><div class="lbl">Unmatched POs</div></div>
    <div class="stat"><div class="val variance">${d.total_variance_fmt}</div><div class="lbl">Unexplained Variance</div></div>
  </div>`;

  // Alerts for orphans
  const orphans = d.rows.filter(r => r.status === 'ORPHAN_INVOICE');
  orphans.forEach(r => {
    if (r.unknown_supplier) {
      html += `<div class="alert alert-error">⚠ Unknown supplier invoice: <strong>${r.supplier}</strong> — ${r.invoice_amount_fmt} — not in any PO. Investigate before paying.</div>`;
    }
    if (r.duplicate) {
      html += `<div class="alert alert-warn">⚠ Possible duplicate: <strong>${r.invoice_number}</strong> — same supplier and amount as an existing invoice. Check if already paid.</div>`;
    }
  });

  // Table
  const order = ['MATCHED','VARIANCE','ORPHAN_INVOICE','UNMATCHED_PO'];
  const sorted = [...d.rows].sort((a, b) => order.indexOf(a.status) - order.indexOf(b.status));

  const statusBadge = {
    MATCHED:        '<span class="badge badge-green">MATCHED</span>',
    VARIANCE:       '<span class="badge badge-amber">VARIANCE</span>',
    ORPHAN_INVOICE: '<span class="badge badge-red">ORPHAN INVOICE</span>',
    UNMATCHED_PO:   '<span class="badge badge-blue">UNMATCHED PO</span>',
  };

  let rows = sorted.map(r => {
    let badge = statusBadge[r.status] || r.status;
    if (r.duplicate) badge = '<span class="badge badge-red">DUPLICATE ⚠</span>';
    if (r.unknown_supplier) badge = '<span class="badge badge-red">UNKNOWN SUPPLIER ⚠</span>';
    const variance = r.variance_pct_fmt ? `<span class="text-amber">${r.variance_pct_fmt}</span>` : '—';
    return `<tr class="${r.status}">
      <td>${badge}</td>
      <td class="mono">${r.invoice_number}</td>
      <td class="mono">${r.po_number}</td>
      <td>${r.supplier}</td>
      <td class="text-muted" style="font-size:12px">${(r.description||'').substring(0,40)}</td>
      <td class="mono">${r.po_amount_fmt || '—'}</td>
      <td class="mono">${r.invoice_amount_fmt || '—'}</td>
      <td>${variance}</td>
    </tr>`;
  }).join('');

  html += `<div class="card">
    <h2>Full Reconciliation</h2>
    <table>
      <thead><tr><th>Status</th><th>Invoice #</th><th>PO #</th><th>Supplier</th><th>Description</th><th>PO Amount</th><th>Invoice Amount</th><th>Variance</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>
  </div>`;

  document.getElementById('results').innerHTML = html;
}
</script>
</body>
</html>

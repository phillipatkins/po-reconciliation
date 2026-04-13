# Purchase Order Reconciliation Tool

Built by [Phil Atkins](https://phillipatkins.co.uk)

---

The finance director of a small manufacturer called me at month-end. She had £40,000 in invoices she couldn't match to purchase orders. Her accounts payable process was a spreadsheet and institutional memory.

I built a reconciliation tool in Python. Two hours later, month-end was closed.

---

## What it does

Reads your PO list and invoice list, matches them by reference, and flags every discrepancy:

- **MATCHED** — invoice matches PO, amount within threshold — green
- **VARIANCE** — matched but amount differs by more than your threshold — flagged for approval
- **ORPHAN_INVOICE** — invoice has no matching PO — held for investigation
- **UNMATCHED_PO** — PO with no invoice received — suppliers need chasing
- **DUPLICATE** — same supplier, same amount appearing more than once
- **UNKNOWN SUPPLIER** — invoice from a supplier not in your PO list at all

Exports a full colour-coded HTML report.

---

## The real result

First run on 20 POs and 19 invoices:
- 15 cleanly matched
- 2 invoices with price variances over 5%
- 2 orphan invoices — one was a re-submitted invoice for a job already paid, one was from a supplier she hadn't ordered from
- 3 POs with no invoice received
- Total unexplained variance: £360

The unknown supplier invoice could have been paid without this tool. It wasn't.

---

## Setup

```bash
pip install -r requirements.txt
```

---

## Usage

```bash
# Run against the included sample data
python reconcile.py --pos sample_pos.csv --invoices sample_invoices.csv

# Custom variance threshold (default is 5%)
python reconcile.py --pos pos.csv --invoices invoices.csv --threshold 3.0

# Different currency
python reconcile.py --pos pos.csv --invoices invoices.csv --currency USD
```

---

## CSV format

**Purchase orders (`--pos`):**

| Column | Description |
|--------|-------------|
| `po_number` | Unique PO reference |
| `supplier` | Supplier name |
| `description` | What was ordered |
| `amount` | Order value |
| `date` | PO date |
| `status` | open / closed |

**Invoices (`--invoices`):**

| Column | Description |
|--------|-------------|
| `invoice_number` | Invoice reference |
| `po_number` | PO this invoice relates to |
| `supplier` | Supplier name |
| `description` | Description on invoice |
| `amount` | Invoice amount |
| `date` | Invoice date |

---

## Output

- Terminal summary with colour-coded status per line item
- `reconciliation_report.html` — full styled HTML report, open in any browser

---

## Notes

- Handles any currency (`--currency GBP/USD/EUR`)
- Variance threshold is configurable (`--threshold`)
- The tool only reads your files — nothing is modified

---

MIT License — Phil Atkins 2026 — [phillipatkins.co.uk](https://phillipatkins.co.uk)

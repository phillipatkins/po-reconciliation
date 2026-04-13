import csv
import sys
import argparse
from colorama import Fore, Style, init
from collections import defaultdict
from datetime import datetime

CURRENCY_SYMBOLS = {'GBP': '£', 'USD': '$', 'EUR': '€'}


def load_csv(filepath, required_cols):
    try:
        with open(filepath, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            headers = set(reader.fieldnames or [])
    except FileNotFoundError:
        print(Fore.RED + f"File not found: {filepath}")
        sys.exit(1)

    missing = required_cols - set(rows[0].keys() if rows else [])
    if missing:
        print(Fore.RED + f"Missing columns in {filepath}: {missing}")
        sys.exit(1)

    return rows


def parse_amount(val):
    cleaned = str(val).replace('£', '').replace('$', '').replace('€', '').replace(',', '').strip()
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def reconcile(pos, invoices, threshold_pct):
    po_map = {}
    for po in pos:
        ref = po['po_number'].strip()
        po_map[ref] = {
            'po_number': ref,
            'supplier': po['supplier'].strip(),
            'description': po['description'].strip(),
            'amount': parse_amount(po['amount']),
            'date': po.get('date', ''),
            'matched': False,
        }

    results = []
    supplier_invoice_index = defaultdict(list)

    for inv in invoices:
        inv_ref = inv.get('invoice_number', '').strip()
        po_ref = inv.get('po_number', '').strip()
        inv_supplier = inv.get('supplier', '').strip()
        inv_amount = parse_amount(inv['amount'])

        supplier_invoice_index[inv_supplier].append({
            'invoice_number': inv_ref,
            'amount': inv_amount,
        })

        if po_ref in po_map:
            po = po_map[po_ref]
            po['matched'] = True
            po_amount = po['amount']
            variance_pct = abs((inv_amount - po_amount) / po_amount * 100) if po_amount else 0

            if variance_pct <= threshold_pct:
                status = 'MATCHED'
            else:
                status = 'VARIANCE'

            results.append({
                'invoice_number': inv_ref,
                'po_number': po_ref,
                'supplier': inv_supplier,
                'description': po['description'],
                'po_amount': po_amount,
                'invoice_amount': inv_amount,
                'variance_pct': variance_pct,
                'status': status,
            })
        else:
            # Orphan invoice — no matching PO
            known_suppliers = {p['supplier'].lower() for p in po_map.values()}
            unknown_supplier = inv_supplier.lower() not in known_suppliers

            results.append({
                'invoice_number': inv_ref,
                'po_number': po_ref or '—',
                'supplier': inv_supplier,
                'description': inv.get('description', '').strip(),
                'po_amount': None,
                'invoice_amount': inv_amount,
                'variance_pct': None,
                'status': 'ORPHAN_INVOICE',
                'unknown_supplier': unknown_supplier,
            })

    # Unmatched POs
    for ref, po in po_map.items():
        if not po['matched']:
            results.append({
                'invoice_number': '—',
                'po_number': ref,
                'supplier': po['supplier'],
                'description': po['description'],
                'po_amount': po['amount'],
                'invoice_amount': None,
                'variance_pct': None,
                'status': 'UNMATCHED_PO',
            })

    # Duplicate detection
    duplicates = set()
    for supplier, inv_list in supplier_invoice_index.items():
        seen = []
        for inv in inv_list:
            key = (supplier.lower(), inv['amount'])
            if key in seen:
                duplicates.add(inv['invoice_number'])
            seen.append(key)

    for r in results:
        if r['invoice_number'] in duplicates:
            r['duplicate'] = True
        else:
            r['duplicate'] = False

    return results


def print_report(results, currency_symbol):
    init(autoreset=True)

    counts = {'MATCHED': 0, 'VARIANCE': 0, 'ORPHAN_INVOICE': 0, 'UNMATCHED_PO': 0}
    total_variance = 0.0

    for r in results:
        counts[r['status']] += 1
        if r['status'] == 'VARIANCE' and r['variance_pct'] is not None:
            diff = abs((r['invoice_amount'] or 0) - (r['po_amount'] or 0))
            total_variance += diff

    print(Fore.CYAN + Style.BRIGHT + "\n  Purchase Order Reconciliation Tool")
    print(Fore.CYAN + "  by Phil Atkins — phillipatkins.co.uk")
    print("\n  " + "─" * 64)
    print(f"  {'STATUS':<18} {'PO REF':<14} {'SUPPLIER':<22} {'PO AMT':>10} {'INV AMT':>10}")
    print("  " + "─" * 64)

    status_order = ['MATCHED', 'VARIANCE', 'ORPHAN_INVOICE', 'UNMATCHED_PO']
    status_colours = {
        'MATCHED': Fore.GREEN,
        'VARIANCE': Fore.YELLOW,
        'ORPHAN_INVOICE': Fore.RED,
        'UNMATCHED_PO': Fore.CYAN,
    }

    for status in status_order:
        group = [r for r in results if r['status'] == status]
        for r in group:
            colour = status_colours[status]
            po_amt = f"{currency_symbol}{r['po_amount']:,.2f}" if r['po_amount'] is not None else '—'
            inv_amt = f"{currency_symbol}{r['invoice_amount']:,.2f}" if r['invoice_amount'] is not None else '—'
            label = r['status']
            if r.get('duplicate'):
                label = 'DUPLICATE'
                colour = Fore.RED + Style.BRIGHT
            if r.get('unknown_supplier'):
                label = 'UNKNOWN SUPPLIER'

            print(f"  {colour}{label:<18}{Style.RESET_ALL} "
                  f"{r['po_number']:<14} "
                  f"{r['supplier'][:20]:<22} "
                  f"{po_amt:>10} "
                  f"{inv_amt:>10}", end='')

            if r['status'] == 'VARIANCE' and r['variance_pct'] is not None:
                print(f"  {Fore.YELLOW}({r['variance_pct']:.1f}% diff){Style.RESET_ALL}", end='')

            print()

    print("  " + "─" * 64)

    print(f"\n  {Fore.GREEN}Matched          : {counts['MATCHED']}{Style.RESET_ALL}")
    print(f"  {Fore.YELLOW}Variances        : {counts['VARIANCE']}{Style.RESET_ALL}")
    print(f"  {Fore.RED}Orphan invoices  : {counts['ORPHAN_INVOICE']}{Style.RESET_ALL}")
    print(f"  {Fore.CYAN}Unmatched POs    : {counts['UNMATCHED_PO']}{Style.RESET_ALL}")

    if total_variance > 0:
        print(f"\n  {Fore.YELLOW}Total unexplained variance: {currency_symbol}{total_variance:,.2f}{Style.RESET_ALL}")

    orphans = [r for r in results if r['status'] == 'ORPHAN_INVOICE']
    if orphans:
        print(f"\n  {Fore.RED}{Style.BRIGHT}Orphan invoices — investigate immediately:{Style.RESET_ALL}")
        for r in orphans:
            note = ''
            if r.get('duplicate'):
                note = ' — POSSIBLE DUPLICATE PAYMENT'
            if r.get('unknown_supplier'):
                note = ' — UNKNOWN SUPPLIER, NOT IN PO LIST'
            inv_amt = f"{currency_symbol}{r['invoice_amount']:,.2f}" if r['invoice_amount'] is not None else '—'
            print(f"    {Fore.RED}{r['invoice_number']}: {r['supplier']} {inv_amt}{note}{Style.RESET_ALL}")

    print()


def generate_html(results, currency_symbol, output_file):
    status_colours = {
        'MATCHED': '#166534',
        'VARIANCE': '#854d0e',
        'ORPHAN_INVOICE': '#991b1b',
        'UNMATCHED_PO': '#1e3a5f',
    }
    status_bg = {
        'MATCHED': '#f0fdf4',
        'VARIANCE': '#fffbeb',
        'ORPHAN_INVOICE': '#fef2f2',
        'UNMATCHED_PO': '#eff6ff',
    }

    counts = {'MATCHED': 0, 'VARIANCE': 0, 'ORPHAN_INVOICE': 0, 'UNMATCHED_PO': 0}
    total_variance = 0.0
    for r in results:
        counts[r['status']] += 1
        if r['status'] == 'VARIANCE' and r['variance_pct'] is not None:
            total_variance += abs((r['invoice_amount'] or 0) - (r['po_amount'] or 0))

    rows_html = ''
    for r in results:
        label = r['status']
        if r.get('duplicate'):
            label = 'DUPLICATE ⚠'
        elif r.get('unknown_supplier'):
            label = 'UNKNOWN SUPPLIER ⚠'

        colour = status_colours.get(r['status'], '#374151')
        bg = status_bg.get(r['status'], '#ffffff')
        po_amt = f"{currency_symbol}{r['po_amount']:,.2f}" if r['po_amount'] is not None else '—'
        inv_amt = f"{currency_symbol}{r['invoice_amount']:,.2f}" if r['invoice_amount'] is not None else '—'
        variance_str = f"{r['variance_pct']:.1f}%" if r['variance_pct'] is not None else '—'

        rows_html += f"""
        <tr style="background:{bg}">
          <td><span style="background:{colour};color:white;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:700">{label}</span></td>
          <td>{r['invoice_number']}</td>
          <td>{r['po_number']}</td>
          <td>{r['supplier']}</td>
          <td>{r['description'][:40]}</td>
          <td style="text-align:right;font-family:monospace">{po_amt}</td>
          <td style="text-align:right;font-family:monospace">{inv_amt}</td>
          <td style="text-align:right">{variance_str}</td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Reconciliation Report</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; max-width: 1200px; margin: 0 auto; padding: 30px; color: #1a1a1a; }}
  h1 {{ font-size: 22px; font-weight: 800; color: #0f172a; margin-bottom: 4px; }}
  .sub {{ color: #64748b; font-size: 13px; margin-bottom: 24px; }}
  .summary {{ display: flex; gap: 16px; margin-bottom: 28px; flex-wrap: wrap; }}
  .stat {{ padding: 14px 20px; border-radius: 8px; min-width: 140px; }}
  .stat-label {{ font-size: 11px; text-transform: uppercase; font-weight: 700; letter-spacing: 0.5px; margin-bottom: 4px; }}
  .stat-value {{ font-size: 24px; font-weight: 800; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th {{ background: #f1f5f9; padding: 10px 12px; text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: 0.4px; color: #64748b; border-bottom: 2px solid #e2e8f0; }}
  td {{ padding: 9px 12px; border-bottom: 1px solid #f1f5f9; }}
  .footer {{ margin-top: 24px; font-size: 12px; color: #94a3b8; }}
</style>
</head>
<body>
<h1>Purchase Order Reconciliation Report</h1>
<div class="sub">Generated {datetime.now().strftime('%d %B %Y at %H:%M')} &nbsp;·&nbsp; Built by <a href="https://phillipatkins.co.uk">Phil Atkins</a></div>

<div class="summary">
  <div class="stat" style="background:#f0fdf4">
    <div class="stat-label" style="color:#166534">Matched</div>
    <div class="stat-value" style="color:#166534">{counts['MATCHED']}</div>
  </div>
  <div class="stat" style="background:#fffbeb">
    <div class="stat-label" style="color:#854d0e">Variances</div>
    <div class="stat-value" style="color:#854d0e">{counts['VARIANCE']}</div>
  </div>
  <div class="stat" style="background:#fef2f2">
    <div class="stat-label" style="color:#991b1b">Orphan Invoices</div>
    <div class="stat-value" style="color:#991b1b">{counts['ORPHAN_INVOICE']}</div>
  </div>
  <div class="stat" style="background:#eff6ff">
    <div class="stat-label" style="color:#1e3a5f">Unmatched POs</div>
    <div class="stat-value" style="color:#1e3a5f">{counts['UNMATCHED_PO']}</div>
  </div>
  <div class="stat" style="background:#fffbeb">
    <div class="stat-label" style="color:#854d0e">Unexplained Variance</div>
    <div class="stat-value" style="color:#854d0e">{currency_symbol}{total_variance:,.2f}</div>
  </div>
</div>

<table>
  <thead>
    <tr>
      <th>Status</th><th>Invoice #</th><th>PO #</th><th>Supplier</th>
      <th>Description</th><th>PO Amount</th><th>Invoice Amount</th><th>Variance</th>
    </tr>
  </thead>
  <tbody>{rows_html}</tbody>
</table>

<div class="footer">phillipatkins.co.uk</div>
</body>
</html>"""

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html)


def output_json(results, currency_symbol):
    import json
    counts = {'MATCHED': 0, 'VARIANCE': 0, 'ORPHAN_INVOICE': 0, 'UNMATCHED_PO': 0}
    total_variance = 0.0
    rows = []
    for r in results:
        counts[r['status']] += 1
        if r['status'] == 'VARIANCE' and r['variance_pct'] is not None:
            total_variance += abs((r['invoice_amount'] or 0) - (r['po_amount'] or 0))
        row = dict(r)
        # Remove non-serialisable keys and format amounts
        row['po_amount_fmt'] = f"{currency_symbol}{r['po_amount']:,.2f}" if r['po_amount'] is not None else None
        row['invoice_amount_fmt'] = f"{currency_symbol}{r['invoice_amount']:,.2f}" if r['invoice_amount'] is not None else None
        row['variance_pct_fmt'] = f"{r['variance_pct']:.1f}%" if r['variance_pct'] is not None else None
        rows.append(row)
    print(json.dumps({
        'summary': counts,
        'total_variance': total_variance,
        'total_variance_fmt': f"{currency_symbol}{total_variance:,.2f}",
        'currency': currency_symbol,
        'rows': rows,
    }))


def main():
    parser = argparse.ArgumentParser(description='Purchase order reconciliation tool')
    parser.add_argument('--pos', default='sample_pos.csv', help='Purchase orders CSV')
    parser.add_argument('--invoices', default='sample_invoices.csv', help='Invoices CSV')
    parser.add_argument('--threshold', type=float, default=5.0,
                        help='Variance threshold %% (default: 5.0)')
    parser.add_argument('--currency', default='GBP', help='Currency code (default: GBP)')
    parser.add_argument('--format', choices=['terminal', 'json'], default='terminal')
    args = parser.parse_args()

    currency_symbol = CURRENCY_SYMBOLS.get(args.currency.upper(), args.currency)

    po_cols = {'po_number', 'supplier', 'description', 'amount'}
    inv_cols = {'invoice_number', 'po_number', 'supplier', 'amount'}

    pos = load_csv(args.pos, po_cols)
    invoices = load_csv(args.invoices, inv_cols)

    results = reconcile(pos, invoices, args.threshold)

    if args.format == 'json':
        output_json(results, currency_symbol)
        return

    print_report(results, currency_symbol)

    html_file = 'reconciliation_report.html'
    generate_html(results, currency_symbol, html_file)
    print(f"  HTML report saved → {html_file}\n")


if __name__ == '__main__':
    main()

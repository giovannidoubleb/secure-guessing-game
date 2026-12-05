"""Make a simple HTML invoice (print to PDF from any browser).

Usage: python3 ops/invoice.py "Customer Ltd" "customer@email" "Website build:249" "Hosting & care (Dec):15"
Seller details come from ops/seller.json (create it from the template printed if missing).
"""
import datetime, html, json, pathlib, sys

HERE = pathlib.Path(__file__).parent
SELLER = HERE / "seller.json"
TEMPLATE = {"name": "Giovanni Bolla Bolla", "trading_as": "", "address": "",
            "email": "zevonvaltheir@gmail.com", "bank_name": "", "sort_code": "", "account_number": "",
            "payment_link": "", "vat_registered": False}


def main():
    if not SELLER.exists():
        print("Create ops/seller.json with:\n" + json.dumps(TEMPLATE, indent=2)); sys.exit(1)
    s = json.loads(SELLER.read_text())
    cust, cemail, *items = sys.argv[1:]
    lines = [(d, float(p)) for d, p in (i.rsplit(":", 1) for i in items)]
    total = sum(p for _, p in lines)
    today = datetime.date.today()
    num = f"INV-{today:%Y%m%d}-{abs(hash(cust)) % 1000:03d}"
    e = html.escape
    rows = "".join(f"<tr><td>{e(d)}</td><td style='text-align:right'>£{p:,.2f}</td></tr>" for d, p in lines)
    pay = []
    if s.get("payment_link"): pay.append(f"Pay by card: <a href='{e(s['payment_link'])}'>{e(s['payment_link'])}</a>")
    if s.get("account_number"): pay.append(f"Bank transfer: {e(s['bank_name'])}, sort code {e(s['sort_code'])}, account {e(s['account_number'])}, reference {num}")
    doc = f"""<!doctype html><meta charset=utf-8><title>{num}</title>
<body style="font-family:Arial,sans-serif;max-width:720px;margin:40px auto;color:#222">
<h1 style="margin:0">Invoice</h1><p>{num}<br>Date: {today:%d %B %Y}<br>Due: {today + datetime.timedelta(days=7):%d %B %Y}</p>
<p><b>From</b><br>{e(s['name'])}{(' trading as ' + e(s['trading_as'])) if s.get('trading_as') else ''}<br>{(e(s['address']) + '<br>') if s.get('address') else ''}{e(s['email'])}</p>
<p><b>To</b><br>{e(cust)}<br>{e(cemail)}</p>
<table style="width:100%;border-collapse:collapse" border=1 cellpadding=8>{rows}
<tr><td><b>Total</b>{'' if s.get('vat_registered') else ' (not VAT registered, no VAT charged)'}</td><td style='text-align:right'><b>£{total:,.2f}</b></td></tr></table>
<p>{'<br>'.join(pay) or 'Payment details to follow.'}</p><p>Thank you for your business.</p></body>"""
    out = HERE / "invoices" / f"{num}.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(doc)
    print(out, f"£{total:.2f}")


if __name__ == "__main__":
    main()

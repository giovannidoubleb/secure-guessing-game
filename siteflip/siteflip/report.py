"""Writes out/report.html: every business ranked by how bad its site is."""

from __future__ import annotations

import html
import os
from pathlib import Path

from .db import DB

CSS = """
:root{--bg:#f7f7f5;--card:#fff;--ink:#1b1d21;--muted:#6b7078;--line:#e5e5e0;--bad:#c2410c;--ok:#15803d;--accent:#2563eb}
@media (prefers-color-scheme:dark){:root{--bg:#111214;--card:#1a1c1f;--ink:#ececec;--muted:#9aa0a6;--line:#2a2d31;--bad:#fb923c;--ok:#4ade80;--accent:#60a5fa}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1100px;margin:0 auto;padding:24px 16px}h1{margin:0 0 4px;font-size:26px}p.sub{color:var(--muted);margin:0 0 20px}
.stats{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:20px}.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px}
.stat b{display:block;font-size:22px}.stat span{color:var(--muted);font-size:13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-bottom:10px;display:grid;grid-template-columns:56px 1fr auto;gap:14px;align-items:start}
.score{font-size:22px;font-weight:700;text-align:center;border-radius:10px;padding:8px 0}
.hi{background:color-mix(in srgb,var(--bad) 15%,transparent);color:var(--bad)}.lo{background:color-mix(in srgb,var(--ok) 15%,transparent);color:var(--ok)}
.name{font-weight:650}.meta{color:var(--muted);font-size:13px;word-break:break-all}ul{margin:6px 0 0;padding-left:18px}li{font-size:14px}
.pill{font-size:12px;border:1px solid var(--line);border-radius:999px;padding:2px 9px;white-space:nowrap}
a{color:var(--accent)}@media(max-width:600px){.card{grid-template-columns:48px 1fr}.card .pill{grid-column:2}}
"""


def write_report(cfg: dict, db: DB) -> Path:
    out = Path(cfg["out_dir"])
    out.mkdir(parents=True, exist_ok=True)
    rows = [b for b in db.businesses() if b["score"] is not None]
    counts: dict[str, int] = {}
    for b in db.businesses():
        counts[b["status"]] = counts.get(b["status"], 0) + 1
    stats = "".join(f'<div class="stat"><b>{v}</b><span>{html.escape(k.replace("_", " "))}</span></div>'
                    for k, v in sorted(counts.items(), key=lambda x: -x[1]))
    cards = []
    for b in rows:
        e = html.escape
        site = ""
        if b.get("site_path") and Path(b["site_path"]).exists():
            rel = os.path.relpath(b["site_path"], out)
            site = f' · <a href="{e(rel)}">new site preview</a>'
        cur = f'<a href="{e(b["website"])}">{e(b["website"])}</a>' if b.get("website") else "no website"
        contact = e(b.get("email") or "") or (f"call {e(b['phone'])}" if b.get("phone") else "no contact found")
        finds = "".join(f"<li>{e(f['plain'])}</li>" for f in b["findings"][:6])
        cards.append(
            f'<div class="card"><div class="score {"hi" if b["score"] >= cfg["pipeline"]["min_score"] else "lo"}">{b["score"]}</div>'
            f'<div><div class="name">{e(b["name"])}</div>'
            f'<div class="meta">{e(b.get("category") or "")} · {e(b.get("address") or "")}</div>'
            f'<div class="meta">{cur} · {contact}{site}</div><ul>{finds}</ul></div>'
            f'<span class="pill">{e(b["status"].replace("_", " "))}</span></div>'
        )
    loc = html.escape(cfg["search"].get("location") or "")
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>Siteflip leads</title>'
            f'<style>{CSS}</style></head><body><main><h1>Siteflip leads</h1>'
            f'<p class="sub">{loc} · ranked by how much each business needs a new website (100 = worst)</p>'
            f'<div class="stats">{stats}</div>{"".join(cards) or "<p>No audited businesses yet.</p>"}</main></body></html>')
    path = out / "report.html"
    path.write_text(page, encoding="utf-8")
    return path

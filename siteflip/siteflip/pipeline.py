"""The steps: discover -> audit -> build -> draft -> (you approve) -> send -> replies/follow-ups."""

from __future__ import annotations

import os
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import audit as audit_mod
from . import builder, discover, mailer, writer
from .brain import Brain, BrainError
from .config import missing_for_sending
from .db import DB, now


def log(msg: str) -> None:
    print(msg, flush=True)


def _draft_status(cfg: dict) -> str:
    return "draft" if cfg["sending"].get("require_approval", True) else "approved"


# 1. Discover ---------------------------------------------------------------
def step_discover(cfg: dict, db: DB) -> int:
    s = cfg["search"]
    if not s.get("location"):
        raise SystemExit("Set search.location in siteflip.yaml (a city, address, or 'lat,lon').")
    log(f"Searching OpenStreetMap within {s['radius_km']:.0f} km of {s['location']}...")
    found = discover.find_businesses(s["location"], s["radius_km"], s.get("categories") or [], s["max_businesses"])
    new = sum(db.upsert_business(b) for b in found)
    log(f"  {len(found)} businesses found, {new} new.")
    return new


# 2. Audit ------------------------------------------------------------------
def step_audit(cfg: dict, db: DB, limit: int | None = None) -> int:
    todo = db.businesses("found", order="id")[: limit or None]
    min_score = cfg["pipeline"]["min_score"]
    for i, b in enumerate(todo, 1):
        score, findings, facts = audit_mod.audit(b)
        email = b.get("email") or audit_mod.best_email(facts, b.get("website"))
        if email and cfg["sending"].get("skip_free_webmail") and audit_mod.is_free_webmail(email):
            facts["skipped_email"] = email  # likely a sole trader: call instead
            email = None
        if score < min_score:
            status = "skipped"
        elif not email:
            status = "no_contact"
        else:
            status = "audited"
        db.update_business(b["id"], score=score, findings=findings, facts=facts, email=email, status=status)
        log(f"  [{i}/{len(todo)}] {score:3d}  {b['name'][:40]:40s} {status}")
    return len(todo)


# 3. Build the new website + 4. draft the first email ----------------------
def build_one(cfg: dict, db: DB, brain: Brain, b: dict) -> str | None:
    slug = builder.slugify(b["name"]) + f"-{b['id']}"
    log(f"  building site for {b['name']} (score {b['score']})...")
    try:
        html = builder.build_site(brain, cfg, b, b["findings"], b["facts"])
    except BrainError as e:
        log(f"    ! {e}")
        return None
    path = builder.save_site(cfg["out_dir"], slug, html)
    builder.screenshot(path)
    db.update_business(b["id"], slug=slug, site_path=str(path), status="built")
    log(f"    saved {path}")
    return str(path)


def draft_first(cfg: dict, db: DB, brain: Brain, b: dict) -> int | None:
    preview = None
    if b.get("slug") and b.get("site_path"):
        preview = builder.preview_url(cfg, b["slug"], Path(b["site_path"]))
        if preview.startswith("file:"):
            preview = "[PREVIEW LINK: set pipeline.preview_base_url]"
    try:
        e = writer.first_email(brain, cfg, b, b["findings"], preview)
    except BrainError as err:
        log(f"    ! email failed: {err}")
        return None
    mid = db.add_message(business_id=b["id"], kind="initial", direction="out", to_addr=b.get("email") or "",
                         subject=e["subject"], body=e["body"], status=_draft_status(cfg))
    db.update_business(b["id"], status="drafted")
    return mid


def step_build(cfg: dict, db: DB, brain: Brain, n: int | None = None) -> int:
    n = n if n is not None else cfg["pipeline"]["build_top"]
    targets = [b for b in db.businesses("audited") if not db.is_suppressed(b["email"])][:n]
    if not targets:
        log("  nothing new to build.")
    done = 0
    for b in targets:
        if build_one(cfg, db, brain, b):
            b = db.business(b["id"])
            if draft_first(cfg, db, brain, b):
                done += 1
    return done


# 5. Review / approve -------------------------------------------------------
def step_review(cfg: dict, db: DB) -> None:
    drafts = db.messages(status="draft")
    if not drafts:
        log("No drafts waiting.")
        return
    for m in drafts:
        b = db.business(m["business_id"])
        print("\n" + "=" * 70)
        print(f"{b['name']}  (score {b['score']})  -> {m['to_addr']}   [{m['kind']}]")
        if b.get("site_path"):
            print(f"New site: {b['site_path']}")
        for f in b["findings"][:4]:
            print(f"  · {f['plain']}")
        print("-" * 70)
        print(f"Subject: {m['subject']}\n\n{m['body']}{mailer.footer(cfg)}")
        print("-" * 70)
        while True:
            c = input("[a]pprove  [e]dit  [r]eject  [s]kip  [q]uit > ").strip().lower()
            if c == "a":
                db.update_message(m["id"], status="approved")
                break
            if c == "e":
                subj, body = _edit(m["subject"], m["body"])
                db.update_message(m["id"], subject=subj, body=body, status="approved")
                print("Edited and approved.")
                break
            if c == "r":
                db.update_message(m["id"], status="rejected")
                if m["kind"] == "initial":
                    db.update_business(b["id"], status="skipped")
                break
            if c == "s":
                break
            if c == "q":
                return


def _edit(subject: str, body: str) -> tuple[str, str]:
    editor = os.environ.get("EDITOR", "nano")
    with tempfile.NamedTemporaryFile("w+", suffix=".txt", delete=False) as f:
        f.write(f"{subject}\n\n{body}")
        path = f.name
    subprocess.call([editor, path])
    text = open(path).read()
    os.unlink(path)
    subj, _, rest = text.partition("\n")
    return subj.strip(), rest.strip()


# 6. Send -------------------------------------------------------------------
def step_send(cfg: dict, db: DB) -> int:
    approved = db.messages(status="approved")
    if not approved:
        log("  nothing approved to send.")
        return 0
    need = missing_for_sending(cfg)
    if need:
        log("  can't send yet, missing: " + ", ".join(need))
        return 0
    room = cfg["sending"]["daily_limit"] - db.sent_today()
    sent = 0
    for m in approved:
        if sent >= room:
            log(f"  daily limit reached ({cfg['sending']['daily_limit']}); the rest go tomorrow.")
            break
        b = db.business(m["business_id"])
        if not m["to_addr"] or db.is_suppressed(m["to_addr"]) or b["status"] in ("unsubscribed", "not_interested"):
            db.update_message(m["id"], status="rejected")
            continue
        parent = None
        if m["kind"] != "initial":
            prior = [x for x in db.messages(b["id"]) if x["message_id"] and x["id"] != m["id"]]
            parent = prior[-1]["message_id"] if prior else None
        try:
            msg_id = mailer.send(cfg, m["to_addr"], m["subject"], m["body"], in_reply_to=parent)
        except Exception as e:  # SMTP errors vary by provider
            log(f"  ! send to {m['to_addr']} failed: {e}")
            continue
        db.update_message(m["id"], status="sent", message_id=msg_id, sent_at=now(), in_reply_to=parent)
        if b["status"] in ("drafted", "built"):
            db.update_business(b["id"], status="contacted")
        sent += 1
        log(f"  sent -> {m['to_addr']} ({b['name']})")
    return sent


# 7. Replies ----------------------------------------------------------------
def step_inbox(cfg: dict, db: DB, brain: Brain) -> int:
    if not cfg["sending"]["imap"].get("host"):
        log("  no IMAP configured; skipping reply check.")
        return 0
    known = {b["email"].lower(): b for b in db.businesses() if b.get("email")}
    handled, n = [], 0
    for r in mailer.fetch_replies(cfg):
        parent = db.find_by_message_id(r["refs"])
        b = db.business(parent["business_id"]) if parent else known.get(r["from"])
        if not b:
            continue  # not one of ours; leave it unread
        handled.append(r["num"])
        db.add_message(business_id=b["id"], kind="inbound", direction="in", to_addr=cfg["me"]["email"],
                       subject=r["subject"], body=r["body"], status="received", message_id=r["message_id"])
        if r["auto"]:
            continue
        thread = db.messages(b["id"])
        try:
            res = writer.handle_reply(brain, cfg, b, thread, r["body"])
        except BrainError as e:
            log(f"  ! couldn't triage reply from {b['name']}: {e}")
            db.update_business(b["id"], status="replied")
            continue
        intent = res["intent"]
        log(f"  reply from {b['name']}: {intent} - {res['summary']}")
        if intent in ("unsubscribe", "not_interested"):
            db.suppress(b["email"], intent)
            db.update_business(b["id"], status="unsubscribed" if intent == "unsubscribe" else "not_interested")
            for m in db.messages(b["id"]):
                if m["status"] in ("draft", "approved"):
                    db.update_message(m["id"], status="rejected")
            continue  # don't send anything else to people who opted out
        if intent == "auto_reply":
            continue
        db.update_business(b["id"], status="meeting" if intent == "meeting_booked" else "replied")
        if res["reply"].strip():
            subj = r["subject"] if r["subject"].lower().startswith("re:") else f"Re: {r['subject']}"
            # Replies to real people always wait for you, even with require_approval off.
            db.add_message(business_id=b["id"], kind="reply", direction="out", to_addr=b["email"],
                           subject=subj, body=res["reply"], status="draft")
        n += 1
    mailer.mark_seen(cfg, handled)
    return n


# 8. Follow-ups -------------------------------------------------------------
def step_followups(cfg: dict, db: DB, brain: Brain) -> int:
    days = cfg["sending"].get("followup_days") or []
    made = 0
    for b in db.businesses("contacted"):
        msgs = db.messages(b["id"])
        if any(m["direction"] == "in" for m in msgs) or any(m["status"] in ("draft", "approved") for m in msgs):
            continue
        sent = [m for m in msgs if m["direction"] == "out" and m["status"] == "sent"]
        n = len(sent)  # 1 initial + followups so far
        if not sent or n - 1 >= len(days):
            continue
        last = datetime.fromisoformat(sent[-1]["sent_at"])
        if datetime.now(timezone.utc) - last < timedelta(days=days[n - 1] - (days[n - 2] if n >= 2 else 0)):
            continue
        try:
            e = writer.followup(brain, cfg, b, sent, n)
        except BrainError as err:
            log(f"  ! follow-up for {b['name']} failed: {err}")
            continue
        db.add_message(business_id=b["id"], kind="followup", direction="out", to_addr=b["email"],
                       subject=e["subject"], body=e["body"], status=_draft_status(cfg))
        made += 1
        log(f"  follow-up #{n} drafted for {b['name']}")
    return made


# One-off: try a single URL -------------------------------------------------
def try_url(cfg: dict, db: DB, brain: Brain, url: str, name: str | None, build: bool = True) -> dict:
    from urllib.parse import urlparse
    host = urlparse(audit_mod.normalize_url(url)).netloc.removeprefix("www.")
    b = {"source_id": f"manual:{host}", "name": name or host.split(".")[0].replace("-", " ").title(),
         "website": url}
    db.upsert_business(b)
    row = next(x for x in db.businesses() if x["source_id"] == b["source_id"])
    if name:
        db.update_business(row["id"], name=name)
    db.update_business(row["id"], status="found")
    step_audit(cfg, db)
    row = db.business(row["id"])
    print(f"\n{row['name']}: score {row['score']}/100 (higher = worse site)")
    for f in row["findings"]:
        print(f"  +{f['points']:<3d} {f['plain']}")
    print(f"  email: {row.get('email') or 'none found'}")
    if build:
        build_one(cfg, db, brain, row)
        row = db.business(row["id"])
        if row.get("site_path"):
            mid = draft_first(cfg, db, brain, row)
            if mid:
                m = [x for x in db.messages(row["id"]) if x["id"] == mid][0]
                if not row.get("email"):
                    # Nobody to send it to: keep it for reference only.
                    db.update_message(mid, status="rejected")
                    db.update_business(row["id"], status="no_contact")
                print("\n--- draft email ---")
                print(f"Subject: {m['subject']}\n\n{m['body']}{mailer.footer(cfg)}")
    return db.business(row["id"])

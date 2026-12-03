"""`siteflip app`: a local web app. Type how many websites and what the email should say,
then watch it find businesses, check their sites, build new ones, write and send emails.

Runs on your computer at http://localhost:8765. Uses the free template builder unless you
tick "Use AI".
"""

from __future__ import annotations

import html as H
import json
import math
import re
import shutil
import subprocess
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import audit as A
from . import builder, discover, mailer, template, writer
from . import config as config_mod
from .brain import Brain
from .db import DB, now

UI = Path(__file__).parent / "templates" / "app.html"

CHAINS = re.compile(
    r"tesco|costa|greggs|mcdonald|specsavers|boots|halfords|screwfix|toolstation|sainsbury|lidl|aldi|co-?op\b|"
    r"subway|domino|pizza hut|kfc|nando|wetherspoon|starbucks|timpson|wickes|argos|currys|superdrug|savers|"
    r"card factory|morrisons|asda|iceland|waitrose|marks & spencer|pets at home|oxfam|cancer research|hospice|"
    r"barnardo|age uk|british heart|vodafone|\bo2\b|ladbrokes|william hill|coral|betfred|paddy power|jd sports|"
    r"sports direct|primark|tk maxx|poundland|b&m|the range|dunelm|travis perkins|selco|jewson|howdens|"
    r"post office|santander|barclays|hsbc|lloyds|natwest|halifax|nationwide|tsb|bupa|mydentist|vets4pets|medivet|"
    r"premier inn|travelodge|holiday inn|hilton|marriott|ibis|whsmith|waterstones|pizza express|zizzi|prezzo|"
    r"harvester|toby carvery|beefeater|greene king|wagamama|pret|caffe nero|five guys|burger king|papa john|"
    r"hobbs|jewells|supercuts|dune london|rigby|procook|newbie|menkind|garage clothing|american golf|scs\b|easy bathrooms|"
    r"rowland hall|chisholm|flying tiger|lego|bodycare|morleys|poundstretcher|ecobat|park vets|easipetcare|ivc|"
    r"puregym|well pharmacy|lloyds pharmacy|superdrug|the gym|anytime fitness|kwik fit|tui\b|next\b|deichmann|footasylum|safestore|tapi|bannatyne", re.I)
DONE = ("contacted", "emailed", "replied", "meeting", "closed", "unsubscribed", "not_interested")


class Job:
    def __init__(self):
        self.events: list[dict] = []
        self.lock = threading.Lock()
        self.running = False
        self.stop = False

    def emit(self, kind: str, **data):
        with self.lock:
            self.events.append({"i": len(self.events), "t": kind, **data})

    def since(self, n: int) -> list[dict]:
        with self.lock:
            return self.events[n:]


JOB = Job()


def _finding_sentence(name: str, findings: list[dict]) -> str:
    if not findings:
        return f"I had a look at the {name} website and thought it could do more to win you customers."
    top = sorted(findings, key=lambda f: -f["points"])[0]
    if top["key"] == "no_website":
        return f"I was looking for {name} online and couldn't find a website for you, so people searching nearby may not come across you."
    plain = top["plain"]
    if not plain.startswith(("the ", "its ", "it ")):
        plain = ("the " + plain) if plain.startswith(("footer", "homepage", "secure", "website")) else "it " + plain
    return f"I had a look at the {name} website and noticed {plain}."


def _email(name: str, findings: list[dict], user_text: str, link: str, me: dict) -> tuple[str, str]:
    """Template email (no AI). Returns (plain, html)."""
    if "FILL" in (me.get("name") or ""):
        me = {**me, "name": ""}
    intro = f"I'm {me['name'].split()[0]}, a local web designer." if me.get("name") else "I'm a local web designer."
    user_text = (user_text or "").replace("{name}", name).strip()
    paras = [intro + " " + _finding_sentence(name, findings),
             "I've put together a free preview of how a new site could look:",
             "@@LINK@@"] + ([user_text] if user_text else []) + \
            ["Would you like it to go live? If so, just let me know a good time to call.", "Thanks" + (f"\n{me['name'].split()[0]}" if me.get("name") else "")]
    plain = "Hello,\n\n" + "\n\n".join(link if p == "@@LINK@@" else p for p in paras)
    btn = (f'<p><a href="{H.escape(link)}" style="display:inline-block;background:#111;color:#fff;padding:12px 22px;'
           f'border-radius:999px;text-decoration:none;font-weight:600">View your new website</a></p>')
    body = "".join(btn if p == "@@LINK@@" else f"<p>{H.escape(p).replace(chr(10), '<br>')}</p>" for p in paras)
    html = ('<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.55;color:#222"><p>Hello,</p>'
            + body + '<p style="color:#888;font-size:12px">Not interested? Just reply "no thanks" and I won\'t email again.</p></div>')
    return plain, html


def _publish(cfg: dict, slugs: list[str], job: Job) -> str | None:
    """Copies sites into a public GitHub repo and returns a base URL, or uses preview_base_url."""
    pub = cfg.get("publish") or {}
    src = Path(cfg["out_dir"]) / "sites"
    if pub.get("git_dir") and pub.get("github"):
        repo = Path(pub["git_dir"]).expanduser()
        sub = pub.get("subdir", "previews")
        for s in slugs:
            dst = repo / sub / s
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copy(src / s / "index.html", dst / "index.html")
        run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True)
        run("add", sub)
        run("commit", "-m", f"Add {len(slugs)} website previews")
        p = run("push")
        if p.returncode:
            job.emit("warn", msg="git push failed: " + p.stderr[-300:])
            return None
        sha = run("rev-parse", "--short", "HEAD").stdout.strip()
        return f"https://rawcdn.githack.com/{pub['github']}/{sha}/{sub}"
    base = (cfg["pipeline"].get("preview_base_url") or "").rstrip("/")
    return base or None


def run_job(cfg_path: str, p: dict, job: Job) -> None:
    job.running, job.stop = True, False
    try:
        _run(cfg_path, p, job)
    except Exception as e:  # show anything unexpected in the UI
        job.emit("error", msg=f"{type(e).__name__}: {e}")
    finally:
        job.running = False
        job.emit("end")


def _run(cfg_path: str, p: dict, job: Job) -> None:
    cfg = config_mod.load(cfg_path)
    db = DB(Path(cfg["data_dir"]) / "siteflip.db")
    count = max(1, min(int(p.get("count") or 5), 50))
    location = p.get("location") or cfg["search"]["location"]
    radius_km = float(p.get("miles") or 10) * 1.609
    use_ai, send = bool(p.get("ai")), bool(p.get("send"))
    min_score = int(p.get("min_score") or cfg["pipeline"]["min_score"] or 35)
    me = cfg["me"]
    if send:
        miss = config_mod.missing_for_sending(cfg)
        if miss:
            job.emit("error", msg="To send for real, fill in: " + ", ".join(miss) + ". Untick 'Send' to just preview.")
            return

    # 1. Find
    job.emit("step", step="find", msg=f"Searching the map within {p.get('miles') or 10} miles of {location}...")
    lat, lon = discover.geocode(location)
    job.emit("center", lat=lat, lon=lon)
    try:
        found = discover.find_businesses(location, radius_km, cfg["search"].get("categories") or [], 25000)
        new = sum(db.upsert_business(b) for b in found)
        job.emit("found", n=len(found), new=new)
    except Exception as e:
        job.emit("warn", msg=f"Map search failed ({e}); using businesses already saved.")

    # 2. Check
    job.emit("step", step="check", msg="Checking their websites...")
    k = math.cos(math.radians(lat))
    dist = lambda b: ((b["lat"] or 99) - lat) ** 2 + (((b["lon"] or 99) - lon) * k) ** 2
    pool = [b for b in db.businesses(order="id") if b["status"] not in DONE and not CHAINS.search(b["name"])
            and (b["website"] or (b["email"] and not A.is_free_webmail(b["email"])))
            and b["lat"] is not None and dist(b) <= (radius_km / 111) ** 2]
    from collections import Counter
    dom = lambda e: (e or "").lower().rsplit("@", 1)[-1]
    many = {k for k, v in Counter(dom(b["email"]) for b in db.businesses(order="id") if b["email"]).items() if v >= 2}
    pool = [b for b in pool if dom(b["email"]) not in many]
    emailed = {r[0].lower() for r in db.conn.execute("SELECT to_addr FROM messages WHERE status='sent'")}
    pool = [b for b in pool if not (b["email"] and b["email"].lower() in emailed)]
    pool.sort(key=dist)
    picked: list[dict] = []
    ex = ThreadPoolExecutor(16)
    i = 0
    while len(picked) < count and i < len(pool) and not job.stop:
        batch = pool[i:i + 32]
        i += 32
        todo = []
        for b in batch:
            stale = any(f["key"] in ("error", "parked", "down") for f in (b["findings"] or []))
            if b["score"] is not None and not stale:  # already checked on an earlier run
                todo.append((b, None))
            else:
                todo.append((b, ex.submit(A.audit, b)))
        for b, fut in todo:
            if len(picked) >= count or job.stop:
                break
            if fut:
                try:
                    score, findings, facts = fut.result(timeout=60)
                except Exception:
                    continue
                email = b.get("email") or A.best_email(facts, b.get("website"))
                if email and A.is_free_webmail(email):
                    email = None
                db.update_business(b["id"], score=score, findings=findings, facts=facts, email=email,
                                   status="audited" if email else "no_contact")
                b = db.business(b["id"])
            ok = bool(b["email"]) and b["email"].lower() not in emailed and (b["score"] or 0) >= min_score and b["status"] not in DONE
            top = sorted(b["findings"] or [], key=lambda f: -f["points"])[:2]
            job.emit("check", id=b["id"], name=b["name"], score=b["score"], ok=ok, lat=b["lat"], lon=b["lon"],
                     issues=[f["plain"] for f in top], why="" if ok else ("no email" if not b["email"] else "site is fine"))
            if ok:
                picked.append(b)
    ex.shutdown(wait=False, cancel_futures=True)
    if not picked:
        job.emit("error", msg="No businesses matched. Try a bigger radius or a lower 'how bad' score.")
        return

    # 3. Build
    job.emit("step", step="build", msg=f"Building {len(picked)} websites...")
    brain = Brain(cfg) if use_ai else None
    designer = next((x for x in (me.get("business"), me.get("name")) if x and "FILL" not in x), "an independent web designer")
    slugs = {}
    for b in picked:
        if job.stop:
            return
        slug = builder.slugify(b["name"])
        job.emit("building", id=b["id"], name=b["name"])
        try:
            html = builder.build_site(brain, cfg, b, b["findings"] or [], b["facts"] or {}) if use_ai \
                else template.build(b, b["facts"], designer)
        except Exception as e:
            job.emit("warn", msg=f"AI build failed for {b['name']} ({e}); using the template.")
            html = template.build(b, b["facts"], designer)
        path = builder.save_site(cfg["out_dir"], slug, html)
        db.update_business(b["id"], slug=slug, site_path=str(path), status="built")
        slugs[b["id"]] = slug
        job.emit("built", id=b["id"], slug=slug)

    # 4. Publish
    job.emit("step", step="publish", msg="Putting the websites online...")
    base = _publish(cfg, list(slugs.values()), job)
    if not base and send:
        job.emit("error", msg="Websites need a public link before emails can go out. Set publish.git_dir + publish.github "
                              "(or pipeline.preview_base_url) in siteflip.yaml.")
        return
    link = (lambda s: f"{base}/{s}/index.html") if base else (lambda s: f"/site/{s}/")
    job.emit("published", base=base or "")

    # 5. Write + send
    job.emit("step", step="write", msg="Writing the emails...")
    calls = []
    for b in picked:
        if job.stop:
            return
        url = link(slugs[b["id"]])
        if use_ai:
            try:
                e = writer.first_email(brain, cfg, b, b["findings"] or [], url, extra=p.get("text", ""))
                subject, plain = e["subject"], e["body"]
                html = "<div style=\"font-family:Arial,sans-serif;font-size:15px;line-height:1.55\">" + \
                    H.escape(plain).replace("\n", "<br>").replace(H.escape(url), f'<a href="{H.escape(url)}">View your new website</a>') + "</div>"
            except Exception as err:
                job.emit("warn", msg=f"AI email failed for {b['name']} ({err}); using the template.")
                use_ai = False
        if not use_ai:
            subject = (p.get("subject") or "a new website for {name}").replace("{name}", b["name"]).lower()
            plain, html = _email(b["name"], b["findings"] or [], p.get("text", ""), url, me)
        job.emit("email", id=b["id"], to=b["email"], subject=subject, body=plain)
        status = "draft"
        if send:
            try:
                mid = mailer.send(cfg, b["email"], subject, plain, html=html)
                db.add_message(business_id=b["id"], kind="initial", direction="out", to_addr=b["email"], subject=subject,
                               body=plain, status="sent", message_id=mid, sent_at=now())
                db.update_business(b["id"], status="contacted")
                status = "sent"
                time.sleep(2)
            except Exception as err:
                job.emit("warn", msg=f"Sending to {b['email']} failed: {err}")
                status = "failed"
        job.emit("sent", id=b["id"], status=status)
        calls.append({"name": b["name"], "phone": re.sub(r"^\+44\s?", "0", (b["phone"] or (b["facts"] or {}).get("phone") or "").split(";")[0]),
                      "email": b["email"], "status": status})
    job.emit("step", step="done", msg="All done.")
    job.emit("done", calls=calls)


class Handler(BaseHTTPRequestHandler):
    cfg_path = "siteflip.yaml"

    def log_message(self, *a):
        pass

    def _send(self, code: int, body: bytes, ctype: str = "application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            return self._send(200, UI.read_bytes(), "text/html; charset=utf-8")
        if u.path == "/api/events":
            n = int(parse_qs(u.query).get("since", ["0"])[0])
            return self._send(200, json.dumps({"running": JOB.running, "events": JOB.since(n)}).encode())
        if u.path == "/api/config":
            cfg = config_mod.load(self.cfg_path)
            return self._send(200, json.dumps({"location": cfg["search"]["location"], "missing": config_mod.missing_for_sending(cfg),
                                               "name": cfg["me"].get("name", ""),
                                               "publish": bool((cfg.get("publish") or {}).get("git_dir") or cfg["pipeline"].get("preview_base_url"))}).encode())
        m = re.match(r"^/site/([a-z0-9-]+)/?$", u.path)
        if m:
            cfg = config_mod.load(self.cfg_path)
            f = Path(cfg["out_dir"]) / "sites" / m.group(1) / "index.html"
            if f.exists():
                return self._send(200, f.read_bytes(), "text/html; charset=utf-8")
        self._send(404, b"not found", "text/plain")

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/api/start":
            if JOB.running:
                return self._send(409, b'{"error":"already running"}')
            JOB.events.clear()
            threading.Thread(target=run_job, args=(self.cfg_path, body, JOB), daemon=True).start()
            return self._send(200, b'{"ok":true}')
        if self.path == "/api/stop":
            JOB.stop = True
            return self._send(200, b'{"ok":true}')
        self._send(404, b"{}")


def serve(cfg_path: str, port: int = 8765, open_browser: bool = True) -> None:
    Handler.cfg_path = cfg_path
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://localhost:{port}"
    print(f"Siteflip app running at {url}  (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass

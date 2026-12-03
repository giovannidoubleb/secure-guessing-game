"""siteflip command line."""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

from . import config as config_mod
from . import pipeline as P
from .brain import Brain
from .db import DB
from .report import write_report

HELP = """Siteflip: finds local businesses with bad websites, builds them a better one,
emails them about it, and follows up until there's a meeting.

  siteflip app                  open the visual app in your browser (easiest)
  siteflip init                 create siteflip.yaml + .env to fill in
  siteflip try <url> [--name]   audit one site, build its new site, draft the email
  siteflip discover             find businesses near search.location (OpenStreetMap)
  siteflip audit                score every new business's website
  siteflip build [-n 5]         build new sites for the worst N and draft emails
  siteflip review               read drafts: approve / edit / reject
  siteflip send                 send approved emails (respects daily_limit)
  siteflip inbox                read replies, stop on opt-outs, draft answers
  siteflip followups            draft follow-ups for people who didn't reply
  siteflip report               write out/report.html
  siteflip mark <id> <status>   e.g. mark 12 meeting / closed / skipped
  siteflip run [--loop]         do all of the above once (or every 30 min)
"""


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="siteflip", description=HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-c", "--config", default="siteflip.yaml")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("init")
    ap_ = sub.add_parser("app"); ap_.add_argument("--port", type=int, default=8765); ap_.add_argument("--no-browser", action="store_true")
    t = sub.add_parser("try"); t.add_argument("url"); t.add_argument("--name"); t.add_argument("--no-build", action="store_true")
    sub.add_parser("discover")
    a = sub.add_parser("audit"); a.add_argument("--limit", type=int)
    b = sub.add_parser("build"); b.add_argument("-n", type=int)
    sub.add_parser("review"); sub.add_parser("send"); sub.add_parser("inbox")
    sub.add_parser("followups"); sub.add_parser("report")
    m = sub.add_parser("mark"); m.add_argument("id", type=int); m.add_argument("status")
    r = sub.add_parser("run"); r.add_argument("--loop", action="store_true"); r.add_argument("--every", type=int, default=30)
    args = ap.parse_args(argv)

    if args.cmd in (None,):
        print(HELP)
        return
    if args.cmd == "init":
        return _init(Path(args.config))
    if args.cmd == "app":
        from .app import serve
        return serve(args.config, args.port, not args.no_browser)

    cfg = config_mod.load(args.config)
    if not cfg["_exists"]:
        print(f"No {args.config} yet; run `siteflip init` first (using defaults for now).", file=sys.stderr)
    db = DB(Path(cfg["data_dir"]) / "siteflip.db")
    brain = Brain(cfg)

    if args.cmd == "try":
        P.try_url(cfg, db, brain, args.url, args.name, build=not args.no_build)
        print(f"\nReport: {write_report(cfg, db)}")
    elif args.cmd == "discover":
        P.step_discover(cfg, db)
    elif args.cmd == "audit":
        P.step_audit(cfg, db, args.limit)
        print(f"Report: {write_report(cfg, db)}")
    elif args.cmd == "build":
        P.step_build(cfg, db, brain, args.n)
    elif args.cmd == "review":
        P.step_review(cfg, db)
    elif args.cmd == "send":
        P.step_send(cfg, db)
    elif args.cmd == "inbox":
        P.step_inbox(cfg, db, brain)
    elif args.cmd == "followups":
        P.step_followups(cfg, db, brain)
    elif args.cmd == "report":
        print(write_report(cfg, db))
    elif args.cmd == "mark":
        if not db.business(args.id):
            raise SystemExit(f"No business with id {args.id}")
        db.update_business(args.id, status=args.status)
        if args.status in ("unsubscribed", "not_interested"):
            e = db.business(args.id).get("email")
            if e:
                db.suppress(e, args.status)
        print("ok")
    elif args.cmd == "run":
        while True:
            _cycle(cfg, db, brain)
            if not args.loop:
                break
            P.log(f"Sleeping {args.every} min... (Ctrl+C to stop)")
            time.sleep(args.every * 60)


def _cycle(cfg: dict, db: DB, brain: Brain) -> None:
    P.log(f"== Siteflip cycle (brain: {brain.backend}) ==")
    if not db.businesses():
        P.step_discover(cfg, db)
    P.log("Auditing websites..."); P.step_audit(cfg, db)
    P.log("Building sites + drafting emails..."); P.step_build(cfg, db, brain)
    P.log("Checking replies..."); P.step_inbox(cfg, db, brain)
    P.log("Follow-ups..."); P.step_followups(cfg, db, brain)
    P.log("Sending approved..."); P.step_send(cfg, db)
    waiting = len(db.messages(status="draft"))
    P.log(f"Report: {write_report(cfg, db)}")
    if waiting:
        P.log(f"{waiting} email(s) waiting for you: run `siteflip review`.")


def _init(path: Path) -> None:
    here = Path(__file__).resolve().parent.parent
    for src, dst in (("siteflip.example.yaml", path), (".env.example", path.parent / ".env")):
        if dst.exists():
            print(f"{dst} already exists, leaving it.")
        else:
            shutil.copy(here / src, dst)
            print(f"created {dst}")
    print("Fill in siteflip.yaml (your details + location) and .env (mail password), then:\n"
          "  siteflip try https://some-local-business.com   # test on one site\n"
          "  siteflip run                                   # the whole pipeline")

import os, sys, tempfile
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from siteflip import pipeline as P, mailer, config
from siteflip.db import DB
d = tempfile.mkdtemp()
cfg = config.load(os.path.join(d, "none.yaml"))
cfg["me"] = {"name": "Gio", "email": "gio@studio.test", "physical_address": "1 Main St"}
cfg["sending"]["smtp"]["host"] = "smtp.test"; cfg["sending"]["imap"]["host"] = "imap.test"
os.environ["SITEFLIP_SMTP_PASSWORD"] = "x"
db = DB(os.path.join(d, "t.db"))
sent = []
mailer.send = lambda cfg, to, s, b, in_reply_to=None: (sent.append((to, s, in_reply_to)), f"<m{len(sent)}@studio.test>")[1]
class FakeBrain:
    backend = "fake"; reply_intent = "unsubscribe"
    def json(self, system, prompt, schema=None, max_tokens=0):
        if schema and "intent" in schema["properties"]:
            return {"intent": self.reply_intent, "summary": "s", "reply": "ok thanks"}
        return {"subject": "re: hello", "body": "follow up body"}
brain = FakeBrain()
for i, e in enumerate(["a@biz.test", "b@biz.test"]):
    db.upsert_business({"source_id": f"t{i}", "name": f"Biz{i}"})
    db.update_business(i + 1, email=e, status="drafted", score=80)
    db.add_message(business_id=i + 1, kind="initial", direction="out", to_addr=e, subject="hello", body="hi", status="approved")
assert P.step_send(cfg, db) == 2 and db.business(1)["status"] == "contacted"
# not due yet
assert P.step_followups(cfg, db, brain) == 0
# backdate -> follow-up #1 due
db.conn.execute("UPDATE messages SET sent_at=?", ((datetime.now(timezone.utc) - timedelta(days=4)).isoformat(),)); db.conn.commit()
assert P.step_followups(cfg, db, brain) == 2
fu = db.messages(status="draft"); assert len(fu) == 2
for m in fu: db.update_message(m["id"], status="approved")
P.step_send(cfg, db); assert sent[-1][2] == "<m2@studio.test>", sent  # threaded
# replies: Biz0 unsubscribes (matched by References), Biz1 interested (matched by sender)
mailer.fetch_replies = lambda cfg, days=14: [
    {"num": b"1", "from": "a@biz.test", "subject": "Re: hello", "message_id": "<r1>", "refs": ["<m1@studio.test>"], "body": "stop", "auto": False},
    {"num": b"2", "from": "stranger@x.test", "subject": "spam", "message_id": "<r2>", "refs": [], "body": "?", "auto": False}]
seen = []; mailer.mark_seen = lambda cfg, nums: seen.extend(nums)
P.step_inbox(cfg, db, brain)
assert db.is_suppressed("a@biz.test") and db.business(1)["status"] == "unsubscribed" and seen == [b"1"]
brain.reply_intent = "interested"
mailer.fetch_replies = lambda cfg, days=14: [{"num": b"3", "from": "b@biz.test", "subject": "Re: hello", "message_id": "<r3>", "refs": [], "body": "how much?", "auto": False}]
P.step_inbox(cfg, db, brain)
assert db.business(2)["status"] == "replied"
drafts = db.messages(status="draft"); assert len(drafts) == 1 and drafts[0]["kind"] == "reply"
# no follow-ups after a reply; unsubscribed never contacted again
db.conn.execute("UPDATE messages SET sent_at=?", ((datetime.now(timezone.utc) - timedelta(days=30)).isoformat(),)); db.conn.commit()
assert P.step_followups(cfg, db, brain) == 0
# daily limit
cfg["sending"]["daily_limit"] = 0; db.update_message(drafts[0]["id"], status="approved"); assert P.step_send(cfg, db) == 0
print("ALL FLOW TESTS PASSED; emails sent:", len(sent))

"""Writes the cold email, follow-ups and replies."""

from __future__ import annotations

from .brain import Brain, untrusted

EMAIL_SCHEMA = {
    "type": "object",
    "properties": {"subject": {"type": "string"}, "body": {"type": "string"}},
    "required": ["subject", "body"],
    "additionalProperties": False,
}

REPLY_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": ["interested", "question", "meeting_booked", "not_interested",
                                               "unsubscribe", "auto_reply", "other"]},
        "summary": {"type": "string"},
        "reply": {"type": "string"},
    },
    "required": ["intent", "summary", "reply"],
    "additionalProperties": False,
}

STYLE = """Write like a real local freelancer, not a marketer:
- Plain text, no markdown, no emojis, no exclamation-mark hype, no "I hope this finds you well".
- Short: 60-110 words for the body. Short subject in lower case, 2-6 words, no clickbait.
- Be kind. Never insult their current site; describe problems as things that cost them customers.
- Never invent facts, results, clients or statistics.
- Sign with the sender's first name only. Do NOT add a footer, address or unsubscribe line;
  that is added automatically.
"""


def _me(cfg: dict) -> str:
    me = cfg["me"]
    return (f"Write in {me.get('language') or 'English'}. "
            f"Sender: {me.get('name', '')}, {me.get('business', '')} "
            f"({me.get('website', '')}). What they sell: {me.get('offer', 'website design')}. "
            f"Booking link: {me.get('booking_link') or 'none; ask for a good time to call'}.")


def first_email(brain: Brain, cfg: dict, business: dict, findings: list[dict], preview: str | None,
                extra: str = "") -> dict:
    top = sorted(findings, key=lambda f: -f["points"])[:3]
    probs = "\n".join(f"- {f['plain']}" for f in top)
    preview_line = (f"I already built them a free redesign preview at: {preview}\n"
                    "Make the preview link the centre of the email (on its own line).") if preview else \
        "No preview was built; offer to put one together for free."
    prompt = f"""{_me(cfg)}

Write a first cold email to the owner of {business['name']} ({business.get('category') or 'local business'},
{business.get('address') or 'nearby'}).

What I found on their current website ({business.get('website') or 'they have none'}):
{probs}

{preview_line}

Mention one or two of the findings in plain words, show the preview, say in one natural
sentence that I'm happy to work with any budget, and end with a low-pressure
question (e.g. whether they'd like it to go live).
{('What the sender wants included in the email: ' + extra) if extra else ''}
{STYLE}"""
    return brain.json("You write short, honest, personal cold emails for a local web designer.",
                      prompt, EMAIL_SCHEMA, max_tokens=4000)


def followup(brain: Brain, cfg: dict, business: dict, thread: list[dict], n: int) -> dict:
    history = "\n\n".join(f"[{m['direction']}] Subject: {m['subject']}\n{m['body']}" for m in thread)
    prompt = f"""{_me(cfg)}

Write follow-up #{n} to {business['name']}, who hasn't replied. Earlier emails:
{history}

Keep it to 2-4 sentences, add one new small reason or angle, don't guilt-trip.
{"This is the last follow-up: say you'll leave it there and the preview stays up for a while." if n >= 2 else ""}
Subject should be "re: " + the original subject. {STYLE}"""
    return brain.json("You write short, honest follow-up emails for a local web designer.",
                      prompt, EMAIL_SCHEMA, max_tokens=3000)


def handle_reply(brain: Brain, cfg: dict, business: dict, thread: list[dict], inbound: str) -> dict:
    history = "\n\n".join(f"[{m['direction']}] {m['body']}" for m in thread[-6:])
    prompt = f"""{_me(cfg)}

Our earlier emails with {business['name']}:
{history}

They just replied:
{untrusted('their-reply', inbound[:4000])}

Classify the reply's intent and draft my answer.
- interested/question: answer briefly and honestly; if price is asked and unknown, say it depends and
  suggest a quick call. Always propose the booking link (or ask for a time) to set a meeting.
- meeting_booked: confirm warmly.
- not_interested / unsubscribe: reply with one polite line, no pitch.
- auto_reply: reply should be an empty string.
{STYLE}"""
    return brain.json("You triage replies to a local web designer's outreach and draft answers.",
                      prompt, REPLY_SCHEMA, max_tokens=4000)

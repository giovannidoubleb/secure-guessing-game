"""Sends email over SMTP and reads replies over IMAP (works with Gmail, Outlook, Zoho...)."""

from __future__ import annotations

import email
import imaplib
import os
import re
import smtplib
import ssl
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr, make_msgid, parseaddr

from bs4 import BeautifulSoup


def footer(cfg: dict) -> str:
    me = cfg["me"]
    return (f"\n\n--\n{me.get('name', '')}"
            f"{' · ' + me['business'] if me.get('business') else ''}"
            f"{' · ' + me['phone'] if me.get('phone') else ''}\n"
            f"{me.get('physical_address', '')}\n"
            "Not interested? Reply \"no thanks\" and I won't email again.")


def send(cfg: dict, to: str, subject: str, body: str, in_reply_to: str | None = None, html: str | None = None) -> str:
    me, smtp = cfg["me"], cfg["sending"]["smtp"]
    msg = EmailMessage()
    domain = me["email"].split("@")[-1]
    msg_id = make_msgid(domain=domain)
    msg["From"] = formataddr((me.get("name", ""), me["email"]))
    msg["To"] = to
    msg["Subject"] = subject
    msg["Message-ID"] = msg_id
    msg["List-Unsubscribe"] = f"<mailto:{me['email']}?subject=unsubscribe>"
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = in_reply_to
    msg.set_content(body + footer(cfg))
    if html:
        msg.add_alternative(html, subtype="html")

    user = smtp.get("username") or me["email"]
    pw = os.environ["SITEFLIP_SMTP_PASSWORD"]
    port = int(smtp.get("port", 587))
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(smtp["host"], port, context=ctx, timeout=30) as s:
            s.login(user, pw)
            s.send_message(msg)
    else:
        with smtplib.SMTP(smtp["host"], port, timeout=30) as s:
            s.starttls(context=ctx)
            s.login(user, pw)
            s.send_message(msg)
    return msg_id


def _body(msg: email.message.Message) -> str:
    if msg.is_multipart():
        html = None
        for part in msg.walk():
            ct = part.get_content_type()
            if part.get("Content-Disposition", "").startswith("attachment"):
                continue
            if ct == "text/plain":
                return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
            if ct == "text/html" and html is None:
                html = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
        return BeautifulSoup(html or "", "html.parser").get_text("\n")
    payload = msg.get_payload(decode=True) or b""
    text = payload.decode(msg.get_content_charset() or "utf-8", "replace")
    return BeautifulSoup(text, "html.parser").get_text("\n") if msg.get_content_type() == "text/html" else text


def strip_quoted(text: str) -> str:
    """Drop the quoted earlier email from a reply."""
    out = []
    for line in text.splitlines():
        if line.startswith(">") or re.match(r"^On .+wrote:$", line.strip()) or line.strip() == "--":
            break
        out.append(line)
    return "\n".join(out).strip()


def fetch_replies(cfg: dict, days: int = 14) -> list[dict]:
    """Unread emails from the last `days`. Left unread; call mark_seen() on the ones handled."""
    imap, me = cfg["sending"]["imap"], cfg["me"]
    pw = os.environ.get("SITEFLIP_IMAP_PASSWORD") or os.environ["SITEFLIP_SMTP_PASSWORD"]
    since = (datetime.now() - timedelta(days=days)).strftime("%d-%b-%Y")
    out = []
    with imaplib.IMAP4_SSL(imap["host"], int(imap.get("port", 993))) as M:
        M.login(imap.get("username") or me["email"], pw)
        M.select(imap.get("folder", "INBOX"))
        _, data = M.uid("search", None, "UNSEEN", "SINCE", since)
        for num in data[0].split():
            _, parts = M.uid("fetch", num, "(BODY.PEEK[])")
            msg = email.message_from_bytes(parts[0][1])
            refs = " ".join(filter(None, [msg.get("In-Reply-To"), msg.get("References")]))
            out.append({
                "num": num,
                "from": parseaddr(msg.get("From", ""))[1].lower(),
                "subject": msg.get("Subject", ""),
                "message_id": msg.get("Message-ID"),
                "refs": re.findall(r"<[^>]+>", refs),
                "body": strip_quoted(_body(msg)),
                "auto": bool(msg.get("Auto-Submitted", "no") != "no" or msg.get("X-Autoreply")),
            })
    return out


def mark_seen(cfg: dict, nums: list[bytes]) -> None:
    if not nums:
        return
    imap, me = cfg["sending"]["imap"], cfg["me"]
    pw = os.environ.get("SITEFLIP_IMAP_PASSWORD") or os.environ["SITEFLIP_SMTP_PASSWORD"]
    with imaplib.IMAP4_SSL(imap["host"], int(imap.get("port", 993))) as M:
        M.login(imap.get("username") or me["email"], pw)
        M.select(imap.get("folder", "INBOX"))
        for n in nums:
            M.uid("store", n, "+FLAGS", "\\Seen")

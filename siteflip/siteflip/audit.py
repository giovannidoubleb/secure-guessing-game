"""Scores how bad a business's website is (0 = great, 100 = terrible) and pulls out
the real facts (services, phone, hours, photos) used to build them a new one.

No AI here: plain HTTP requests and HTML checks, so it's free and fast.
"""

from __future__ import annotations

import re
import time
from datetime import date
from urllib.parse import urljoin, urlparse

import requests
import urllib3
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+44\s?\(?0?\)?\s?|\b0)\d{2,4}[\s-]?\d{3,4}[\s-]?\d{3,4}"  # UK
                      r"|(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}")  # US
FREE_BUILDERS = ("wixsite.com", "weebly.com", "godaddysites.com", "business.site", "sites.google.com",
                 "squarespace.com", "webnode.", "jimdosite.com", "wordpress.com", "blogspot.com")
SOCIAL_ONLY = ("facebook.com", "instagram.com", "yelp.com", "linktr.ee", "tiktok.com")
PARKED = ("under construction", "coming soon", "domain is for sale", "buy this domain",
          "parked free", "this site can't be reached", "website coming", "account suspended",
          "default web site page", "it works!")


def _finding(points: int, key: str, plain: str) -> dict:
    return {"points": points, "key": key, "plain": plain}


def normalize_url(url: str) -> str:
    url = url.strip()
    if not re.match(r"^https?://", url, re.I):
        url = "http://" + url
    return url


def fetch(url: str, timeout: int = 15):
    """Returns (response, ssl_ok, seconds) or raises requests.RequestException."""
    t0 = time.time()
    try:
        r = requests.get(url, headers=UA, timeout=timeout, allow_redirects=True)
        return r, True, time.time() - t0
    except requests.exceptions.SSLError:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        t0 = time.time()
        r = requests.get(url, headers=UA, timeout=timeout, allow_redirects=True, verify=False)
        return r, False, time.time() - t0


def audit(business: dict) -> tuple[int, list[dict], dict]:
    """Returns (score, findings, facts)."""
    url = business.get("website")
    facts: dict = {"name": business["name"], "category": business.get("category"),
                   "phone": business.get("phone"), "address": business.get("address"),
                   "emails": [business["email"]] if business.get("email") else []}
    if not url:
        return 100, [_finding(100, "no_website", "doesn't have a website at all")], facts

    url = normalize_url(url)
    host = urlparse(url).netloc.lower()
    if any(s in host for s in SOCIAL_ONLY):
        return 90, [_finding(90, "social_only", f"only has a {host.replace('www.', '').split('.')[0].title()} page instead of a real website")], facts

    try:
        r, ssl_ok, secs = fetch(url)
    except requests.RequestException:
        return 95, [_finding(95, "down", "website doesn't load at all right now")], facts

    findings: list[dict] = []
    if r.status_code in (401, 403, 429, 503):  # bot protection: we can't see the real page, so don't judge it
        return 0, [], facts
    if r.status_code >= 400:
        findings.append(_finding(60, "error", f"homepage returns an error page (HTTP {r.status_code})"))

    final = r.url
    facts["final_url"] = final
    html = (r.text or "")[:1_500_000]  # cap huge pages so parsing stays fast
    soup = BeautifulSoup(html, "html.parser")
    for s in soup(["script", "style", "noscript"]):
        s.extract()
    text = re.sub(r"\s+", " ", soup.get_text(" ")).strip()
    low = text.lower()
    raw_low = html.lower()
    words = len(text.split())

    if not final.lower().startswith("https://"):
        findings.append(_finding(15, "no_https", 'shows a "Not Secure" warning in Chrome (no HTTPS)'))
    elif not ssl_ok:
        findings.append(_finding(15, "bad_ssl", "has a broken security certificate, so browsers show a warning"))

    if not soup.find("meta", attrs={"name": re.compile("^viewport$", re.I)}):
        findings.append(_finding(20, "not_mobile", "isn't built for phones; text is tiny and you have to pinch-zoom"))

    years = [int(y) for y in re.findall(r"(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?((?:19|20)\d{2})", raw_low)]
    if years and max(years) <= date.today().year - 3:
        findings.append(_finding(10, "stale", f"footer still says © {max(years)}, so it looks abandoned"))

    if secs > 4:
        findings.append(_finding(10, "slow", f"took {secs:.1f}s to load the homepage"))
    if len(r.content) > 4_000_000:
        findings.append(_finding(5, "heavy", f"homepage is {len(r.content)/1e6:.1f} MB"))

    title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
    if not title or title.lower() in ("home", "untitled", "index", "welcome"):
        findings.append(_finding(5, "no_title", "has no proper page title, which hurts Google results"))
    desc = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
    if not desc or not (desc.get("content") or "").strip():
        findings.append(_finding(5, "no_description", "has no Google description"))

    if any(p in low for p in PARKED) and words < 300:
        findings.append(_finding(35, "parked", "looks unfinished (\"under construction\" / placeholder page)"))
    if any(b in final.lower() for b in FREE_BUILDERS):
        findings.append(_finding(10, "free_builder", "is on a free builder address instead of its own domain"))
    if words < 120 and r.status_code < 400:
        findings.append(_finding(10, "thin", "barely says anything about the business"))
    if soup.find(["embed", "object"]) or ".swf" in raw_low:
        findings.append(_finding(15, "flash", "still uses Flash, which no browser plays anymore"))
    if re.search(r"jquery[.-]?1\.\d", raw_low):
        findings.append(_finding(5, "old_jquery", "runs on 10+ year old code (jQuery 1.x)"))
    if len(soup.find_all("table")) >= 3 and not soup.find("meta", attrs={"name": "viewport"}):
        findings.append(_finding(5, "tables", "uses an old table-based layout"))
    if soup.find(["font", "marquee", "center", "frameset", "frame"]):
        findings.append(_finding(5, "ancient_html", "uses HTML from the early 2000s"))
    if not soup.find("a", href=re.compile(r"^tel:", re.I)):
        findings.append(_finding(5, "no_tap_to_call", "has no tap-to-call button for mobile visitors"))
    if not soup.find("form") and not re.search(r"book|reserv|appointment|schedule|order online|calendly", low):
        findings.append(_finding(5, "no_cta", "has no way to book, order or send a message online"))

    score = min(100, sum(f["points"] for f in findings))
    _extract_facts(soup, html, final, facts)
    if not facts["emails"]:
        _find_contact_email(soup, final, facts)
    return score, findings, facts


JUNK_EMAIL = re.compile(r"\.(png|jpe?g|gif|svg|webp)$|@(example\.(com|org|net)|domain\.com|email\.com|"
                        r"yourdomain\.com|mysite\.com|website\.com)$|^u00|^(press|marketing|people|careers|jobs|hr|privacy|gdpr|dpo|noreply|no-reply)@|sentry|wixpress|godaddy", re.I)


def _plausible_email(e: str) -> bool:
    return not JUNK_EMAIL.search(e)


def _extract_facts(soup: BeautifulSoup, html: str, base: str, facts: dict) -> None:
    facts["title"] = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
    d = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
    facts["description"] = (d.get("content") or "").strip() if d else ""
    facts["headings"] = [h.get_text(" ", strip=True) for h in soup.find_all(["h1", "h2", "h3"])][:20]
    paras = [p.get_text(" ", strip=True) for p in soup.find_all(["p", "li", "td"])]
    body = " \n".join(p for p in paras if len(p) > 25)
    facts["text"] = body[:6000]
    emails = set(facts.get("emails") or [])
    for a in soup.find_all("a", href=re.compile(r"^mailto:", re.I)):
        emails.add(a["href"][7:].split("?")[0].strip())
    for e in EMAIL_RE.findall(html):
        if _plausible_email(e):
            emails.add(e)
    facts["emails"] = sorted(emails)[:5]
    if not facts.get("phone"):
        tel = soup.find("a", href=re.compile(r"^tel:", re.I))
        m = PHONE_RE.search(soup.get_text(" "))
        facts["phone"] = tel["href"][4:] if tel else (m.group(0) if m else None)
    hours = re.search(r"((?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?\s*[-–:].{0,160})", soup.get_text(" "), re.I)
    facts["hours_hint"] = hours.group(1).strip() if hours else ""
    imgs = []
    for img in soup.find_all("img", src=True):
        src = urljoin(base, img["src"])
        if src.startswith("http") and not re.search(r"pixel|spacer|blank|1x1|\.gif$", src, re.I):
            imgs.append({"src": src, "alt": img.get("alt", "")})
    facts["images"] = imgs[:10]
    socials = set()
    for a in soup.find_all("a", href=True):
        if any(s in a["href"] for s in ("facebook.com", "instagram.com", "yelp.com", "tiktok.com", "google.com/maps")):
            socials.add(a["href"])
    facts["socials"] = sorted(socials)[:6]


def _find_contact_email(soup: BeautifulSoup, base: str, facts: dict) -> None:
    link = soup.find("a", href=True, string=re.compile("contact", re.I)) or \
        soup.find("a", href=re.compile("contact", re.I))
    if not link:
        return
    try:
        r, _, _ = fetch(urljoin(base, link["href"]), timeout=10)
    except requests.RequestException:
        return
    s = BeautifulSoup(r.text or "", "html.parser")
    found = {a["href"][7:].split("?")[0] for a in s.find_all("a", href=re.compile(r"^mailto:", re.I))}
    found |= {e for e in EMAIL_RE.findall(r.text or "") if _plausible_email(e)}
    facts["emails"] = sorted(found)[:5]


FREE_WEBMAIL = ("gmail.", "googlemail.", "hotmail.", "outlook.", "live.", "yahoo.", "aol.", "icloud.",
                "me.com", "btinternet.", "sky.com", "talktalk.", "virginmedia.", "ntlworld.", "msn.")


def is_free_webmail(email: str) -> bool:
    domain = email.lower().rsplit("@", 1)[-1]
    return any(domain.startswith(f) or domain == f for f in FREE_WEBMAIL)


def best_email(facts: dict, website: str | None) -> str | None:
    """Prefer an address on the business's own domain over random ones."""
    emails = facts.get("emails") or []
    if not emails:
        return None
    host = urlparse(normalize_url(website)).netloc.lower().removeprefix("www.") if website else ""
    for e in emails:
        if host and e.lower().endswith("@" + host):
            return e
    for pref in ("info@", "contact@", "hello@", "office@"):
        for e in emails:
            if e.lower().startswith(pref):
                return e
    return emails[0]

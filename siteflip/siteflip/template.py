"""Builds a website from a ready-made template, with no AI (free and instant).

Only the business's real details (name, phone, address, email) are filled in; the rest is
honest, general copy for that type of business.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

TPL = (Path(__file__).parent / "templates" / "site.html").read_text(encoding="utf-8")

# type: (colour, label, tagline, [(card title, card line) x3])
TYPES = {
    "food": ("#c49a7f", "Food & drink", "Fresh food, friendly faces, right on your doorstep.",
             [("Menu", "Freshly made food and drink."), ("Takeaway", "Call ahead and collect."), ("Visit", "Pop in and say hello.")]),
    "beauty": ("#c7a0b8", "Hair & beauty", "Look and feel your best, close to home.",
               [("Hair", "Cuts, styling and colour."), ("Beauty", "Treatments to help you unwind."), ("Bookings", "Call to book your slot.")]),
    "health": ("#88aab8", "Health & care", "Friendly, professional care for the local community.",
               [("Appointments", "Call to arrange a visit."), ("Care", "Professional and caring."), ("Local", "Easy to reach, close to home.")]),
    "car": ("#8fa3a0", "Car servicing & repairs", "Local car servicing and repairs you can trust.",
            [("Servicing", "Keep your car running smoothly."), ("Repairs", "Diagnosis and repairs for everyday faults."), ("MOT prep", "Get your car ready for its test.")]),
    "trade": ("#7f9bb3", "Trade & home services", "Reliable local trades for your home and business.",
              [("Quotes", "Tell us what you need."), ("Quality work", "Done properly, first time."), ("Local", "Covering the surrounding area.")]),
    "kids": ("#9fb59a", "Childcare & family", "A warm, caring place for little ones to grow.",
             [("Care", "Friendly, nurturing staff."), ("Play & learn", "Every day is an adventure."), ("Visits", "Call to arrange a look around.")]),
    "office": ("#8a9fc4", "Professional services", "Clear, friendly advice from a local team.",
               [("Advice", "Straightforward help when you need it."), ("Local", "A team that knows the area."), ("Get in touch", "Call or email to talk it through.")]),
    "shop": ("#b3a0c4", "Local shop", "A friendly local shop with plenty to discover.",
             [("Products", "A great range in store."), ("Advice", "Ask us anything."), ("Visit", "Come and see us.")]),
    "stay": ("#9aa88a", "Places to stay", "A comfortable stay with a warm welcome.",
             [("Rooms", "Comfortable, clean and quiet."), ("Location", "Handy for the local area."), ("Bookings", "Call or email to book.")]),
}


def kind(category: str | None) -> str:
    c = (category or "").lower()
    rules = [("food", r"restaurant|cafe|fast_food|pub|bar|bakery|butcher|ice_cream|deli|confection"),
             ("beauty", r"hairdresser|beauty|barber|nail|tattoo|massage|cosmetic"),
             ("health", r"dentist|doctor|clinic|pharmacy|chemist|veterinary|healthcare|optician|physio"),
             ("car", r"car|tyre|motor|garage"),
             ("kids", r"childcare|kindergarten|nursery|toy|party"),
             ("trade", r"craft|trade|doityourself|hardware|plumb|electric|glaz|builder|roof"),
             ("office", r"office|lawyer|accountant|estate_agent|insurance|tax|financial"),
             ("stay", r"hotel|guest_house|motel|tourism")]
    for k, rx in rules:
        if re.search(rx, c):
            return k
    return "shop"


def build(business: dict, facts: dict | None = None, designer: str = "an independent web designer") -> str:
    facts = facts or {}
    e = html.escape
    name = business["name"]
    email = business.get("email") or ""
    phone = (business.get("phone") or facts.get("phone") or "").split(";")[0].strip()
    tel = re.sub(r"[^\d+]", "", phone)
    pretty = re.sub(r"^\+44\s?", "0", phone)
    addr = business.get("address") or ""
    parts = [p.strip() for p in addr.split(",") if p.strip()]
    town = parts[-2] if len(parts) >= 2 else (parts[-1] if parts else "your area")
    col, label, tag, cards = TYPES[kind(business.get("category"))]
    desc = (facts.get("description") or "").strip()
    about = e(desc) if 30 < len(desc) < 300 else f"{e(name)}: {e(tag)}"
    card_html = "".join(
        f'<div class="card r{i}"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/></svg>'
        f'<div><small>{e(t)}</small><b>{e(l)}</b></div></div>' for i, (t, l) in enumerate(cards))
    contact = " or ".join(x for x in (f"call us on {pretty}" if phone else "", f"email {email}" if email else "") if x)
    faq = [("How do I get in touch?", (contact[:1].upper() + contact[1:] + ".") if contact else "Pop in and see us."),
           ("Where are you?", f"You'll find us at {addr}." if addr else "We're local; get in touch for directions."),
           ("What are your opening hours?", "Hours can change, so give us a quick call before you visit."),
           ("Can I get a quote or book?", "Yes. Just call or email with what you need and we'll get back to you."),
           ("Which areas do you cover?", f"We look after customers across {town} and the surrounding area.")]
    faq_html = "".join(f"<details><summary>{e(q)}<i></i></summary><p>{e(a)}</p></details>" for q, a in faq)
    ld = {"@context": "https://schema.org", "@type": "LocalBusiness", "name": name}
    ld.update({k: v for k, v in (("telephone", phone), ("email", email), ("address", addr)) if v})
    fld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    rep = {"{{NAME}}": e(name), "{{COL}}": col, "{{LABEL}}": e(label), "{{TAG}}": e(tag), "{{TEL}}": tel,
           "{{PHONE}}": e(pretty or "us"), "{{ADDR}}": e(addr or "Give us a call for directions."),
           "{{MAP}}": "https://www.google.com/maps/search/?api=1&query=" + re.sub(r"\s+", "+", e(f"{name} {addr}")),
           "{{EMAIL}}": e(email), "{{CARDS}}": card_html, "{{FAQ}}": faq_html, "{{TOWN}}": e(town),
           "{{LD}}": json.dumps(ld).replace("</", "<\\/"), "{{FLD}}": json.dumps(fld).replace("</", "<\\/"),
           "{{W}}": str(max(320, int(len(name) * 40)))}
    out = TPL.replace("an independent web designer", e(designer))
    out = out.replace("About</div><h2>Local, friendly and easy to reach.</h2><p>{{NAME}} - {{TAG}}",
                      "About</div><h2>Local, friendly and easy to reach.</h2><p>" + about)
    for k, v in rep.items():
        out = out.replace(k, v)
    return out


# --- "mono" style: monochrome, frosted pill nav, dark hero with silk wave ---------------
MONO = (Path(__file__).parent / "templates" / "mono.html").read_text(encoding="utf-8")

SERVICES = {  # type: [(title, short label, [3 bullets]) x3]
    "food": [("Eat in", "Fresh daily", ["Made to order", "Friendly service", "Relaxed setting"]),
             ("Takeaway", "Call ahead", ["Order by phone", "Quick collection", "Local favourites"]),
             ("Events", "Ask us", ["Group bookings", "Special occasions", "Catering on request"])],
    "beauty": [("Hair", "Cut & style", ["Cuts and styling", "Colour", "Treatments"]),
               ("Beauty", "Treat yourself", ["Relaxing treatments", "Skin and nails", "Special occasions"]),
               ("Bookings", "Call to book", ["Flexible times", "Walk-ins welcome", "Gift ideas"])],
    "health": [("Appointments", "Call to book", ["New patients welcome", "Friendly team", "Clear advice"]),
               ("Care", "Professional", ["Check-ups", "Treatments", "Aftercare"]),
               ("Local", "Easy to reach", ["Close to home", "Phone support", "Helpful staff"])],
    "car": [("Servicing", "Keep it running", ["Regular servicing", "Oil and filters", "Health checks"]),
            ("Repairs", "Fixed properly", ["Diagnostics", "Brakes and clutches", "Everyday faults"]),
            ("MOT prep", "Get test-ready", ["Pre-MOT checks", "Fixes explained", "Fair advice"])],
    "trade": [("Quotes", "Free to ask", ["Tell us the job", "Clear pricing", "No pressure"]),
              ("The work", "Done right", ["Quality materials", "Tidy and reliable", "On time"]),
              ("Aftercare", "We're local", ["Easy to reach", "Advice after", "Repeat customers"])],
    "kids": [("Care", "Warm & safe", ["Caring staff", "Safe setting", "Daily updates"]),
             ("Play & learn", "Every day", ["Creative play", "Outdoor time", "Early learning"]),
             ("Visit us", "Look around", ["Book a visit", "Meet the team", "Ask anything"])],
    "office": [("Advice", "Clear & honest", ["Plain English", "Friendly team", "Practical help"]),
               ("Services", "Tailored", ["Personal clients", "Small businesses", "Ongoing support"]),
               ("Get started", "Free chat", ["Call or email", "Quick response", "No obligation"])],
    "shop": [("In store", "Come and browse", ["Great range", "Friendly advice", "Local stock"]),
             ("Orders", "Ask us", ["Special orders", "Reserve by phone", "Gift ideas"]),
             ("Visit", "Easy to find", ["Central location", "Helpful staff", "Regular customers"])],
    "stay": [("Rooms", "Comfortable", ["Clean and quiet", "Comfy beds", "Warm welcome"]),
             ("Location", "Handy", ["Explore the area", "Local tips", "Easy access"]),
             ("Bookings", "Call or email", ["Direct bookings", "Flexible stays", "Ask about groups"])],
}


ACC = {"food": "#ff6a1a", "beauty": "#ff5c9a", "health": "#3d9bff", "car": "#ffb800", "trade": "#ff7a1a",
       "kids": "#3fcf7f", "office": "#7b8cff", "shop": "#ff4f8b", "stay": "#2fcfa8"}


IMG = [(r"car_parts|motorsport|pick-a-part|parts", "parts"), (r"weld|metal", "weld"), (r"supermarket|grocer|convenience|bazaar", "grocery"),
       (r"health_food|nutrition|vitamin|healthy", "health"), (r"cafe|coffee|bakery|restaurant|fast_food|bistro|deli", "cafe"), (r"pub|bar\b|brew", "pub"),
       (r"car_repair|mot|garage|tyre|auto", "garage"), (r"shop:car\b|car_sales", "cars"),
       (r"hairdresser|barber|hair", "hair"), (r"beauty|nail|aesthetic|spa|sunbed", "beauty"), (r"tattoo|pierc", "tattoo"),
       (r"dentist|dental", "dentist"), (r"veterinary|vet", "vet"), (r"plumber|heating", "plumber"),
       (r"joiner|carpenter|builder|construction|projects", "joiner"), (r"gardener|landscap|fencing", "garden"),
       (r"accountant|office|lawyer|insurance", "office"), (r"estate_agent|letting", "house"), (r"hotel|guest_house|lodge|b&b", "hotel"),
       (r"carpet|flooring", "carpet"), (r"furniture|bed", "furniture"), (r"gold|jewel", "gold"), (r"knit|wool|yarn|fabric", "yarn"),
       (r"supermarket|grocer|convenience|bazaar", "grocery"), (r"health_food|nutrition|vitamin", "health"), (r"gift|twit", "gift"),
       (r"locksmith|lock", "keys"), (r"travel", "travel"), (r"weld|metal", "weld"), (r"egg|farm", "eggs"), (r"mall|arcade", "shops"),
       (r"newsagent|news", "news")]
TYPE_IMG = {"food": "cafe", "beauty": "beauty", "health": "dentist", "car": "garage", "trade": "joiner", "kids": "garden",
            "office": "office", "shop": "shops", "stay": "hotel"}
SNOWJS = """(function(){const h=document.getElementById('top'),c=h.querySelector('.snow');if(!c||matchMedia('(prefers-reduced-motion:reduce)').matches)return;const x=c.getContext('2d');let W,H,F=[];
function rs(){W=c.width=h.offsetWidth;H=c.height=h.offsetHeight}rs();addEventListener('resize',rs);for(let i=0;i<70;i++)F.push({x:Math.random()*W,y:Math.random()*H,r:Math.random()*2.4+.6,s:Math.random()*.6+.3,d:Math.random()*6});
(function f(){x.clearRect(0,0,W,H);x.fillStyle='rgba(255,255,255,.85)';for(const p of F){p.y+=p.s;p.d+=.01;p.x+=Math.sin(p.d)*.4;if(p.y>H){p.y=-4;p.x=Math.random()*W}x.beginPath();x.arc(p.x,p.y,p.r,0,7);x.fill()}requestAnimationFrame(f)})()})();"""


def build_mono(business: dict, facts: dict | None = None, designer: str = "an independent web designer",
               img_base: str = "../_img/", xmas: bool | None = None) -> str:
    if xmas is None:
        xmas = bool(re.search(r"christmas|xmas|festive|santa", f"{business.get('name')} {business.get('category') or ''}", re.I))
    facts = facts or {}
    e = html.escape
    name = business["name"]
    email = business.get("email") or ""
    phone = (business.get("phone") or facts.get("phone") or "").split(";")[0].strip()
    tel = re.sub(r"[^\d+]", "", phone)
    pretty = re.sub(r"^\+44\s?", "0", phone)
    addr = business.get("address") or ""
    parts = [p.strip() for p in addr.split(",") if p.strip()]
    town = business.get("town") or (parts[-2] if len(parts) >= 2 else (parts[-1] if parts else "your area"))
    k = kind(business.get("category"))
    _, label, tag, _ = TYPES[k]
    svc = "".join(
        f'<div class="c{" hi" if i == 1 else ""}"><h3>{e(t)}</h3><div class="big">{e(lbl)}</div><ul>'
        + "".join(f"<li>{e(x)}</li>" for x in bl)
        + f'</ul><a class="btn" href="tel:{tel}">{"Call us" if i != 2 else "Get in touch"}</a></div>'
        for i, (t, lbl, bl) in enumerate(SERVICES[k]))
    why_items = [("Local", f"Based in {town}", f"We know {town} and the people who live here."),
                 ("Easy", "Quick to reach", f"Call {pretty} or email us and we'll get back to you." if phone else "Email us and we'll get back to you."),
                 ("Honest", "No nonsense", "Clear answers and friendly service, every time.")]
    why = "".join(
        f'<div class="c{" hi" if i == 1 else ""}"><div class="q">✓</div><p class="t">{e(body)}</p>'
        f'<div class="who"><div class="av">{e(t[0])}</div><div><b>{e(t)}</b><small>{e(sub)}</small></div></div></div>'
        for i, (t, sub, body) in enumerate(why_items))
    contact = " or ".join(x for x in (f"call us on {pretty}" if phone else "", f"email {email}" if email else "") if x)
    faq = [("How do I get in touch?", (contact[:1].upper() + contact[1:] + ".") if contact else "Pop in and see us."),
           ("Where are you?", f"You'll find us at {addr}." if addr else "We're local; get in touch for directions."),
           ("What are your opening hours?", "Hours can change, so give us a quick call before you visit."),
           ("Can I get a quote or book?", "Yes. Just call or email with what you need and we'll get back to you."),
           ("Which areas do you cover?", f"We look after customers across {town} and the surrounding area.")]
    if xmas:
        faq.insert(2, ("Are you open over Christmas?", "Festive opening hours can change, so give us a quick call to check before you visit."))
    faq_html = "".join(f"<details><summary>{e(q)}<i></i></summary><p>{e(a)}</p></details>" for q, a in faq)
    ld = {"@context": "https://schema.org", "@type": "LocalBusiness", "name": name}
    ld.update({kk: v for kk, v in (("telephone", phone), ("email", email), ("address", addr)) if v})
    fld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    desc = (facts.get("description") or "").strip()
    rep = {"{{NAME}}": e(name), "{{LABEL}}": e(label), "{{TAG}}": e(tag), "{{TEL}}": tel, "{{PHONE}}": e(pretty or "us"),
           "{{ADDR}}": e(addr or "Give us a call for directions."), "{{EMAIL}}": e(email), "{{TOWN}}": e(town),
           "{{ACC}}": ACC.get(k, "#ffb800"),
           "{{IMG}}": img_base + next((v for pat, v in IMG if re.search(pat, f"{business.get('category') or ''} {name}", re.I)), TYPE_IMG.get(k, "shops")) + ".jpg",
           "{{SNOW}}": '<canvas class="snow" aria-hidden="true"></canvas>' if xmas else "",
           "{{XMAS}}": f'<div class="xmas">🎄 Merry Christmas from {e(name)}</div>' if xmas else "",
           "{{SNOWJS}}": SNOWJS if xmas else "",
           "{{MARQ}}": "".join(f"<span>{e(t)}</span>" for t, _, _ in SERVICES[k]) + f"<span>{e(town)}</span>" + ("<span>Merry Christmas</span>" if xmas else ""),
           "{{SCRIPT}}": " ".join(f"<span>{e(w)}</span>" for w in re.sub(r"\s*\(.*?\)|\b(Ltd\.?|Limited|LLP|PLC)\b", "", name, flags=re.I).split()),
           "{{MAP}}": "https://www.google.com/maps/search/?api=1&query=" + re.sub(r"\s+", "+", e(f"{name} {addr}")),
           "{{H1}}": " ".join(f"<span>{e(w)}</span>" for w in name.split()), "{{INITIAL}}": e(name.strip()[:1].upper()),
           "{{SERVICES}}": svc, "{{WHY}}": why, "{{FAQ}}": faq_html, "{{DESIGNER}}": e(designer),
           "{{ABOUT}}": e(desc) if 30 < len(desc) < 300 else f"{e(name)}: {e(tag)}",
           "{{LD}}": json.dumps(ld).replace("</", "<\\/"), "{{FLD}}": json.dumps(fld).replace("</", "<\\/")}
    out = MONO
    for kk, v in rep.items():
        out = out.replace(kk, v)
    if not tel:
        out = re.sub(r'href="tel:"', f'href="mailto:{e(email)}"', out)
        out = re.sub(r'Call\s*(&rarr;|→)', r'Email us \1', out)
    return out

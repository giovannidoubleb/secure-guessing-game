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

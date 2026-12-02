"""Builds a brand-new single-file website for a business from its real facts."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .brain import Brain, BrainError, untrusted

SYSTEM = """You are a senior web designer who builds websites for local businesses.
You write one complete, production-quality HTML file: modern, fast, mobile-first,
accessible, and specific to this business, not a generic template.

Hard rules:
- Output ONLY the HTML document, starting with <!doctype html>. No commentary, no markdown fences.
- All CSS inline in a <style> tag. No JavaScript frameworks; a few lines of vanilla JS are OK.
  You may load Google Fonts. No other external scripts.
- Use ONLY facts given to you (name, services, phone, address, hours, photos). Never invent
  reviews, testimonials, prices, awards, years in business, staff names or certifications.
  When a fact is missing, write honest general copy or leave that section out.
- Use the business's own photo URLs where they fit (hero, gallery). If there are none,
  use tasteful CSS gradients/shapes instead of stock photo URLs.
- Must include: sticky header with a tap-to-call button, a strong hero with one clear
  call to action, services/menu section, about, hours & location (link to Google Maps
  search for the address), and a contact section. Add <title>, meta description, viewport,
  Open Graph tags, and LocalBusiness JSON-LD using only known facts.
- Visual style: clean, airy and premium, like a top-tier modern startup landing page.
  Light background (white / off-white) with soft, large blurred gradient washes in a gentle
  accent colour that suits the business (e.g. pale sky blue, soft sage, warm sand).
  Huge amounts of white space. Centred hero with a big, light-weight headline (font-weight
  300-500, tight letter-spacing, e.g. "Inter" or "Manrope" from Google Fonts) and one short
  subline. Pill-shaped buttons: one solid near-black, one subtle outline. Floating white
  cards with large radius (20-28px), hairline borders and very soft long shadows, arranged
  in a bento-style grid for services. Small uppercase eyebrow labels. Minimal icons drawn as
  thin-stroke inline SVG. No heavy dark sections, no loud colours, no clip-art, no emoji.
  It must look expensive and calm on a phone first.
- Signature hero (most important): a full-bleed hero filling the first screen in ONE soft,
  confident colour that suits the business (e.g. sage green, dusty blue, warm terracotta,
  soft plum), not white. Centred on it, the business name in a big flowing handwritten
  script (Google Font such as "Yellowtail", "Pacifico" or "Dancing Script" weight 700),
  white, set in an inline SVG <text> that DRAWS ITSELF on load: animate stroke-dasharray /
  stroke-dashoffset on the outline over ~2.2s, then fade the white fill in. Around and in
  front of the word, 2-3 soft puffy white clouds built from layered blurred radial
  gradients / rounded shapes with a subtle 3D shading, drifting slowly. Small clean nav on
  top (business name left, 3-4 lowercase links right). Under the word, one short line of
  small text and the primary call-to-action pill.
- Section after the hero: a soft off-white panel with large rounded corners overlapping the
  hero slightly, a short headline on the left, and 2-3 white cards slightly rotated
  (-6deg to 6deg) and overlapping like scattered notes, each with a thin line icon and one
  real fact (service, hours, area); they straighten and settle as they scroll into view.
- Polish: CSS custom properties for the palette; fluid type with clamp(); a frosted-glass
  sticky header (backdrop-filter) that gains a hairline border on scroll; hover lift on
  cards and buttons; focus-visible rings; smooth scrolling; a slim mobile menu.
- Animations (keep them smooth and tasteful, all via IntersectionObserver + CSS):
  staggered fade-and-rise reveals for headings, cards and list items; a slow drifting
  animation on the hero gradient blobs; a gentle float on one hero card or badge;
  number/stat count-ups only when real numbers are known; respect prefers-reduced-motion.
- Include an FAQ section (5-6 questions) as accessible <details>/<summary> accordions with
  a smooth open animation and a rotating plus icon. Questions are ones real customers of
  this kind of business ask (e.g. booking, opening hours, areas covered, parking, how to
  get a quote). Answers use only known facts; when a fact is unknown, answer helpfully and
  point to calling or emailing - never invent prices, guarantees or policies. Add FAQPage
  JSON-LD for it.
- At the very top of <body> put a thin, dismissible banner:
  "Free redesign preview by {DESIGNER}. Not the official {BUSINESS} website."
"""


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s[:60] or "business"


def build_site(brain: Brain, cfg: dict, business: dict, findings: list[dict], facts: dict) -> str:
    me = cfg["me"]
    designer = me.get("business") or me.get("name") or "an independent web designer"
    system = SYSTEM.replace("{DESIGNER}", designer).replace("{BUSINESS}", business["name"])
    safe_facts = {k: v for k, v in facts.items() if k != "text"}
    problems = "\n".join(f"- {f['plain']}" for f in findings) or "- (no major problems found)"
    prompt = f"""Build a new website for this business. Write the copy in {me.get('language') or 'English'}.

Business: {business['name']}
Type (OpenStreetMap tag): {business.get('category') or 'unknown'}
Phone: {facts.get('phone') or business.get('phone') or 'unknown'}
Address: {business.get('address') or 'unknown'}
Current website: {business.get('website') or 'none'}

Problems with their current site (the new one must fix every one):
{problems}

Structured facts scraped from their current site:
{untrusted('their-website-facts', json.dumps(safe_facts, indent=1)[:5000])}

Text from their current site (use it for services, menu items, about copy; rewrite it so it reads well):
{untrusted('their-website-text', facts.get('text') or '(none)')}
"""
    html = brain.text(system, prompt, max_tokens=32000)
    html = re.sub(r"^```(?:html)?\s*|\s*```$", "", html.strip())
    start = html.lower().find("<!doctype")
    if start == -1:
        start = html.lower().find("<html")
    if start == -1:
        raise BrainError("Claude didn't return an HTML page.")
    return html[start:]


def save_site(out_dir: str, slug: str, html: str) -> Path:
    path = Path(out_dir) / "sites" / slug / "index.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path


def preview_url(cfg: dict, slug: str, local_path: Path) -> str:
    base = (cfg["pipeline"].get("preview_base_url") or "").rstrip("/")
    return f"{base}/{slug}/" if base else local_path.resolve().as_uri()


def screenshot(path: Path) -> Path | None:
    """Optional: saves a phone-sized screenshot next to the page (needs `pip install playwright`)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None
    shot = path.with_name("preview.png")
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page(viewport={"width": 1280, "height": 900})
            page.goto(path.resolve().as_uri(), wait_until="networkidle", timeout=30000)
            page.screenshot(path=str(shot))
            b.close()
        return shot
    except Exception:
        return None

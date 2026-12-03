# Siteflip

**A Claude agent that finds local businesses with bad websites, builds each one a new
site, emails the owner a link to it, and follows up until you've got a meeting.**

Made for web designers. Instead of a cold email saying "your site could be better",
the owner gets a link to *their* new site, already built with their real menu,
services, hours and phone number.

| Their current site | What Siteflip builds (desktop) | Phone |
|---|---|---|
| Comic Sans, tables, © 2014, no HTTPS, not mobile-friendly. Score **90/100** | <img src="docs/example-desktop.png" width="320"> | <img src="docs/example-phone.png" width="180"> |

The example site is in [`examples/tonys-pizzeria-redesign.html`](examples/tonys-pizzeria-redesign.html). Tony's is a made-up business.

## What it does

1. **Finds businesses** within X km of you, using OpenStreetMap. Free, no account needed.
2. **Scores every website** from 0 to 100, where 100 is the worst. It checks for no HTTPS
   ("Not Secure"), not mobile-friendly, an old © year, Flash, jQuery 1.x, table layouts,
   "under construction" pages, a Facebook page instead of a site, a site that's down,
   no tap-to-call and no booking. It also finds the business's email address on their site.
   This step doesn't use AI, so it costs nothing.
3. **Builds a new website** for the worst ones. Claude writes a complete one-page site using
   only real facts from their current site: no made-up reviews or prices. A small banner
   says it's a free preview by you and not their official site.
4. **Writes the cold email** around one or two real problems it found, with the preview
   link on its own line.
5. **You approve** each email (`siteflip review`), then it sends from your own mailbox,
   inside a daily limit.
6. **Handles replies.** It reads your inbox, sorts each reply (interested, question, booked,
   not interested, unsubscribe, auto-reply) and drafts an answer with your booking link.
   Anyone who opts out is never emailed again.
7. **Follows up** on day 3 and day 7, and stops as soon as someone replies.

Businesses with no website, or with no email address found, show up in the report with
their phone number, so you can call them instead.

## Setup (about 10 minutes)

```bash
cd siteflip
python3 -m venv .venv && source .venv/bin/activate
pip install -e .            # add [api] to use an Anthropic API key instead of your Claude plan
siteflip init               # creates siteflip.yaml and .env
```

1. Open `siteflip.yaml` and add your name, business, email, **physical address**
   (anti-spam law requires it), booking link (Calendly or Cal.com), your location and radius.
2. Open `.env` and add your mailbox password. For Gmail or Google Workspace, use an
   [App Password](https://myaccount.google.com/apppasswords), not your normal password.
3. Claude:
   - **On your Claude Pro/Max plan (no API bill):** install Claude Code and run `claude login`. Siteflip
     runs `claude` with every tool turned off, because it feeds Claude text from strangers' websites and emails.
   - **Or with an API key:** put `ANTHROPIC_API_KEY=...` in `.env`.

## Use it

**Easiest: the app.** Run `siteflip app` and your browser opens. Type how many websites you
want and what the email should say, press Start, and watch it find businesses, check their
sites, build new ones, write the emails and (if you tick "Send") send them. At the end you get
a call list with phone numbers. Sites come from a free template unless you tick "Use AI".


```bash
# Try it on one business first: audit, build the new site, draft the email
siteflip try https://some-local-business.com --name "Joe's Plumbing"

# The full run
siteflip run                # discover, audit, build top 5, check replies, follow-ups, send approved
siteflip review             # approve / edit / reject drafts
siteflip run --loop         # keep going every 30 minutes
```

Open `out/report.html` to see every business ranked from worst site to best, with what's
wrong, a link to the new site, and its status.

Each step can also run on its own: `discover`, `audit`, `build -n 10`, `review`, `send`,
`inbox`, `followups`, `report`, and `mark <id> meeting|closed|skipped`.

### Hosting the previews

New sites are saved to `out/sites/<business>/index.html`. Upload the `out/sites` folder
anywhere static, for example [Netlify Drop](https://app.netlify.com/drop) (drag and drop),
GitHub Pages or Cloudflare Pages. Then set `pipeline.preview_base_url` (e.g.
`https://previews.yourstudio.com`) so emails link to `<preview_base_url>/<business>/`.
If it isn't set, the email shows a placeholder for you to fill in during review.

Want phone screenshots of each new site, to attach or post? Run `pip install playwright && playwright install chromium`.
A `preview.png` is then saved next to each site.

## Good practice

**In the UK?** Start from [`siteflip.dartford.yaml`](siteflip.dartford.yaml) (miles, British English,
skips sole-trader webmail) and follow [docs/mail-setup.md](docs/mail-setup.md) for the mailbox and PECR rules.

- Use a **separate sending domain** (e.g. `yourstudio-mail.com`) and warm the mailbox up
  before sending cold email. Start with `daily_limit: 10-20`.
- Leave `require_approval: true` until you trust the drafts. Replies to real people
  always wait for you, even when it's off.
- Every email includes your address and a "reply no thanks" line, plus a
  `List-Unsubscribe` header. Opt-outs are suppressed permanently.
- Check your local rules (CAN-SPAM in the US; stricter in the EU, UK and Canada).

## How it's built

```
siteflip/
  discover.py   OpenStreetMap (Nominatim + Overpass) business search
  audit.py      website scoring + fact extraction (requests + BeautifulSoup)
  builder.py    Claude builds the new single-file site
  writer.py     Claude writes the first email, follow-ups, reply answers
  brain.py      Claude via the `claude` CLI (your plan) or the Anthropic SDK
  mailer.py     SMTP send, IMAP replies
  pipeline.py   the steps
  db.py         SQLite (data/siteflip.db)
  report.py     out/report.html
```

Tests: `python tests/test_flow.py` (send, threading, follow-up timing, replies, opt-outs, daily limit; no network).

Inspired by [sellbird](https://github.com/ethanplusai/sellbird). Siteflip is a separate, much smaller tool focused on web designers.

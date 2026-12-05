# Siteflip sales playbook

## Offer (default, change in one place here)
- **Website: £249 one-off, nothing to pay until they're happy and it's live.** Or 3 monthly payments of £89.
- **Hosting & care: £15/month, optional, cancel any time.** Covers hosting, small text/photo changes, keeping it working.
- Floor if they push on price: £149 one-off with hosting, or £99 if they host it themselves. Never go lower without the owner's OK.
- What they get: the preview they saw, with their real photos, hours, prices and logo; mobile friendly; call/map/email buttons; a contact form; Google Business Profile link; basic SEO; their own domain connected (domain cost ~£10/yr paid by them, or we buy it and add it to the invoice at cost).
- Turnaround: 2–3 working days after they send photos/details.

## Rules
- Never claim fake reviews, awards, customers, stats or "official" status.
- Only state website problems that were actually observed.
- Honour "no thanks"/unsubscribe immediately: add to `ops/contacted.txt` as `optout`.
- Cold email only incorporated companies (Ltd/LLP/PLC) unless they contacted us first (PECR). Sole traders/partnerships: phone only.
- Skip `btconnect.com` addresses (BT blocks our cold emails) and any domain with no MX record.
- Max 50 new cold emails/day from the Gmail account. Pause if bounces > 5% of a batch.
- One follow-up max, 4+ days after the first email.
- Every cold email opens with "I'm Giovanni Bolla Bolla, an independent web designer." and signs off "Thanks" then "Giovanni Bolla Bolla". Trade under own name only (no separate trading name), so no postal address is legally needed.

## Reply templates (keep the footer and "Thanks" sign-off)
**Interested / "how much?"**
> Great to hear. It's £249 one-off, and you don't pay anything until you're happy with it and it's live. If you'd like, I can also host and look after it for £15 a month, but that's optional. To finish it I just need: your logo (if you have one), a few photos, opening hours and anything you'd like changed. What's the best number and time for a quick 5-minute call?

**"Too expensive" / budget**
> Totally understand. I can do it for £149 one-off including the first year of hosting, or spread it over 3 months. What sort of budget did you have in mind?

**"We use Facebook / don't need one"**
> Makes sense, lots of my clients started that way. The site doesn't replace Facebook; it just means people who Google you see your hours, number and a map straight away, without needing an account. Happy to leave it there if it's not for you.

**"Who are you / is this a scam?"**
> Fair question. I'm Giovanni Bolla Bolla, an independent web designer working under my own name. There's nothing to pay upfront; you only pay once the site is live and you're happy with it, by bank transfer or card on an invoice.

**"Already have someone / a site"**
> No problem at all, thanks for letting me know. I won't email again.

**"Send me more info"**
> Of course. In short: £249 one-off, pay only when it's live, optional £15/month hosting. Changes are included until you're happy. Here's your preview again: [LINK]. Want me to make it live with your own photos?

**Not interested / no thanks** → no reply, mark `optout`.

## Delivery checklist (after "yes")
1. Collect: logo, 3–8 photos, hours, services/prices, preferred domain.
2. Rebuild with `siteflip` template using their details; remove the preview banner; add contact form.
3. Deploy to free hosting (GitHub Pages / Cloudflare Pages) and connect their domain.
4. Send live link + invoice (pay on delivery). Log revenue in `ops/ledger.json`.
5. Ask for a Google review / referral.

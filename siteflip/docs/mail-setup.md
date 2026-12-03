# Setting up email for Siteflip (UK)

About 30 minutes of setup, then 2–3 weeks of warm-up before your first real send.

## Don't run your own mail server

Running your own server sounds cheaper, but in practice it doesn't work:
- **Blocked port:** home broadband providers (BT, Sky, Virgin) block port 25.
- **Spam filters:** Gmail and Outlook send mail from home or new server IPs straight to spam.

Use a hosted mailbox instead. It costs a few pounds a month, and Siteflip sends through it
like a normal email app would.

## 1. Buy a separate sending domain (~£10/year)

Cold email can hurt a domain's reputation, so keep your main one safe.
If your site is `giostudio.co.uk`, buy something like `giostudio-mail.co.uk` or
`trygiostudio.co.uk` (Namecheap, Cloudflare, 123-reg…). Point it at your main website
with a redirect.

## 2. Create the mailbox on that domain

| Option | Cost | SMTP / IMAP |
|---|---|---|
| **Google Workspace** Business Starter (recommended) | ~£7/month | `smtp.gmail.com:587` / `imap.gmail.com:993` |
| **Zoho Mail** Mail Lite | ~£1/month | `smtp.zoho.eu:587` / `imap.zoho.eu:993` |

Create one mailbox, e.g. `gio@giostudio-mail.co.uk`. Use your real name, add a profile photo,
and set up an email signature.

## 3. Add the three DNS records (at your domain registrar)

These records prove the email really comes from you. Without them, your mail goes to spam.

| Type | Name | Value |
|---|---|---|
| TXT | `@` | `v=spf1 include:_spf.google.com ~all` (Zoho: `include:zoho.eu`) |
| TXT | `google._domainkey` | **DKIM:** in Google Admin → Apps → Google Workspace → Gmail → *Authenticate email* → Generate. Paste the value, then click *Start authentication* (Zoho: Mail Admin → Domains → DKIM) |
| TXT | `_dmarc` | `v=DMARC1; p=none; rua=mailto:you@your-sending-domain.co.uk` |

## 4. Make an app password

Google: turn on 2-Step Verification, then go to
[myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords) and create one called "Siteflip".
Zoho: My Account → Security → App Passwords.

Put it in `.env` and **never** share it, not even with me in chat:
```
SITEFLIP_SMTP_PASSWORD=abcd efgh ijkl mnop
```

## 5. Warm the mailbox up (2–3 weeks)

A brand-new mailbox that suddenly sends 50 cold emails gets flagged as spam.
- Use it normally for a couple of weeks: email friends and clients, and sign up for newsletters.
- Or use a warm-up service (TrulyInbox, Lemwarm, Instantly…).
- Then start with `daily_limit: 10` and raise it by about 5 a week, up to 30.

## 6. Test it

Send an email to the address shown on [mail-tester.com](https://www.mail-tester.com) and aim for **9/10 or higher**.
Then run `siteflip send` with one approved test email addressed to yourself.

## UK rules (PECR + UK GDPR). This is a summary, not legal advice

- **Limited companies, LLPs and public bodies:** you may cold email them, as long as you say who you are,
  give a postal address, and offer an easy opt-out. Siteflip adds all three.
- **Sole traders and partnerships:** these count as *individuals*, so you need their prior consent.
  This is why `skip_free_webmail: true` skips gmail, hotmail, btinternet and similar addresses.
  For those businesses, call them using the phone number in the report.
- **When you're not sure** (e.g. "Dave's Plumbing" on its own domain), look the business up on
  [Companies House](https://find-and-update.company-information.service.gov.uk/).
  If it isn't a Ltd company, press **r** (reject) in `siteflip review` and phone them instead.
- Honour opt-outs straight away. Siteflip does this automatically.
- See the ICO's guidance on [electronic mail marketing](https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guide-to-pecr/electronic-and-telephone-marketing/electronic-mail-marketing/).

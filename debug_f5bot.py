"""
Diagnostic: shows what the bot sees in your Gmail.
Run from the project folder:  .\\venv\\Scripts\\python debug_f5bot.py
Safe to run while the bot is running; it only reads, never marks emails as read.
"""

import datetime
import email
import imaplib
import os
import re

from bs4 import BeautifulSoup

from leadwatcher.config import load_config
from leadwatcher.scoring import score_post
from leadwatcher.sources.f5bot import _email_html, parse_html

cfg = load_config()
src = cfg["sources"]["f5bot_email"]
days = int(src.get("lookback_days", 2))
since = (datetime.date.today() - datetime.timedelta(days=days)).strftime("%d-%b-%Y")
sender = src.get("sender_contains", "f5bot")

print(f"1) Logging in to Gmail as {os.environ.get('GMAIL_ADDRESS')!r} ...")
imap = imaplib.IMAP4_SSL(src.get("imap_host", "imap.gmail.com"))
imap.login(os.environ["GMAIL_ADDRESS"], os.environ["GMAIL_APP_PASSWORD"])
print("   OK, login worked.")

imap.select(src.get("folder", "INBOX"), readonly=True)
_, all_data = imap.search(None, "SINCE", since)
_, data = imap.search(None, "FROM", f'"{sender}"', "SINCE", since)
ids = data[0].split()
print(f"2) Emails in inbox since {since}: {len(all_data[0].split())}")
print(f"   Of those, from '{sender}': {len(ids)}")

if not ids:
    print("\n   -> No F5Bot emails in the last", days, "days. Either F5Bot hasn't")
    print("      sent anything yet, or its sender address doesn't contain")
    print(f"      '{sender}'. Senders of your latest emails:")
    for num in all_data[0].split()[-5:]:
        _, hdr = imap.fetch(num, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
        print("     ", hdr[0][1].decode(errors="replace").strip().replace("\r\n", " | "))
    imap.logout()
    raise SystemExit

_, msg_data = imap.fetch(ids[-1], "(BODY.PEEK[])")
msg = email.message_from_bytes(msg_data[0][1])
print(f"3) Latest F5Bot email: From={msg['From']!r}  Subject={msg['Subject']!r}")

html = _email_html(msg)
print(f"   Has HTML part: {bool(html)}")
if html:
    links = [a["href"] for a in BeautifulSoup(html, "html.parser").find_all("a", href=True)]
    print(f"   Links in the email ({len(links)} total, first 10):")
    for href in links[:10]:
        print("     ", re.sub(r"(token|key|sig)=[^&]+", r"\1=...", href)[:150])

    posts = parse_html(html)
    print(f"4) Posts the parser extracted: {len(posts)}")
    for p in posts[:5]:
        score, matched = score_post(p, cfg)
        print(f"   - score {score:>3}  {p.url}")
        print(f"     title: {p.title[:90]!r}")
        print(f"     matched: {matched}")
    if not posts:
        print("   -> The email has links but none were recognised as Reddit posts.")
        print("      Paste this output to Claude so the parser can be fixed.")

imap.logout()

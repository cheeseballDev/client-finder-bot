"""Reddit leads via F5Bot alert emails in Gmail (IMAP).

Emails are read with BODY.PEEK so they are NOT marked as read. Instead we
re-read the last few days every time and let the `seen` table skip posts
already handled. A power cut can therefore never lose a lead.
"""

import datetime
import email
import imaplib
import os

from bs4 import BeautifulSoup

from ..models import Post


def _email_html(msg):
    for part in msg.walk():
        if part.get_content_type() == "text/html":
            return part.get_payload(decode=True).decode(
                part.get_content_charset() or "utf-8", errors="replace"
            )
    return ""


def parse_html(html):
    """Grab every reddit.com/r/... link plus the text of its block.
    If F5Bot changes its email layout, adjust here."""
    soup = BeautifulSoup(html, "html.parser")
    posts = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "reddit.com/r/" not in href:
            continue
        title = a.get_text(" ", strip=True)
        block = a.find_parent(["p", "div", "td", "li"]) or a.parent
        snippet = block.get_text(" ", strip=True) if block else ""
        url = href.split("?")[0]
        posts.append(Post("reddit", url, title, snippet[:600], url))
    return posts


def fetch(cfg):
    src = cfg["sources"]["f5bot_email"]
    days = int(src.get("lookback_days", 2))
    since = (datetime.date.today() - datetime.timedelta(days=days)).strftime("%d-%b-%Y")

    imap = imaplib.IMAP4_SSL(src.get("imap_host", "imap.gmail.com"))
    try:
        imap.login(os.environ["GMAIL_ADDRESS"], os.environ["GMAIL_APP_PASSWORD"])
        imap.select(src.get("folder", "INBOX"), readonly=True)
        sender = src.get("sender_contains", "f5bot")
        _, data = imap.search(None, "FROM", f'"{sender}"', "SINCE", since)

        posts = []
        for num in data[0].split():
            _, msg_data = imap.fetch(num, "(BODY.PEEK[])")
            msg = email.message_from_bytes(msg_data[0][1])
            html = _email_html(msg)
            if html:
                posts.extend(parse_html(html))
        return posts
    finally:
        try:
            imap.logout()
        except Exception:
            pass

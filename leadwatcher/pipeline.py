"""The bot's flow:

    fetch_all()  ->  triage()  ->  [bot posts to Discord]  ->  db.record()
"""

from .scoring import classify_with_ai, score_post
from .models import Lead
from .sources import SOURCES


def fetch_all(cfg):
    """Fetch from every enabled source. Blocking network calls, so the
    Discord bot runs this in a thread."""
    posts = []
    for name, fetch in SOURCES.items():
        if not (cfg["sources"].get(name) or {}).get("enabled"):
            continue
        try:
            posts += fetch(cfg)
        except Exception as e:
            print(f"[{name}] error: {e}")
    return posts


def triage(posts, cfg, db):
    """Return the new posts worth alerting about.

    Posts that score too low are recorded as seen right away. Leads are NOT
    recorded here: the caller records them after the alert is sent, so a
    crash in between means a repeat alert, never a lost one.
    """
    min_score = cfg.get("min_score", 3)
    leads, batch_seen = [], set()

    for p in posts:
        if p.uid in batch_seen or db.already_seen(p.uid):
            continue
        batch_seen.add(p.uid)   # same post can appear in two F5Bot emails

        score, matched = score_post(p, cfg)
        if score >= min_score and classify_with_ai(p):
            leads.append(Lead(p, score, matched))
        else:
            db.record(p, score)
    return leads

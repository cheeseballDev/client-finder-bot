"""Threads leads via the official keyword_search API.
Needs THREADS_ACCESS_TOKEN and Meta's approval of threads_keyword_search
(before approval, it only searches your own posts)."""

import os
import time

import requests

from ..models import Post

URL = "https://graph.threads.net/v1.0/keyword_search"


def fetch(cfg):
    token = os.environ.get("THREADS_ACCESS_TOKEN")
    if not token:
        print("[threads] no THREADS_ACCESS_TOKEN set, skipping")
        return []

    posts = []
    for q in cfg["sources"]["threads"].get("queries") or []:
        r = requests.get(
            URL,
            params={
                "q": q,
                "search_type": "RECENT",
                "fields": "id,text,permalink,timestamp,username",
                "access_token": token,
            },
            timeout=20,
        )
        if r.status_code != 200:
            print(f"[threads] {q!r} -> HTTP {r.status_code}: {r.text[:200]}")
            continue
        for item in r.json().get("data", []):
            url = item.get("permalink", "")
            posts.append(
                Post(
                    source="threads",
                    uid=url or item["id"],
                    title="",
                    text=item.get("text", ""),
                    url=url,
                    author=item.get("username", ""),
                )
            )
        time.sleep(1)   # be gentle with rate limits
    return posts

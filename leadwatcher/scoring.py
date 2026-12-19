"""Decides whether a post looks like someone wanting to hire a developer."""

import re

from .config import TIERS, get_weights


def normalize(s):
    return re.sub(r"\s+", " ", s.lower()).strip()


def score_post(post, cfg):
    """Weighted keyword score. Returns (score, matched_terms).
    Points per tier come from `weights:` in config.yaml."""
    text = normalize(f"{post.title} {post.text}")
    weights = get_weights(cfg)
    keywords = cfg.get("keywords", {})
    score, matched = 0, []

    for tier in TIERS:
        for term in keywords.get(tier) or []:
            if normalize(term) in text:
                score += weights[tier]
                matched.append(f"-{term}" if weights[tier] < 0 else term)

    return score, matched


def classify_with_ai(post):
    """Phase 2 hook: ask an LLM "Is this person looking to HIRE someone to
    build software? yes/no". Keyword scoring alone is the v1 baseline."""
    return True

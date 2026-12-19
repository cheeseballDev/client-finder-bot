"""Shared data types."""

from dataclasses import dataclass


@dataclass
class Post:
    source: str      # "reddit" or "threads"
    uid: str         # unique id used for dedupe (usually the URL)
    title: str
    text: str
    url: str
    author: str = ""


@dataclass
class Lead:
    """A post that passed scoring and is waiting to be sent."""
    post: Post
    score: int
    matched: list

"""Lead sources. Each module exposes fetch(cfg) -> list[Post]."""

from . import f5bot, threads

# name in config.yaml -> fetch function
SOURCES = {
    "f5bot_email": f5bot.fetch,
    "threads": threads.fetch,
}

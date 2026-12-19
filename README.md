# Lead Watcher

Alerts you when someone posts that they need an app, website or system built.

## Folder structure

```
lead-watcher/
├── bot.py                 # Discord bot: run this (always on)
├── config.yaml            # keywords, weights, threshold, sources
├── .env                   # your secrets (copy from .env.example)
├── requirements.txt
└── leadwatcher/           # the bot's building blocks
    ├── config.py          # paths, .env, load/save config.yaml
    ├── models.py          # Post, Lead data types
    ├── storage.py         # SQLite (one connection, WAL, atomic records)
    ├── scoring.py         # keyword scoring
    ├── pipeline.py        # fetch_all() -> triage()
    └── sources/
        ├── f5bot.py       # Reddit via F5Bot emails (Gmail IMAP)
        └── threads.py     # Threads keyword_search API
```

## Setup (Windows)

```powershell
python -m venv venv
venv\Scripts\pip install -r requirements.txt
copy .env.example .env
notepad .env
venv\Scripts\python bot.py
```

## Adding a new source

1. Create `leadwatcher/sources/yoursource.py` with a `fetch(cfg)` that returns a list of `Post`.
2. Register it in `leadwatcher/sources/__init__.py`.
3. Add a `yoursource:` block with `enabled: true` under `sources:` in `config.yaml`.

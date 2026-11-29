#!/usr/bin/env python3
"""Spejl danske RSS-feeds til en Mastodon-server.

Brug:
    python mirror.py            # rigtig kørsel (kræver MASTODON_BASE_URL + tokens)
    python mirror.py --dry-run  # printer i stedet for at poste, rører ikke state.json
"""
from __future__ import annotations

import argparse
import calendar
import hashlib
import html
import json
import os
import re
import sys
import time
from pathlib import Path

import feedparser
import requests
import yaml

ROOT = Path(__file__).resolve().parent
FEEDS_FILE = ROOT / "feeds.yaml"
STATE_FILE = ROOT / "state.json"

FETCH_TIMEOUT = 20          # sekunder pr. feed
POST_TIMEOUT = 20           # sekunder pr. opslag
MAX_POSTS_PER_SOURCE = 5    # pr. kørsel
SUMMARY_MAX = 200           # tegn
STATUS_MAX = 500            # tegn
SEEN_KEEP = 1000            # hvor mange ID'er vi husker pr. kilde
USER_AGENT = "dk-verified-feed/0.1 (+demo; RSS mirror)"


# ---------- hjælpefunktioner ----------

def log(msg: str) -> None:
    print(msg, flush=True)


def warn(msg: str) -> None:
    # "::warning::" bliver til en annotation i GitHub Actions, og er bare tekst lokalt.
    print(f"::warning::{msg}", flush=True)


def clean_text(raw: str) -> str:
    """Fjern HTML, afkod entities og saml whitespace."""
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    if " " in cut[limit // 2:]:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(" ,.;:-") + "…"


def item_id(entry) -> str | None:
    return entry.get("id") or entry.get("guid") or entry.get("link")


def item_time(entry) -> float | None:
    for key in ("published_parsed", "updated_parsed"):
        t = entry.get(key)
        if t:
            return calendar.timegm(t)
    return None


def format_status(source: dict, entry, prefixed: bool) -> str:
    title = clean_text(entry.get("title", "")) or "(uden titel)"
    summary = clean_text(entry.get("summary", ""))
    link = entry.get("link", "")
    if summary.lower().startswith(title.lower()):
        summary = summary[len(title):].lstrip(" .:-–")
    summary = truncate(summary, SUMMARY_MAX)

    prefix = f"[{source['name']}] " if prefixed else ""

    def build(t: str, s: str) -> str:
        parts = [prefix + t]
        if s:
            parts.append(s)
        if link:
            parts.append(link)
        return "\n\n".join(parts)

    status = build(title, summary)
    if len(status) > STATUS_MAX:  # skær først i resuméet, så i titlen
        room = STATUS_MAX - len(build(title, ""))
        status = build(title, truncate(summary, room - 2) if room > 20 else "")
    if len(status) > STATUS_MAX:
        room = STATUS_MAX - len(build("", ""))
        status = build(truncate(title, room), "")
    return status


# ---------- state ----------

def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            warn("state.json er ugyldig - starter forfra (alle feeds behandles som første kørsel)")
    return {}


def save_state(state: dict) -> None:
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(STATE_FILE)


def remember(state: dict, name: str, ids: list[str]) -> None:
    seen = state.setdefault(name, [])
    for i in ids:
        if i not in seen:
            seen.append(i)
    del seen[:-SEEN_KEEP]


# ---------- netværk ----------

def fetch_feed(url: str):
    r = requests.get(url, timeout=FETCH_TIMEOUT, headers={"User-Agent": USER_AGENT})
    r.raise_for_status()
    feed = feedparser.parse(r.content)
    if not feed.entries:
        raise ValueError(f"ingen elementer i feedet (bozo={feed.get('bozo_exception', '-')})")
    return feed


def post_status(base_url: str, token: str, text: str, idem_key: str) -> str:
    r = requests.post(
        f"{base_url}/api/v1/statuses",
        headers={"Authorization": f"Bearer {token}", "Idempotency-Key": idem_key},
        # MASTODON_VISIBILITY=unlisted er god skik på en delt server (ikke på din egen).
        data={"status": text, "visibility": os.environ.get("MASTODON_VISIBILITY", "public"), "language": "da"},
        timeout=POST_TIMEOUT,
    )
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
    return r.json().get("url", "")


# ---------- hovedløkke ----------

def process_source(source: dict, cfg: dict, state: dict, base_url: str, dry_run: bool) -> bool:
    name = source["name"]
    token_env = source.get("mastodon_token_env")
    own_token = os.environ.get(token_env, "").strip() if token_env else ""
    default_token = os.environ.get(cfg.get("default_token_env", "MASTODON_TOKEN_DEFAULT"), "").strip()
    token = own_token or default_token
    prefixed = not own_token

    feed = fetch_feed(source["rss_url"])
    entries = [e for e in feed.entries if item_id(e)]

    # Første kørsel for denne kilde: markér alt som set, post intet.
    if name not in state:
        ids = [item_id(e) for e in entries]
        if dry_run:
            log(f"  første kørsel: ville markere {len(ids)} eksisterende elementer som set (poster intet)")
            newest = max(entries, key=lambda e: item_time(e) or 0)
            log("  eksempel på format (nyeste element):")
            log(indent(format_status(source, newest, prefixed)))
        else:
            remember(state, name, ids)
            save_state(state)
            log(f"  første kørsel: markerede {len(ids)} elementer som set")
        return True

    seen = set(state[name])
    new = [e for e in entries if item_id(e) not in seen]
    # Ældste først. Elementer uden dato beholder feedets rækkefølge (typisk nyeste først -> vendes).
    new.reverse()
    new.sort(key=lambda e: item_time(e) or 0)
    if not new:
        log("  intet nyt")
        return True
    if len(new) > MAX_POSTS_PER_SOURCE:
        log(f"  {len(new)} nye - poster de {MAX_POSTS_PER_SOURCE} ældste, resten tages næste gang")
    batch = new[:MAX_POSTS_PER_SOURCE]

    if not dry_run and not token:
        raise RuntimeError("intet token: hverken kildens eget eller standardtokenet er sat")

    account = "egen konto" if own_token else "standardkonto"
    for e in batch:
        text = format_status(source, e, prefixed)
        iid = item_id(e)
        if dry_run:
            log(f"  [DRY-RUN -> {account}, {len(text)} tegn]")
            log(indent(text))
            continue
        key = hashlib.sha256(f"{name}|{iid}".encode()).hexdigest()
        url = post_status(base_url, token, text, key)
        remember(state, name, [iid])
        save_state(state)  # gem efter hvert opslag, så et nedbrud ikke giver dobbeltposter
        log(f"  postet ({account}): {url}")
        time.sleep(1)
    return True


def indent(text: str) -> str:
    return "\n".join("    | " + line for line in text.splitlines())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print opslag i stedet for at poste; state.json ændres ikke")
    args = ap.parse_args()

    cfg = yaml.safe_load(FEEDS_FILE.read_text(encoding="utf-8"))
    base_url = os.environ.get("MASTODON_BASE_URL", "").strip().rstrip("/")
    if not args.dry_run and not base_url:
        log("FEJL: MASTODON_BASE_URL er ikke sat (fx https://feed.eksempel.dk)")
        return 2

    state = load_state()
    failures = 0
    sources = cfg.get("sources", [])
    for source in sources:
        log(f"== {source['name']}")
        try:
            process_source(source, cfg, state, base_url, args.dry_run)
        except Exception as exc:  # én fejlende kilde må ikke stoppe de andre
            failures += 1
            warn(f"{source['name']}: {type(exc).__name__}: {exc}")

    log(f"Færdig. {len(sources) - failures}/{len(sources)} kilder OK.")
    # Fejl kun jobbet hvis ALLE kilder fejlede (fx netværk nede eller forkert token overalt).
    return 1 if sources and failures == len(sources) else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Mærk spejlkontoene tydeligt som uofficielle (bio, bot-flag, profilfelt "Source").

Køres manuelt én gang (og igen hvis du tilføjer en kilde med egen konto):
    MASTODON_BASE_URL=https://... MASTODON_TOKEN_DEFAULT=... python setup_accounts.py
    python setup_accounts.py --dry-run   # viser hvad der ville blive sat

Tokenet skal have scope write:accounts (ud over write:statuses).
"""
from __future__ import annotations

import argparse
import os
import sys

import requests
import yaml

from mirror import FEEDS_FILE

BIO = "Unofficial demo. Automatic mirror of {source}. Not affiliated."


def update(base_url: str, token: str, profile: dict) -> str:
    data = {
        "display_name": profile["display_name"][:30],
        "note": profile["note"],
        "bot": "true",
        "fields_attributes[0][name]": "Source",
        "fields_attributes[0][value]": profile["source"][:255],
    }
    r = requests.patch(
        f"{base_url}/api/v1/accounts/update_credentials",
        headers={"Authorization": f"Bearer {token}"},
        data=data,
        timeout=20,
    )
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
    return "@" + r.json().get("acct", "?")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cfg = yaml.safe_load(FEEDS_FILE.read_text(encoding="utf-8"))
    base_url = os.environ.get("MASTODON_BASE_URL", "").strip().rstrip("/")
    if not args.dry_run and not base_url:
        print("FEJL: MASTODON_BASE_URL er ikke sat")
        return 2

    jobs = []  # (token_env, profile)
    sources = cfg.get("sources", [])
    jobs.append((cfg.get("default_token_env", "MASTODON_TOKEN_DEFAULT"), {
        "display_name": cfg.get("default_display_name", "Danske kilder (uofficielt spejl)"),
        "note": BIO.format(source="Danish public sources (" + ", ".join(s["name"] for s in sources) + ")")[:500],
        "source": ", ".join(dict.fromkeys(s["domain"] for s in sources)),
    }))
    for s in sources:
        if s.get("mastodon_token_env"):
            jobs.append((s["mastodon_token_env"], {
                "display_name": s.get("display_name") or f"{s['name']} (spejl)",
                "note": BIO.format(source=s["name"]),
                "source": s["domain"],
            }))

    errors = 0
    for env, profile in jobs:
        token = os.environ.get(env, "").strip()
        if args.dry_run:
            print(f"{env} ({'sat' if token else 'ikke sat'}): {profile}")
            continue
        if not token:
            print(f"springer over: {env} er ikke sat")
            continue
        try:
            print(f"opdateret {update(base_url, token, profile)} ({env})")
        except Exception as exc:
            errors += 1
            print(f"FEJL for {env}: {exc}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

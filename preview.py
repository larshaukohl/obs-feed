#!/usr/bin/env python3
"""Lokal forhåndsvisning: henter feeds og skriver preview.html med opslagene,
præcis som mirror.py ville formatere dem. Poster intet og rører ikke state.json.

    python preview.py && open preview.html
"""
from __future__ import annotations

import html
import time

import yaml

from mirror import FEEDS_FILE, ROOT, fetch_feed, format_status, item_id, item_time

PER_SOURCE = 6


def main() -> None:
    cfg = yaml.safe_load(FEEDS_FILE.read_text(encoding="utf-8"))
    posts = []
    for s in cfg["sources"]:
        try:
            feed = fetch_feed(s["rss_url"])
        except Exception as exc:
            print(f"springer over {s['name']}: {exc}")
            continue
        entries = sorted((e for e in feed.entries if item_id(e)), key=lambda e: item_time(e) or 0)[-PER_SOURCE:]
        for e in entries:
            posts.append((item_time(e) or 0, s, format_status(s, e, prefixed=False)))
    posts.sort(key=lambda p: p[0], reverse=True)

    cards = []
    for ts, s, text in posts:
        body = html.escape(text)
        # gør det sidste link klikbart
        for line in text.splitlines():
            if line.startswith("http"):
                esc = html.escape(line)
                body = body.replace(esc, f'<a href="{esc}" target="_blank" rel="noopener">{esc}</a>')
        name = s.get("display_name") or s["name"]
        initials = "".join(w[0] for w in s["name"].split()[:2]).upper()
        when = time.strftime("%d.%m %H:%M", time.localtime(ts)) if ts else ""
        cards.append(f"""
<article>
  <div class="av">{html.escape(initials)}</div>
  <div class="c">
    <div class="h"><b>{html.escape(name)}</b> <span class="bot">BOT</span>
      <span class="m">{html.escape(s['domain'])} · {when}</span></div>
    <div class="t">{body}</div>
  </div>
</article>""")

    page = f"""<!doctype html><html lang="da"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>OBS – forhåndsvisning</title>
<style>
:root{{--bg:#f7f6f2;--fg:#1c1c1a;--mu:#6b6a63;--card:#fff;--line:#e3e1d9;--ac:#b3261e}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151514;--fg:#ecebe6;--mu:#a5a39b;--card:#1f1f1d;--line:#33332f;--ac:#ff6b5f}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,sans-serif}}
main{{max-width:600px;margin:0 auto;padding:24px 16px}}
.note{{font-size:13px;color:var(--mu);border:1px dashed var(--line);border-radius:10px;padding:10px 12px;margin-bottom:16px}}
article{{display:flex;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin-bottom:10px}}
.av{{flex:0 0 44px;height:44px;border-radius:10px;background:var(--line);display:grid;place-items:center;font-weight:700;color:var(--mu)}}
.c{{min-width:0}} .h{{margin-bottom:4px}} .m{{color:var(--mu);font-size:13px}}
.bot{{font-size:10px;border:1px solid var(--mu);color:var(--mu);border-radius:4px;padding:0 4px;margin-right:4px}}
.t{{white-space:pre-wrap;overflow-wrap:anywhere}} a{{color:var(--ac)}}
</style></head><body><main>
<h1 style="font-size:22px;margin:0 0 12px">OBS</h1>
<div class="note">Lokal forhåndsvisning genereret {time.strftime('%d.%m.%Y %H:%M')} fra de rigtige feeds.
Opslagene vises som fra kildernes egne spejlkonti. Uofficiel demo – ikke tilknyttet afsenderne.</div>
{''.join(cards)}
</main></body></html>"""
    out = ROOT / "preview.html"
    out.write_text(page, encoding="utf-8")
    print(f"skrev {out} ({len(posts)} opslag)")


if __name__ == "__main__":
    main()

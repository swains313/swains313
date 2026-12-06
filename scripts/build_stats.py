#!/usr/bin/env python3
"""Build the purple-themed GitHub stats SVGs for the profile README.

Uses only public data (the contributions calendar page and the REST API),
so it runs locally without a token. In GitHub Actions, GITHUB_TOKEN is sent
to the API for a higher rate limit.

Usage: python3 scripts/build_stats.py [username] [output_dir]
"""
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.request

USER = sys.argv[1] if len(sys.argv) > 1 else "swains313"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "..", "assets", "generated")

SANS = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"
SERIF = "Georgia, 'Times New Roman', serif"
MONO = "'Fira Code', Consolas, 'Courier New', monospace"
LEVELS = ["#1a0b2e", "#4c1d95", "#7c3aed", "#a855f7", "#e879f9"]
LANG_COLORS = ["#e879f9", "#a855f7", "#7c3aed", "#c4b5fd", "#f0abfc", "#6d28d9"]

DEFS = """
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#07020f"/><stop offset="0.55" stop-color="#140629"/><stop offset="1" stop-color="#2a0d52"/>
</linearGradient>
<radialGradient id="nebula" cx="0.75" cy="0.2" r="0.7">
  <stop offset="0" stop-color="#9333ea" stop-opacity="0.4"/><stop offset="1" stop-color="#9333ea" stop-opacity="0"/>
</radialGradient>
<linearGradient id="text" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="#ffffff"/><stop offset="0.5" stop-color="#e9d5ff"/><stop offset="1" stop-color="#c084fc"/>
</linearGradient>
<linearGradient id="edge" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#c084fc" stop-opacity="0.9"/><stop offset="0.5" stop-color="#7c3aed" stop-opacity="0.25"/><stop offset="1" stop-color="#e879f9" stop-opacity="0.8"/>
</linearGradient>
<linearGradient id="area" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#a855f7" stop-opacity="0.65"/><stop offset="1" stop-color="#a855f7" stop-opacity="0"/>
</linearGradient>
<filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
  <feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
"""


def fetch(url, api=False):
    headers = {"User-Agent": "profile-readme-stats"}
    if api:
        headers["Accept"] = "application/vnd.github+json"
        if os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return r.read().decode("utf-8")


def contributions():
    """Return [(date, count, level)] for the last year, oldest first."""
    page = fetch(f"https://github.com/users/{USER}/contributions")
    counts = {}
    for m in re.finditer(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)</tool-tip>', page):
        n = re.match(r"(\d+) contribution", m.group(2).strip())
        counts[m.group(1)] = int(n.group(1)) if n else 0
    days = []
    for m in re.finditer(r"<td[^>]*data-date[^>]*>", page):
        tag = m.group(0)
        date = re.search(r'data-date="([^"]+)"', tag).group(1)
        level = int(re.search(r'data-level="(\d)"', tag).group(1))
        cid = re.search(r'id="([^"]+)"', tag).group(1)
        days.append((dt.date.fromisoformat(date), counts.get(cid, 0), level))
    days.sort()
    if not days:
        raise SystemExit("no contribution data found; GitHub page layout may have changed")
    return days


def streaks(days):
    longest = run = 0
    for _, c, _ in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    seq = list(days)
    if seq and seq[-1][1] == 0:  # today may not have contributions yet
        seq = seq[:-1]
    for _, c, _ in reversed(seq):
        if not c:
            break
        current += 1
    return current, longest


def repo_stats():
    repos = json.loads(fetch(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner", api=True))
    user = json.loads(fetch(f"https://api.github.com/users/{USER}", api=True))
    own = [r for r in repos if not r["fork"]]
    stars = sum(r["stargazers_count"] for r in own)
    langs = {}
    for r in own:
        for name, size in json.loads(fetch(r["languages_url"], api=True)).items():
            langs[name] = langs.get(name, 0) + size
    return {"repos": len(own), "stars": stars, "followers": user["followers"], "langs": langs}


def frame(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<defs>{DEFS}</defs>'
            f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="22" fill="url(#bg)"/>'
            f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="22" fill="url(#nebula)"/>'
            f'{body}'
            f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="22" fill="none" stroke="url(#edge)" stroke-width="1.5"/>'
            f'</svg>\n')


def label(x, y, text, anchor="start"):
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{MONO}" font-size="12" '
            f'fill="#a78bfa" letter-spacing="3">{html.escape(text)}</text>')


def stats_svg(days, rs):
    total = sum(c for _, c, _ in days)
    current, longest = streaks(days)
    tiles = [("CONTRIBUTIONS", total, "last 12 months"), ("CURRENT STREAK", current, "days"),
             ("LONGEST STREAK", longest, "days"), ("REPOSITORIES", rs["repos"], f'{rs["stars"]} star{"s" if rs["stars"] != 1 else ""} earned')]
    W, H = 1200, 330
    body = [label(60, 56, "GITHUB · LIVE NUMBERS"),
            f'<text x="1140" y="58" text-anchor="end" font-family="{SERIF}" font-style="italic" font-weight="700" '
            f'font-size="26" fill="url(#text)">At a glance</text>',
            '<line x1="60" y1="74" x2="1140" y2="74" stroke="#7c3aed" stroke-opacity="0.4"/>']
    tw, gap = 255, 20
    for i, (name, value, sub) in enumerate(tiles):
        x = 60 + i * (tw + gap)
        body.append(f'<rect x="{x}" y="96" width="{tw}" height="112" rx="16" fill="#12062a" stroke="#a855f7" stroke-opacity="0.45"/>')
        body.append(label(x + 20, 124, name))
        body.append(f'<text x="{x+20}" y="174" font-family="{SERIF}" font-style="italic" font-weight="700" font-size="42" '
                    f'fill="url(#text)" filter="url(#glow)">{value}</text>')
        body.append(f'<text x="{x+20}" y="196" font-family="{SANS}" font-size="13" fill="#c4b5fd">{html.escape(sub)}</text>')
    # top languages bar
    body.append(label(60, 246, "TOP LANGUAGES"))
    langs = sorted(rs["langs"].items(), key=lambda kv: -kv[1])[:6]
    whole = sum(v for _, v in langs) or 1
    x, bw = 60, 1080
    body.append(f'<clipPath id="bar"><rect x="60" y="260" width="{bw}" height="12" rx="6"/></clipPath><g clip-path="url(#bar)">')
    for i, (_, v) in enumerate(langs):
        w = bw * v / whole
        body.append(f'<rect x="{x:.1f}" y="260" width="{w:.1f}" height="12" fill="{LANG_COLORS[i]}"/>')
        x += w
    body.append("</g>")
    x = 60
    for i, (name, v) in enumerate(langs):
        text = f"{name} {100 * v / whole:.1f}%"
        body.append(f'<circle cx="{x+5}" cy="298" r="5" fill="{LANG_COLORS[i]}"/>'
                    f'<text x="{x+16}" y="303" font-family="{SANS}" font-size="14" fill="#f3e8ff">{html.escape(text)}</text>')
        x += len(text) * 8 + 44
    return frame(W, H, "".join(body))


def contrib_svg(days):
    W, H = 1200, 430
    body = [label(60, 56, "CONTRIBUTIONS · LAST 12 MONTHS"),
            f'<text x="1140" y="58" text-anchor="end" font-family="{SERIF}" font-style="italic" font-weight="700" '
            f'font-size="26" fill="url(#text)">Activity</text>',
            '<line x1="60" y1="74" x2="1140" y2="74" stroke="#7c3aed" stroke-opacity="0.4"/>']
    # weekly area chart
    weeks = {}
    for d, c, _ in days:
        start = d - dt.timedelta(days=(d.weekday() + 1) % 7)  # weeks start on Sunday
        weeks[start] = weeks.get(start, 0) + c
    wk = sorted(weeks.items())
    top = max([c for _, c in wk] + [1])
    cell, gap = 16, 4
    gx, gy = 84, 238
    cy0, cy1 = 100, 200
    pts = [(gx + ((w - wk[0][0]).days // 7) * (cell + gap) + cell / 2, cy1 - (cy1 - cy0) * c / top) for w, c in wk]
    cx0, cx1 = pts[0][0], pts[-1][0]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    for f in (0.5, 1):
        y = cy1 - (cy1 - cy0) * f
        body.append(f'<line x1="{cx0:.1f}" y1="{y:.0f}" x2="{cx1:.1f}" y2="{y:.0f}" stroke="#7c3aed" stroke-opacity="0.18" stroke-dasharray="3 6"/>')
    body.append(f'<polygon points="{cx0:.1f},{cy1} {line} {cx1:.1f},{cy1}" fill="url(#area)"/>')
    body.append(f'<polyline points="{line}" fill="none" stroke="#c084fc" stroke-width="2" stroke-linejoin="round" filter="url(#glow)"/>')
    for (x, y), (_, c) in zip(pts, wk):
        if c:
            body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="#f5d0fe"/>')
    body.append(f'<text x="{cx0}" y="{cy0 - 8}" font-family="{SANS}" font-size="11" fill="#a78bfa">peak {top} / week</text>')
    # heatmap calendar
    first = days[0][0] - dt.timedelta(days=(days[0][0].weekday() + 1) % 7)
    months_seen = set()
    for d, c, lvl in days:
        col = (d - first).days // 7
        row = (d.weekday() + 1) % 7
        x, y = gx + col * (cell + gap), gy + row * (cell + gap)
        tip = f"{c} contribution{'s' if c != 1 else ''} on {d.isoformat()}"
        glow = ' filter="url(#glow)"' if lvl >= 3 else ""
        body.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="4" fill="{LEVELS[lvl]}"{glow}><title>{tip}</title></rect>')
        if d.day <= 7 and row == 0 and (d.year, d.month) not in months_seen:
            months_seen.add((d.year, d.month))
            body.append(f'<text x="{x}" y="{gy - 10}" font-family="{SANS}" font-size="11" fill="#a78bfa">{d.strftime("%b")}</text>')
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        body.append(f'<text x="{gx - 8}" text-anchor="end" y="{gy + row * (cell + gap) + 12}" font-family="{SANS}" font-size="11" fill="#a78bfa">{name}</text>')
    # legend
    lx = 1140 - 5 * (cell + gap) - 40
    body.append(f'<text x="{lx - 8}" y="{H - 26}" text-anchor="end" font-family="{SANS}" font-size="11" fill="#a78bfa">Less</text>')
    for i, colr in enumerate(LEVELS):
        body.append(f'<rect x="{lx + i * (cell + gap)}" y="{H - 38}" width="{cell}" height="{cell}" rx="4" fill="{colr}"/>')
    body.append(f'<text x="{lx + 5 * (cell + gap) + 4}" y="{H - 26}" font-family="{SANS}" font-size="11" fill="#a78bfa">More</text>')
    total = sum(c for _, c, _ in days)
    body.append(f'<text x="60" y="{H - 26}" font-family="{SANS}" font-size="13" fill="#e9d5ff">{total} contributions in the last year</text>')
    return frame(W, H, "".join(body))


def main():
    days = contributions()
    rs = repo_stats()
    os.makedirs(OUT, exist_ok=True)
    for name, svg in (("stats.svg", stats_svg(days, rs)), ("contributions.svg", contrib_svg(days))):
        with open(os.path.join(OUT, name), "w") as f:
            f.write(svg)
        print("wrote", os.path.join(OUT, name))


if __name__ == "__main__":
    main()

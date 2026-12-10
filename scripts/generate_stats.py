#!/usr/bin/env python3
"""Generate the profile statistic cards (SVG) straight from the GitHub API.

No third-party services, no dependencies (stdlib only). Every number on the
cards comes from GitHub's GraphQL API, so it is exactly what GitHub knows.

Usage
-----
    GITHUB_TOKEN=... python scripts/generate_stats.py            # real data
    python scripts/generate_stats.py --demo --out /tmp/preview   # fake data (layout preview only)

Environment
-----------
    GITHUB_TOKEN      token used for the API (the Action passes one automatically)
    GITHUB_LOGIN      user to render (default: whoismarios)
    EXCLUDE_LANGS     comma separated languages to hide, e.g. "HTML,CSS"
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import sys
import urllib.request
from html import escape

LOGIN = os.environ.get("GITHUB_LOGIN", "whoismarios")
EXCLUDE = {s.strip().lower() for s in os.environ.get("EXCLUDE_LANGS", "").split(",") if s.strip()}

# --------------------------------------------------------------------------- themes
THEMES = {
    "dark": dict(
        bg="#0d1117", border="#30363d", star="#ffffff", text="#e6edf3", muted="#8b949e", accent="#58c4ff",
        track="#21262d", heat=["#161b22", "#0b3a5c", "#0e6ba8", "#2aa0e8", "#8fdcff"],
    ),
    "light": dict(
        bg="#ffffff", border="#d0d7de", star="#1b3a78", text="#1f2328", muted="#656d76", accent="#0969da",
        track="#eaeef2", heat=["#eaeef2", "#b6e3ff", "#54aeff", "#0969da", "#0a3069"],
    ),
}

# Octicons (MIT, GitHub) 16px paths
ICONS = {
    "commit": "M11.93 8.5a4.002 4.002 0 0 1-7.86 0H.75a.75.75 0 0 1 0-1.5h3.32a4.002 4.002 0 0 1 7.86 0h3.32a.75.75 0 0 1 0 1.5Zm-1.43-.75a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0Z",
    "pr": "M1.5 3.25a2.25 2.25 0 1 1 3 2.122v5.256a2.251 2.251 0 1 1-1.5 0V5.372A2.25 2.25 0 0 1 1.5 3.25Zm5.677-.177L9.573.677A.25.25 0 0 1 10 .854V2.5h1A2.5 2.5 0 0 1 13.5 5v5.628a2.251 2.251 0 1 1-1.5 0V5a1 1 0 0 0-1-1h-1v1.646a.25.25 0 0 1-.427.177L7.177 3.427a.25.25 0 0 1 0-.354ZM3.75 2.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm0 9.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm8.25.75a.75.75 0 1 0 1.5 0 .75.75 0 0 0-1.5 0Z",
    "issue": "M8 9.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3ZM8 0a8 8 0 1 1 0 16A8 8 0 0 1 8 0ZM1.5 8a6.5 6.5 0 1 0 13 0 6.5 6.5 0 0 0-13 0Z",
    "review": "M1.75 1h12.5c.966 0 1.75.784 1.75 1.75v8.5A1.75 1.75 0 0 1 14.25 13H8.061l-2.574 2.573A1.458 1.458 0 0 1 3 14.543V13H1.75A1.75 1.75 0 0 1 0 11.25v-8.5C0 1.784.784 1 1.75 1ZM1.5 2.75v8.5c0 .138.112.25.25.25h2a.75.75 0 0 1 .75.75v2.19l2.72-2.72a.749.749 0 0 1 .53-.22h6.5a.25.25 0 0 0 .25-.25v-8.5a.25.25 0 0 0-.25-.25H1.75a.25.25 0 0 0-.25.25Zm5.28 1.72a.75.75 0 0 1 0 1.06L5.31 7l1.47 1.47a.751.751 0 0 1-.018 1.042.751.751 0 0 1-1.042.018l-2-2a.75.75 0 0 1 0-1.06l2-2a.75.75 0 0 1 1.06 0Zm2.44 0a.75.75 0 0 1 1.06 0l2 2a.75.75 0 0 1 0 1.06l-2 2a.751.751 0 0 1-1.042-.018.751.751 0 0 1-.018-1.042L10.69 7 9.22 5.53a.75.75 0 0 1 0-1.06Z",
    "star": "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Zm0 2.445L6.615 5.5a.75.75 0 0 1-.564.41l-3.097.45 2.24 2.184a.75.75 0 0 1 .216.664l-.528 3.084 2.769-1.456a.75.75 0 0 1 .698 0l2.77 1.456-.53-3.084a.75.75 0 0 1 .216-.664l2.24-2.183-3.096-.45a.75.75 0 0 1-.564-.41L8 2.694Z",
    "repo": "M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z",
    "flame": "M9.533.753V.752c.217 2.385 1.463 3.626 2.653 4.81C13.37 6.74 14.498 7.863 14.498 10c0 3.5-3 6-6.5 6S1.5 13.512 1.5 10c0-1.298.536-2.56 1.425-3.286.376-.308.862 0 1.035.454C4.46 8.487 5.581 8.419 6 8c.282-.282.341-.811-.003-1.5C4.34 3.187 7.035.75 8.77.146c.39-.137.726.194.763.607ZM7.998 14.5c2.832 0 5-1.98 5-4.5 0-1.463-.68-2.19-1.879-3.383l-.036-.037c-1.013-1.008-2.3-2.29-2.834-4.434-.322.256-.63.579-.864.953-.432.696-.621 1.58-.046 2.73.473.947.67 2.284-.278 3.232-.61.61-1.545.84-2.403.633a2.79 2.79 0 0 1-1.436-.874A3.198 3.198 0 0 0 3 10c0 2.53 2.164 4.5 4.998 4.5Z",
    "trophy": "M3.217 6.962A3.75 3.75 0 0 1 0 3.25v-.5C0 1.784.784 1 1.75 1h1.356c.228-.585.796-1 1.462-1h6.864c.647 0 1.227.397 1.462 1h1.356c.966 0 1.75.784 1.75 1.75v.5a3.75 3.75 0 0 1-3.217 3.712 5.014 5.014 0 0 1-2.771 3.117l.144 1.446c.005.05.03.12.114.204.086.087.217.17.373.227.283.103.618.274.89.568.285.31.467.723.467 1.226v.75h1.25a.75.75 0 0 1 0 1.5H2.75a.75.75 0 0 1 0-1.5H4v-.75c0-.503.182-.916.468-1.226.27-.294.606-.465.889-.568.139-.048.266-.126.373-.227.084-.085.109-.153.114-.204l.144-1.446a5.015 5.015 0 0 1-2.77-3.117ZM4.5 1.568V5.5a3.5 3.5 0 1 0 7 0V1.568a.068.068 0 0 0-.068-.068H4.568a.068.068 0 0 0-.068.068Zm2.957 8.902-.12 1.204c-.093.925-.858 1.47-1.467 1.691a.766.766 0 0 0-.3.176c-.037.04-.07.093-.07.21v.75h5v-.75c0-.117-.033-.17-.07-.21a.766.766 0 0 0-.3-.176c-.609-.221-1.374-.766-1.466-1.69l-.12-1.204a5.064 5.064 0 0 1-1.087 0ZM13 2.5v2.872a2.25 2.25 0 0 0 1.5-2.122v-.5a.25.25 0 0 0-.25-.25H13Zm-10 0H1.75a.25.25 0 0 0-.25.25v.5c0 .98.626 1.813 1.5 2.122Z",
    "calendar": "M4.75 0a.75.75 0 0 1 .75.75V2h5V.75a.75.75 0 0 1 1.5 0V2h1.25c.966 0 1.75.784 1.75 1.75v10.5A1.75 1.75 0 0 1 13.25 16H2.75A1.75 1.75 0 0 1 1 14.25V3.75C1 2.784 1.784 2 2.75 2H4V.75A.75.75 0 0 1 4.75 0ZM2.5 7.5v6.75c0 .138.112.25.25.25h10.5a.25.25 0 0 0 .25-.25V7.5Zm10.75-4H2.75a.25.25 0 0 0-.25.25V6h11V3.75a.25.25 0 0 0-.25-.25Z",
}

FONT = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Helvetica, Arial, sans-serif"


# --------------------------------------------------------------------------- data
GQL = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 12, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


def year_query(years: list[int]) -> str:
    now = dt.datetime.now(dt.timezone.utc)
    parts = []
    for y in years:
        start = f"{y}-01-01T00:00:00Z"
        end = now.strftime("%Y-%m-%dT%H:%M:%SZ") if y == now.year else f"{y}-12-31T23:59:59Z"
        parts.append(
            f'y{y}: contributionsCollection(from: "{start}", to: "{end}") {{'
            " totalCommitContributions totalPullRequestContributions totalIssueContributions"
            " totalPullRequestReviewContributions restrictedContributionsCount"
            " contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } } }"
        )
    return "query($login: String!) { user(login: $login) { " + " ".join(parts) + " } }"


def gql(token: str, query: str) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    if data.get("errors"):
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def fetch_real() -> dict:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is not set")
    base = gql(token, GQL)
    first_year = int(base["createdAt"][:4])
    this_year = dt.date.today().year
    years = list(range(first_year, this_year + 1))
    per_year = gql(token, year_query(years))

    days: dict[str, int] = {}
    totals = dict(commits=0, prs=0, issues=0, reviews=0)
    for y in years:
        c = per_year[f"y{y}"]
        totals["commits"] += c["totalCommitContributions"] + c["restrictedContributionsCount"]
        totals["prs"] += c["totalPullRequestContributions"]
        totals["issues"] += c["totalIssueContributions"]
        totals["reviews"] += c["totalPullRequestReviewContributions"]
        for w in c["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                days[d["date"]] = d["contributionCount"]

    langs: dict[str, dict] = {}
    stars = 0
    for repo in base["repositories"]["nodes"]:
        stars += repo["stargazerCount"]
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            l = langs.setdefault(n, dict(size=0, color=e["node"]["color"] or "#8b949e"))
            l["size"] += e["size"]

    return dict(days=days, langs=langs, stars=stars, repos=base["repositories"]["totalCount"],
                followers=base["followers"]["totalCount"], **totals)


def fetch_demo() -> dict:
    """Fake data, ONLY for previewing the layout locally."""
    rnd = random.Random(7)
    today = dt.date.today()
    days = {}
    for i in range(0, 365 * 3):
        d = today - dt.timedelta(days=i)
        busy = rnd.random() < (0.72 if d.weekday() < 5 else 0.3)
        days[d.isoformat()] = rnd.choice([1, 1, 2, 3, 4, 6, 9, 14]) if busy else 0
    days[today.isoformat()] = 0
    langs = {
        "TypeScript": dict(size=420_000, color="#3178c6"), "Java": dict(size=310_000, color="#b07219"),
        "JavaScript": dict(size=190_000, color="#f1e05a"), "Python": dict(size=95_000, color="#3572A5"),
        "PHP": dict(size=60_000, color="#4F5D95"), "SCSS": dict(size=40_000, color="#c6538c"),
        "Dockerfile": dict(size=9_000, color="#384d54"), "Shell": dict(size=6_000, color="#89e051"),
    }
    return dict(days=days, langs=langs, stars=12, repos=23, followers=9, commits=1840, prs=96, issues=31, reviews=44)


# --------------------------------------------------------------------------- helpers
def fmt(n: int) -> str:
    return f"{n:,}"


def streaks(days: dict[str, int]) -> dict:
    today = dt.date.today()
    ordered = sorted(days)
    longest = run = 0
    longest_end = None
    prev = None
    for key in ordered:
        d = dt.date.fromisoformat(key)
        if days[key] > 0:
            run = run + 1 if prev and (d - prev).days == 1 and days[prev.isoformat()] > 0 else 1
            if run > longest:
                longest, longest_end = run, d
        else:
            run = 0
        prev = d
    # current: walk back from today (today may still be empty, that does not break the streak)
    cur = 0
    d = today
    if days.get(d.isoformat(), 0) == 0:
        d -= dt.timedelta(days=1)
    while days.get(d.isoformat(), 0) > 0:
        cur += 1
        d -= dt.timedelta(days=1)
    return dict(current=cur, longest=longest, total=sum(days.values()),
                first=ordered[0] if ordered else None)


def sky(w: int, h: int, t: dict, seed: int) -> str:
    """Faint, fading starfield behind a card so the page shares the banner's night sky."""
    rnd = random.Random(seed)
    stars = []
    for _ in range(round(w * h / 2600)):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        r = rnd.choice([0.6, 0.8, 1, 1.2])
        stars.append(
            f'<circle class="st" cx="{x:.0f}" cy="{y:.0f}" r="{r}" style="--o:{0.12 + rnd.random() * 0.26:.2f};'
            f'animation-duration:{3 + rnd.random() * 4:.1f}s;animation-delay:-{rnd.random() * 6:.1f}s"/>'
        )
    fade = lambda i, x2, y2: (f'<linearGradient id="sk{i}" x1="0" y1="0" x2="{x2}" y2="{y2}"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
                              '<stop offset=".1" stop-color="#fff"/><stop offset=".9" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    return (f'<defs>{fade("x", 1, 0)}{fade("y", 0, 1)}'
            f'<mask id="skm1"><rect width="{w}" height="{h}" fill="url(#skx)"/></mask>'
            f'<mask id="skm2"><rect width="{w}" height="{h}" fill="url(#sky)"/></mask></defs>'
            f'<g mask="url(#skm1)"><g mask="url(#skm2)">{"".join(stars)}</g></g>\n')


def svg_open(w: int, h: int, t: dict, title: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(title)}">\n'
        f"<title>{escape(title)}</title>\n"
        f'<style>text{{font-family:{FONT}}} .t{{fill:{t["text"]}}} .m{{fill:{t["muted"]}}} .a{{fill:{t["accent"]}}}'
        f' .h{{font-size:15px;font-weight:600}} .v{{font-size:26px;font-weight:700}} .l{{font-size:12px}}'
        f' .st{{fill:{t["star"]};opacity:.15;animation:tw ease-in-out infinite}} @keyframes tw{{0%,100%{{opacity:.07}}50%{{opacity:var(--o)}}}}'
        f' @media (prefers-reduced-motion:reduce){{.st{{animation:none;opacity:.2}}}}</style>\n'
        + sky(w, h, t, w * 31 + h)
    )


def icon(name: str, x: float, y: float, t: dict, size: int = 16) -> str:
    s = size / 16
    return f'<path transform="translate({x} {y}) scale({s})" fill="{t["accent"]}" d="{ICONS[name]}"/>'


# --------------------------------------------------------------------------- cards
def card_numbers(d: dict, t: dict) -> str:
    w, h = 410, 190
    out = [svg_open(w, h, t, "GitHub in numbers")]
    out.append(f'<text class="t h" x="24" y="34">GitHub in numbers</text>')
    out.append(f'<text class="m l" x="{w-24}" y="34" text-anchor="end">all time</text>')
    items = [
        ("commit", d["commits"], "Commits"), ("pr", d["prs"], "Pull requests"), ("issue", d["issues"], "Issues"),
        ("review", d["reviews"], "Code reviews"), ("star", d["stars"], "Stars earned"), ("repo", d["repos"], "Public repos"),
    ]
    col_w = (w - 48) / 3
    for i, (ic, val, label) in enumerate(items):
        cx = 24 + (i % 3) * col_w
        cy = 64 + (i // 3) * 74
        out.append(f'<g>')
        out.append(icon(ic, cx, cy + 2, t))
        out.append(f'<text class="m l" x="{cx+22}" y="{cy+14}">{escape(label)}</text>')
        out.append(f'<text class="t v" x="{cx}" y="{cy+46}">{fmt(val)}</text>')
        out.append("</g>")
    out.append("</svg>\n")
    return "\n".join(out)


def card_langs(d: dict, t: dict) -> str:
    w, h = 410, 190
    out = [svg_open(w, h, t, "Most used languages")]
    out.append('<text class="t h" x="24" y="34">Most used languages</text>')
    out.append(f'<text class="m l" x="{w-24}" y="34" text-anchor="end">by code size</text>')
    langs = {k: v for k, v in d["langs"].items() if k.lower() not in EXCLUDE}
    total = sum(v["size"] for v in langs.values()) or 1
    ranked = sorted(langs.items(), key=lambda kv: -kv[1]["size"])
    top, rest = ranked[:6], ranked[6:]
    rows = [(n, v["size"] / total * 100, v["color"]) for n, v in top]
    if rest:
        rows.append(("Other", sum(v["size"] for _, v in rest) / total * 100, "#8b949e"))
    # stacked bar
    bx, bw, by = 24, w - 48, 52
    out.append(f'<clipPath id="bar"><rect x="{bx}" y="{by}" width="{bw}" height="10" rx="5"/></clipPath>')
    out.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="10" rx="5" fill="{t["track"]}"/>')
    out.append('<g clip-path="url(#bar)">')
    x = bx
    for n, pct, color in rows:
        seg = bw * pct / 100
        out.append(f'<rect x="{x:.1f}" y="{by}" width="{max(seg - 1.5, 0):.1f}" height="10" fill="{escape(color)}"/>')
        x += seg
    out.append("</g>")
    # legend, two columns
    for i, (n, pct, color) in enumerate(rows):
        col, row = i // 4, i % 4
        lx, ly = 24 + col * 190, 92 + row * 28
        out.append(f'<g>')
        out.append(f'<circle cx="{lx+5}" cy="{ly-4}" r="5" fill="{escape(color)}"/>')
        out.append(f'<text class="t" font-size="13" x="{lx+18}" y="{ly}">{escape(n)}</text>')
        out.append(f'<text class="m" font-size="13" x="{lx+160}" y="{ly}" text-anchor="end">{pct:.1f}%</text>')
        out.append("</g>")
    out.append("</svg>\n")
    return "\n".join(out)


def _streak_row(d: dict, t: dict, w: int) -> list[str]:
    s = streaks(d["days"])
    cols = [
        ("calendar", fmt(s["total"]), "Total contributions", f"since {s['first'][:4]}" if s["first"] else ""),
        ("flame", f'{s["current"]} days', "Current streak", "days in a row"),
        ("trophy", f'{s["longest"]} days', "Longest streak", "personal best"),
    ]
    out, cw = [], w / 3
    for i, (ic, val, label, sub) in enumerate(cols):
        cx = i * cw + cw / 2
        if i:
            out.append(f'<line x1="{i*cw}" y1="14" x2="{i*cw}" y2="84" stroke="{t["border"]}"/>')
        out.append("<g>")
        out.append(icon(ic, cx - 8, 4, t))
        out.append(f'<text class="t" font-size="28" font-weight="700" x="{cx}" y="50" text-anchor="middle">{escape(val)}</text>')
        out.append(f'<text class="t" font-size="13" font-weight="600" x="{cx}" y="70" text-anchor="middle">{escape(label)}</text>')
        out.append(f'<text class="m l" x="{cx}" y="86" text-anchor="middle">{escape(sub)}</text>')
        out.append("</g>")
    return out


def _heatmap(d: dict, t: dict, w: int, oy: int) -> tuple[list[str], int]:
    out = []
    today = dt.date.today()
    # columns are weeks starting on Sunday, like GitHub
    start = today - dt.timedelta(days=(today.weekday() + 1) % 7) - dt.timedelta(weeks=52)
    cell, gap = 11.5, 3.2
    left, top = 4, oy + 26
    year_total = sum(v for k, v in d["days"].items() if k >= start.isoformat())
    out.append(f'<text class="t h" x="4" y="{oy + 4}">{fmt(year_total)} contributions in the last year</text>')
    vals = sorted(v for v in d["days"].values() if v > 0)
    q = [vals[int(len(vals) * p)] for p in (0.25, 0.5, 0.75)] if vals else [1, 2, 3]

    def level(n: int) -> int:
        return 0 if n <= 0 else 1 + sum(n > x for x in q)

    last_month = None
    day = start
    for wk in range(53):
        for dow in range(7):
            if day > today:
                break
            n = d["days"].get(day.isoformat(), 0)
            x = left + wk * (cell + gap)
            y = top + dow * (cell + gap)
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="3" fill="{t["heat"][level(n)]}"><title>{n} on {day.isoformat()}</title></rect>')
            if dow == 0 and day.month != last_month and day.day <= 7:
                out.append(f'<text class="m l" x="{x:.1f}" y="{top-6}">{day.strftime("%b")}</text>')
                last_month = day.month
            day += dt.timedelta(days=1)
        else:
            continue
        break
    bottom = top + 7 * (cell + gap)
    lx = w - 4 - 5 * (cell + gap) - 56
    out.append(f'<text class="m l" x="{lx}" y="{bottom + 12}" text-anchor="end">Less</text>')
    for i in range(5):
        out.append(f'<rect x="{lx + 8 + i*(cell+gap):.1f}" y="{bottom + 2}" width="{cell}" height="{cell}" rx="3" fill="{t["heat"][i]}"/>')
    out.append(f'<text class="m l" x="{lx + 8 + 5*(cell+gap) + 4:.1f}" y="{bottom + 12}">More</text>')
    return out, int(bottom + 22)


def card_activity(d: dict, t: dict) -> str:
    w = 830
    heat, h = _heatmap(d, t, w, 112)
    out = [svg_open(w, h, t, "Contribution streak and activity")]
    out += _streak_row(d, t, w) + heat
    out.append("</svg>\n")
    return "\n".join(out)


CARDS = {"numbers": card_numbers, "languages": card_langs, "activity": card_activity}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "assets", "stats"))
    ap.add_argument("--demo", action="store_true", help="use fake data (layout preview only, never commit)")
    args = ap.parse_args()

    data = fetch_demo() if args.demo else fetch_real()
    os.makedirs(args.out, exist_ok=True)
    for name, fn in CARDS.items():
        for theme, colors in THEMES.items():
            path = os.path.join(args.out, f"{name}-{theme}.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(fn(data, colors))
    print(f"wrote {len(CARDS) * len(THEMES)} cards to {os.path.abspath(args.out)}{' (DEMO DATA)' if args.demo else ''}")


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Generate dark/light gallery-placard SVGs for the a1024053774 GitHub Profile."""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "profile.json"
OUT_DIR = ROOT / "assets" / "generated"

GRAPHQL_ENDPOINT = "https://api.github.com/graphql"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(
      first: 100
      privacy: PUBLIC
      ownerAffiliations: OWNER
      orderBy: { field: PUSHED_AT, direction: DESC }
    ) {
      totalCount
      nodes {
        name
        isFork
        isArchived
        stargazerCount
        forkCount
        pushedAt
        homepageUrl
        primaryLanguage {
          name
        }
        latestRelease {
          tagName
          publishedAt
        }
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
          }
        }
      }
    }
  }
}
"""

THEMES: dict[str, dict[str, str]] = {
    "light": {
        "paper": "#f5f2eb",
        "raised": "#ebe6dc",
        "ink": "#141413",
        "muted": "#5c5852",
        "subtle": "#8a847b",
        "hairline": "#dbd5c9",
        "gilt": "#967630",
        "gilt_soft": "#c4a862",
        "bar_base": "#b8b1a5",
        "bar_hi": "#967630",
        "wire": "#b8b0a1",
        "card_shadow_accent": "#e8e2d5",
    },
    "dark": {
        "paper": "#131211",
        "raised": "#1d1b19",
        "ink": "#edeae2",
        "muted": "#a09a90",
        "subtle": "#6f6a63",
        "hairline": "#2b2926",
        "gilt": "#caa44f",
        "gilt_soft": "#8e7337",
        "bar_base": "#48443e",
        "bar_hi": "#caa44f",
        "wire": "#4a463f",
        "card_shadow_accent": "#1a1816",
    },
}

SERIF = "\"Songti SC\", \"STSong\", \"Noto Serif CJK SC\", Georgia, \"Times New Roman\", serif"
SANS = "-apple-system, BlinkMacSystemFont, \"PingFang SC\", \"Hiragino Sans GB\", \"Segoe UI\", \"Helvetica Neue\", sans-serif"
MONO = "ui-monospace, \"SFMono-Regular\", Menlo, Monaco, Consolas, monospace"


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def fetch_github_data(username: str, token: str) -> dict[str, Any]:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_ENDPOINT,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{username}-profile-generator",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub GraphQL HTTP {err.status}: {detail}") from err

    if body.get("errors"):
        raise RuntimeError(f"GitHub GraphQL errors: {body['errors']}")
    user = body.get("data", {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub user '{username}' not found in GraphQL response")
    return user


def parse_iso(ts: str) -> dt.datetime:
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))


def format_freshness(pushed_iso: str, now: dt.datetime, lang: str) -> tuple[str, bool]:
    pushed = parse_iso(pushed_iso)
    delta_days = max(0, (now - pushed).days)
    is_recent = delta_days <= 14
    if lang == "zh":
        if delta_days == 0:
            label = "今日更新"
        elif delta_days == 1:
            label = "1 天前"
        elif delta_days < 30:
            label = f"{delta_days} 天前"
        else:
            label = pushed.strftime("%Y-%m")
    else:
        if delta_days == 0:
            label = "today"
        elif delta_days == 1:
            label = "1d ago"
        elif delta_days < 30:
            label = f"{delta_days}d ago"
        else:
            label = pushed.strftime("%Y-%m")
    return label, is_recent


def format_month_label(iso_date: str, lang: str) -> str:
    d = dt.date.fromisoformat(iso_date)
    if lang == "zh":
        return f"{d.year}.{d.month:02d}"
    return d.strftime("%b %Y")


def render_hero(cfg: dict[str, Any], lang: str, theme_name: str) -> str:
    t = THEMES[theme_name]
    display_name = esc(cfg["display_name"])
    username = esc(cfg["username"])
    since_year = cfg["since_year"]
    tagline = esc(cfg["tagline"])
    subtitle = esc(cfg["subtitle"][lang])
    kicker = f"CATALOGUE · EST. {since_year} · @{username}"
    quote = f"“{tagline}”"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="218" viewBox="0 0 860 218" role="img" aria-label="{display_name} — {tagline}">
  <title>{display_name} — {tagline}</title>
  <style>
    .kicker {{ font-family: {MONO}; font-size: 10px; letter-spacing: 1.8px; fill: {t['gilt']}; }}
    .title {{ font-family: {SERIF}; font-size: 40px; font-weight: 600; letter-spacing: 0.4px; fill: {t['ink']}; }}
    .quote {{ font-family: {SERIF}; font-size: 16.5px; font-style: italic; letter-spacing: 0.3px; fill: {t['muted']}; }}
    .sub {{ font-family: {SANS}; font-size: 12px; letter-spacing: 0.8px; fill: {t['subtle']}; }}
    .micro {{ font-family: {MONO}; font-size: 9px; letter-spacing: 1.2px; fill: {t['subtle']}; }}

    .sway-a {{ transform-origin: 600px 44px; animation: swayA 8.4s ease-in-out infinite; }}
    .sway-b {{ transform-origin: 692px 44px; animation: swayB 9.8s ease-in-out infinite; }}
    .sway-c {{ transform-origin: 778px 44px; animation: swayC 7.6s ease-in-out infinite; }}
    .twinkle {{ animation: twinkle 5.2s ease-in-out infinite; }}
    .spark-1 {{ animation: spark 6.4s ease-in-out infinite; }}
    .spark-2 {{ animation: spark 7.8s ease-in-out 1.8s infinite; }}

    @keyframes swayA {{
      0%, 100% {{ transform: rotate(-1.5deg); }}
      50% {{ transform: rotate(1.6deg); }}
    }}
    @keyframes swayB {{
      0%, 100% {{ transform: rotate(1.1deg); }}
      50% {{ transform: rotate(-1.2deg); }}
    }}
    @keyframes swayC {{
      0%, 100% {{ transform: rotate(-1.3deg); }}
      50% {{ transform: rotate(1.2deg); }}
    }}
    @keyframes twinkle {{
      0%, 100% {{ opacity: 0.22; }}
      50% {{ opacity: 0.62; }}
    }}
    @keyframes spark {{
      0%, 100% {{ opacity: 0.18; }}
      50% {{ opacity: 0.78; }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .sway-a, .sway-b, .sway-c, .twinkle, .spark-1, .spark-2 {{ animation: none; }}
    }}
  </style>

  <!-- Outer museum plate -->
  <rect x="0.5" y="0.5" width="859" height="217" rx="12" fill="{t['paper']}" stroke="{t['hairline']}" stroke-width="1"/>

  <!-- Archival corner crop marks -->
  <g stroke="{t['gilt']}" stroke-width="1" stroke-opacity="0.55" fill="none">
    <path d="M 16 26 L 16 16 L 26 16"/>
    <path d="M 834 16 L 844 16 L 844 26"/>
    <path d="M 16 192 L 16 202 L 26 202"/>
    <path d="M 834 202 L 844 202 L 844 192"/>
  </g>

  <!-- Left editorial typography -->
  <text x="40" y="47" class="kicker">{kicker}</text>
  <text x="40" y="102" class="title">{display_name}</text>
  <text x="40" y="137" class="quote">{quote}</text>

  <line x1="40" y1="164" x2="486" y2="164" stroke="{t['hairline']}" stroke-width="1"/>
  <text x="40" y="186" class="sub">{subtitle}</text>

  <!-- Subtle vertical museum separator -->
  <line x1="528" y1="30" x2="528" y2="188" stroke="{t['hairline']}" stroke-width="1" stroke-dasharray="2 4"/>

  <!-- Right suspended gallery mobile -->
  <g>
    <!-- Horizontal brass wire & mounting pins -->
    <line x1="556" y1="44" x2="822" y2="44" stroke="{t['wire']}" stroke-width="1"/>
    <circle cx="556" cy="44" r="2.2" fill="{t['gilt']}"/>
    <circle cx="822" cy="44" r="2.2" fill="{t['gilt']}"/>

    <!-- Ambient quiet stars -->
    <path class="spark-1" d="M 646 70 L 647.4 73.6 L 651 75 L 647.4 76.4 L 646 80 L 644.6 76.4 L 641 75 L 644.6 73.6 Z" fill="{t['gilt']}"/>
    <path class="spark-2" d="M 738 158 L 739.1 160.9 L 742 162 L 739.1 163.1 L 738 166 L 736.9 163.1 L 734 162 L 736.9 160.9 Z" fill="{t['gilt']}"/>

    <!-- Charm A: Hanging paper slip (nod to EnCopy) -->
    <g class="sway-a">
      <circle cx="600" cy="44" r="1.6" fill="{t['wire']}"/>
      <line x1="600" y1="44" x2="600" y2="82" stroke="{t['wire']}" stroke-width="1"/>
      <rect x="596" y="79" width="8" height="5" rx="1" fill="{t['gilt']}" opacity="0.85"/>
      <rect x="580" y="83" width="40" height="52" rx="2.5" fill="{t['raised']}" stroke="{t['hairline']}" stroke-width="1"/>
      <line x1="588" y1="97" x2="612" y2="97" stroke="{t['subtle']}" stroke-width="1" stroke-linecap="round"/>
      <line x1="588" y1="106" x2="607" y2="106" stroke="{t['subtle']}" stroke-width="1" stroke-linecap="round" opacity="0.7"/>
      <line x1="588" y1="115" x2="610" y2="115" stroke="{t['subtle']}" stroke-width="1" stroke-linecap="round" opacity="0.5"/>
      <circle cx="600" cy="126" r="1.6" fill="{t['gilt']}" opacity="0.8"/>
    </g>

    <!-- Charm B: Suspended four-point gilt star (center focal) -->
    <g class="sway-b">
      <circle cx="692" cy="44" r="1.6" fill="{t['wire']}"/>
      <line x1="692" y1="44" x2="692" y2="106" stroke="{t['wire']}" stroke-width="1"/>
      <circle class="twinkle" cx="692" cy="126" r="24" fill="none" stroke="{t['gilt']}" stroke-width="0.9" stroke-dasharray="2 3"/>
      <circle class="twinkle" cx="692" cy="126" r="15" fill="{t['gilt']}" opacity="0.14"/>
      <path d="M 692 106 L 695.8 122.2 L 712 126 L 695.8 129.8 L 692 146 L 688.2 129.8 L 672 126 L 688.2 122.2 Z" fill="{t['gilt']}"/>
      <circle cx="692" cy="126" r="2.2" fill="{t['paper']}"/>
    </g>

    <!-- Charm C: Miniature gallery frame (nod to EnWallPaper) -->
    <g class="sway-c">
      <circle cx="778" cy="44" r="1.6" fill="{t['wire']}"/>
      <line x1="778" y1="44" x2="778" y2="78" stroke="{t['wire']}" stroke-width="1"/>
      <rect x="756" y="78" width="44" height="56" rx="2" fill="{t['raised']}" stroke="{t['gilt']}" stroke-width="1" stroke-opacity="0.75"/>
      <rect x="763" y="85" width="30" height="36" fill="{t['paper']}" stroke="{t['hairline']}" stroke-width="0.8"/>
      <!-- Tiny mountain & moon motif (遠山江浸月) -->
      <circle cx="785" cy="94" r="3" fill="{t['gilt']}" opacity="0.75"/>
      <path d="M 763 116 L 772 105 L 780 112 L 786 107 L 793 116 Z" fill="{t['subtle']}" opacity="0.45"/>
      <line x1="769" y1="127" x2="787" y2="127" stroke="{t['subtle']}" stroke-width="1" opacity="0.65"/>
    </g>

    <text x="689" y="186" text-anchor="middle" class="micro">NO. 01 — ARCHIVAL EDITION</text>
  </g>
</svg>
"""


def render_card(
    item: dict[str, Any],
    repo_meta: dict[str, Any] | None,
    now: dt.datetime,
    lang: str,
    theme_name: str,
) -> str:
    t = THEMES[theme_name]
    index = esc(item["index"])
    repo_name = esc(item["repo"])
    kicker = esc(item[lang]["kicker"])
    line1 = esc(item[lang]["lines"][0])
    line2 = esc(item[lang]["lines"][1])
    tag = esc(item["tag"])

    stars = int((repo_meta or {}).get("stargazerCount") or 0)
    release = ((repo_meta or {}).get("latestRelease") or {}).get("tagName")
    pushed_at = (repo_meta or {}).get("pushedAt")
    has_site = bool(((repo_meta or {}).get("homepageUrl") or "").strip())

    # Top-right live badge pieces (honest: omit 0 stars)
    badge_spans: list[str] = []
    if release:
        badge_spans.append(esc(release))
    if stars > 0:
        badge_spans.append(f'<tspan fill="{t["gilt"]}">★</tspan> {stars}')
    if not badge_spans and has_site:
        badge_spans.append("LIVE SITE")
    top_right_markup = "  ·  ".join(badge_spans)

    freshness_label, is_recent = ("", False)
    if pushed_at:
        freshness_label, is_recent = format_freshness(pushed_at, now, lang)
    freshness_esc = esc(freshness_label)

    title_size = "17" if len(item["repo"]) > 22 else "19"
    footer_left = f"{tag}  ·  site ↗" if has_site else tag

    # Pulse dot positioned cleanly to the left of the right-aligned freshness string
    est_width = sum(10.3 if ord(ch) > 127 else 6.3 for ch in freshness_label)
    dot_cx = round(396 - est_width - 10, 1)

    pulse_markup = ""
    if is_recent and freshness_label:
        pulse_markup = f"""
    <circle class="pulse-ring" cx="{dot_cx}" cy="138.5" r="5" fill="{t['gilt']}" opacity="0.22"/>
    <circle cx="{dot_cx}" cy="138.5" r="2.6" fill="{t['gilt']}"/>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="420" height="158" viewBox="0 0 420 158" role="img" aria-label="{repo_name}">
  <title>{repo_name}</title>
  <style>
    .idx {{ font-family: {MONO}; font-size: 10px; font-weight: 600; letter-spacing: 1px; fill: {t['gilt']}; }}
    .kicker {{ font-family: {MONO}; font-size: 9.5px; letter-spacing: 1.2px; fill: {t['subtle']}; }}
    .badge {{ font-family: {MONO}; font-size: 10px; letter-spacing: 0.4px; fill: {t['muted']}; }}
    .title {{ font-family: {SERIF}; font-size: {title_size}px; font-weight: 600; letter-spacing: 0.2px; fill: {t['ink']}; }}
    .desc {{ font-family: {SANS}; font-size: 12.5px; fill: {t['muted']}; }}
    .foot {{ font-family: {MONO}; font-size: 10px; letter-spacing: 0.4px; fill: {t['subtle']}; }}
    .fresh {{ font-family: {MONO}; font-size: 10px; letter-spacing: 0.3px; fill: {t['muted']}; }}

    .pulse-ring {{ transform-origin: {dot_cx}px 138.5px; animation: pulseRing 3.6s ease-in-out infinite; }}
    @keyframes pulseRing {{
      0%, 100% {{ opacity: 0.16; transform: scale(0.85); }}
      50% {{ opacity: 0.46; transform: scale(1.25); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .pulse-ring {{ animation: none; }}
    }}
  </style>

  <!-- Placard frame -->
  <rect x="0.5" y="0.5" width="419" height="157" rx="10" fill="{t['paper']}" stroke="{t['hairline']}" stroke-width="1"/>
  <!-- Quiet gilt top accent notch -->
  <line x1="24" y1="0.5" x2="54" y2="0.5" stroke="{t['gilt']}" stroke-width="1.8"/>

  <!-- Top row: index + kicker | live release & stars -->
  <text x="24" y="29" class="idx">{index}</text>
  <text x="45" y="29" class="kicker">{kicker}</text>
  <text x="396" y="29" text-anchor="end" class="badge">{top_right_markup}</text>

  <!-- Title & description -->
  <text x="24" y="61" class="title">{repo_name}</text>
  <text x="24" y="87" class="desc">{line1}</text>
  <text x="24" y="106" class="desc">{line2}</text>

  <!-- Footer hairline -->
  <line x1="24" y1="122" x2="396" y2="122" stroke="{t['hairline']}" stroke-width="1"/>
  <text x="24" y="142" class="foot">{esc(footer_left)}</text>{pulse_markup}
  <text x="396" y="142" text-anchor="end" class="fresh">{freshness_esc}</text>
</svg>
"""


def render_pulse(
    stats: dict[str, Any],
    now: dt.datetime,
    lang: str,
    theme_name: str,
) -> str:
    t = THEMES[theme_name]
    weekly: list[tuple[str, int]] = stats["weekly_26"]
    max_wk = max((c for _, c in weekly), default=1) or 1

    if lang == "zh":
        chart_title = "近 26 周节律 · WEEKLY CADENCE"
        peak_text = f"峰值 {max_wk}/周"
        now_text = "本周"
        l_repos = "原创公开仓库"
        l_stars = "累计 STARS"
        l_contribs = "近一年公开贡献"
        l_ship = "最近更新"
        footer = f"GITHUB ACTION 自动同步 · {now.strftime('%Y-%m-%d')} UTC"
    else:
        chart_title = "RECENT RHYTHM · 26 WEEKS"
        peak_text = f"peak {max_wk}/wk"
        now_text = "now"
        l_repos = "ORIGINAL REPOS"
        l_stars = "TOTAL STARS"
        l_contribs = "LAST 12M ACTIVITY"
        l_ship = "LATEST SHIP"
        footer = f"AUTO-UPDATED VIA GITHUB ACTIONS · {now.strftime('%Y-%m-%d')} UTC"

    start_label = format_month_label(weekly[0][0], lang) if weekly else ""

    # Build 26 crisp vertical bars inside x=30..446, y=44..98 (max bar height 52px)
    bars: list[str] = []
    n_weeks = len(weekly)
    start_x = 30.0
    step = 16.0
    baseline_y = 98.0
    max_h = 50.0
    for i, (_, count) in enumerate(weekly):
        x = round(start_x + i * step, 1)
        is_tail = i >= n_weeks - 4
        if count == 0:
            bars.append(
                f'  <rect x="{x}" y="{baseline_y - 2}" width="7" height="2" rx="1" fill="{t["hairline"]}"/>'
            )
        else:
            ratio = math.sqrt(count / max_wk)
            h = max(4.5, round(ratio * max_h, 1))
            y = round(baseline_y - h, 1)
            fill = t["bar_hi"] if (is_tail or ratio >= 0.72) else t["bar_base"]
            opacity = "0.95" if is_tail else ("0.88" if ratio >= 0.72 else "0.78")
            bars.append(
                f'  <rect x="{x}" y="{y}" width="7" height="{h}" rx="2" fill="{fill}" opacity="{opacity}"/>'
            )

    bars_svg = "\n".join(bars)
    orig_count = str(stats["original_repo_count"])
    total_stars = f"{stats['total_stars']:,}"
    year_contribs = f"{stats['year_contributions']:,}"
    raw_ship = stats["latest_ship"]
    if len(raw_ship) > 25:
        raw_ship = raw_ship[:24].rstrip(" ·-") + "…"
    latest_ship = esc(raw_ship)
    ship_font_size = "11" if len(raw_ship) > 19 else "12.5"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="148" viewBox="0 0 860 148" role="img" aria-label="GitHub Activity Rhythm">
  <title>GitHub Activity Rhythm</title>
  <style>
    .kicker {{ font-family: {MONO}; font-size: 9.5px; letter-spacing: 1.4px; fill: {t['gilt']}; }}
    .micro {{ font-family: {MONO}; font-size: 9.5px; letter-spacing: 0.6px; fill: {t['subtle']}; }}
    .label {{ font-family: {SANS}; font-size: 10.5px; letter-spacing: 0.6px; fill: {t['subtle']}; }}
    .val {{ font-family: {SERIF}; font-size: 22px; font-weight: 600; fill: {t['ink']}; }}
    .ship {{ font-family: {MONO}; font-size: {ship_font_size}px; font-weight: 600; fill: {t['ink']}; }}
    .foot {{ font-family: {MONO}; font-size: 9px; letter-spacing: 1px; fill: {t['subtle']}; }}

    .live-ring {{ transform-origin: 650px 97px; animation: livePulse 3.6s ease-in-out infinite; }}
    @keyframes livePulse {{
      0%, 100% {{ opacity: 0.16; transform: scale(0.85); }}
      50% {{ opacity: 0.5; transform: scale(1.3); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .live-ring {{ animation: none; }}
    }}
  </style>

  <!-- Outer frame -->
  <rect x="0.5" y="0.5" width="859" height="147" rx="10" fill="{t['paper']}" stroke="{t['hairline']}" stroke-width="1"/>

  <!-- Left: 26-week cadence ruler -->
  <text x="28" y="29" class="kicker">{esc(chart_title)}</text>
  <text x="435" y="29" text-anchor="end" class="micro">{esc(peak_text)}</text>
  <line x1="28" y1="98.5" x2="435" y2="98.5" stroke="{t['hairline']}" stroke-width="1"/>
{bars_svg}
  <text x="28" y="113" class="micro">{esc(start_label)}</text>
  <text x="435" y="113" text-anchor="end" class="micro">{esc(now_text)}</text>

  <!-- Center divider -->
  <line x1="460" y1="20" x2="460" y2="114" stroke="{t['hairline']}" stroke-width="1"/>

  <!-- Right: 2x2 archival metrics -->
  <text x="484" y="29" class="label">{esc(l_repos)}</text>
  <text x="484" y="55" class="val">{orig_count}</text>

  <text x="644" y="29" class="label">{esc(l_stars)}</text>
  <text x="644" y="55" class="val">{total_stars}</text>

  <text x="484" y="81" class="label">{esc(l_contribs)}</text>
  <text x="484" y="106" class="val">{year_contribs}</text>

  <text x="644" y="81" class="label">{esc(l_ship)}</text>
  <circle class="live-ring" cx="650" cy="97.5" r="5" fill="{t['gilt']}" opacity="0.22"/>
  <circle cx="650" cy="97.5" r="2.6" fill="{t['gilt']}"/>
  <text x="662" y="101.5" class="ship">{latest_ship}</text>

  <!-- Quiet bottom hairline & timestamp -->
  <line x1="28" y1="123" x2="832" y2="123" stroke="{t['hairline']}" stroke-width="1"/>
  <text x="832" y="138" text-anchor="end" class="foot">{esc(footer)}</text>
</svg>
"""


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        print("Error: GITHUB_TOKEN environment variable is required.", file=sys.stderr)
        return 1

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    username = cfg["username"]
    now = dt.datetime.now(dt.timezone.utc)

    user = fetch_github_data(username, token)
    repo_nodes: list[dict[str, Any]] = user["repositories"]["nodes"]
    by_name = {r["name"]: r for r in repo_nodes}

    original_repos = [r for r in repo_nodes if not r["isFork"]]
    total_stars = sum(int(r.get("stargazerCount") or 0) for r in original_repos)

    calendar = user["contributionsCollection"]["contributionCalendar"]
    year_contributions = int(calendar["totalContributions"])
    weeks = calendar["weeks"]
    weekly_all = [
        (w["contributionDays"][0]["date"], sum(int(d["contributionCount"]) for d in w["contributionDays"]))
        for w in weeks
        if w.get("contributionDays")
    ]
    weekly_26 = weekly_all[-26:]

    # Latest ship among featured works (by pushedAt)
    featured_with_meta = [
        (item, by_name[item["repo"]])
        for item in cfg["featured"]
        if item["repo"] in by_name
    ]
    featured_with_meta.sort(key=lambda pair: pair[1].get("pushedAt") or "", reverse=True)
    if featured_with_meta:
        top_item, top_meta = featured_with_meta[0]
        rel = (top_meta.get("latestRelease") or {}).get("tagName")
        latest_ship = f"{top_item['repo']} · {rel}" if rel else top_item["repo"]
    else:
        latest_ship = username

    stats = {
        "original_repo_count": len(original_repos),
        "total_stars": total_stars,
        "year_contributions": year_contributions,
        "weekly_26": weekly_26,
        "latest_ship": latest_ship,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    written = 0

    for lang in ("zh", "en"):
        for theme_name in ("light", "dark"):
            (OUT_DIR / f"hero-{lang}-{theme_name}.svg").write_text(
                render_hero(cfg, lang, theme_name), encoding="utf-8"
            )
            written += 1

            (OUT_DIR / f"pulse-{lang}-{theme_name}.svg").write_text(
                render_pulse(stats, now, lang, theme_name), encoding="utf-8"
            )
            written += 1

            for item in cfg["featured"]:
                slug = item["slug"]
                (OUT_DIR / f"card-{slug}-{lang}-{theme_name}.svg").write_text(
                    render_card(item, by_name.get(item["repo"]), now, lang, theme_name),
                    encoding="utf-8",
                )
                written += 1

    print(
        f"Generated {written} SVGs in {OUT_DIR} "
        f"(repos={stats['original_repo_count']}, stars={stats['total_stars']}, "
        f"contribs={stats['year_contributions']}, latest='{stats['latest_ship']}')."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

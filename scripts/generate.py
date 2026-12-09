#!/usr/bin/env python3
"""Generate GitHub-native dark/light editorial SVGs for the a1024053774 Profile."""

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
          color
        }
        latestRelease {
          tagName
          publishedAt
        }
        defaultBranchRef {
          target {
            ... on Commit {
              history {
                totalCount
              }
            }
          }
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

# Native GitHub Primer-aligned monochrome gallery tokens:
# Zero beige/brown sticker contrast on GitHub's pure white (#ffffff) and slate dark (#0d1117) canvases.
THEMES: dict[str, dict[str, str]] = {
    "light": {
        "surface": "#ffffff",
        "subtle_bg": "#f6f8fa",
        "pill_bg": "#f6f8fa",
        "ink": "#1f2328",
        "muted": "#59636e",
        "subtle": "#818b98",
        "border": "#d1d9e0",
        "divider": "#eaeef2",
        "wire": "#afb8c1",
        "star_hi": "#bf8700",
        "live": "#1f883d",
        "bar_base": "#d0d7de",
        "bar_mid": "#8c959f",
        "bar_hi": "#1f2328",
    },
    "dark": {
        "surface": "#0d1117",
        "subtle_bg": "#161b22",
        "pill_bg": "#161b22",
        "ink": "#e6edf3",
        "muted": "#8d96a0",
        "subtle": "#6e7681",
        "border": "#30363d",
        "divider": "#212830",
        "wire": "#484f58",
        "star_hi": "#d29922",
        "live": "#3fb950",
        "bar_base": "#30363d",
        "bar_mid": "#6e7681",
        "bar_hi": "#e6edf3",
    },
}

SERIF = "\"Songti SC\", \"STSong\", \"Noto Serif CJK SC\", Georgia, \"Times New Roman\", serif"
SANS = "-apple-system, BlinkMacSystemFont, \"PingFang SC\", \"Hiragino Sans GB\", \"Segoe UI\", \"Helvetica Neue\", sans-serif"
MONO = "ui-monospace, \"SFMono-Regular\", Menlo, Monaco, Consolas, monospace"

# Crisp 16x16 GitHub Octicon vector paths (scaled to 12x12 inside cards)
ICON_STAR = (
    "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 "
    ".416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 "
    "12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 "
    "6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z"
)
ICON_FORK = (
    "M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878"
    "a2.25 2.25 0 1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128"
    "a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878"
    "a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 "
    "1.5 0Zm6.75.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 "
    "0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z"
)
ICON_COMMIT = (
    "M11.93 8.5a4.002 4.002 0 0 1-7.86 0H.75a.75.75 0 0 1 0-1.5h3.32"
    "a4.002 4.002 0 0 1 7.86 0h3.32a.75.75 0 0 1 0 1.5Zm-1.43-.75"
    "a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0Z"
)


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def approx_text_px(text: str, font_size: float, mono: bool = False) -> float:
    total = 0.0
    for ch in text:
        if ord(ch) > 127:
            total += font_size * 1.02
        elif mono:
            total += font_size * 0.61
        elif ch in "ilI1.,·/| ":
            total += font_size * 0.34
        elif ch in "MW@#":
            total += font_size * 0.82
        else:
            total += font_size * 0.56
    return total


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

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="214" viewBox="0 0 860 214" role="img" aria-label="{display_name} — {tagline}">
  <title>{display_name} — {tagline}</title>
  <style>
    .kicker {{ font-family: {MONO}; font-size: 10px; letter-spacing: 1.6px; fill: {t['subtle']}; }}
    .title {{ font-family: {SERIF}; font-size: 40px; font-weight: 600; letter-spacing: 0.4px; fill: {t['ink']}; }}
    .quote {{ font-family: {SERIF}; font-size: 16.5px; font-style: italic; letter-spacing: 0.3px; fill: {t['muted']}; }}
    .sub {{ font-family: {SANS}; font-size: 12px; letter-spacing: 0.8px; fill: {t['subtle']}; }}
    .micro {{ font-family: {MONO}; font-size: 9px; letter-spacing: 1.2px; fill: {t['subtle']}; }}

    .sway-a {{ transform-origin: 604px 44px; animation: swayA 8.4s ease-in-out infinite; }}
    .sway-b {{ transform-origin: 694px 44px; animation: swayB 9.8s ease-in-out infinite; }}
    .sway-c {{ transform-origin: 780px 44px; animation: swayC 7.6s ease-in-out infinite; }}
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
      50% {{ opacity: 0.65; }}
    }}
    @keyframes spark {{
      0%, 100% {{ opacity: 0.16; }}
      50% {{ opacity: 0.72; }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .sway-a, .sway-b, .sway-c, .twinkle, .spark-1, .spark-2 {{ animation: none; }}
    }}
  </style>

  <defs>
    <clipPath id="hero-clip">
      <rect x="0.5" y="0.5" width="859" height="213" rx="10"/>
    </clipPath>
  </defs>

  <!-- Native GitHub surface frame -->
  <rect x="0.5" y="0.5" width="859" height="213" rx="10" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
  <!-- Quiet monochrome right gallery alcove -->
  <rect x="530" y="0.5" width="329.5" height="213" fill="{t['subtle_bg']}" clip-path="url(#hero-clip)"/>
  <line x1="530" y1="0.5" x2="530" y2="213.5" stroke="{t['divider']}" stroke-width="1"/>

  <!-- Subtle darkroom corner crop marks -->
  <g stroke="{t['subtle']}" stroke-width="1" stroke-opacity="0.55" fill="none">
    <path d="M 16 25 L 16 16 L 25 16"/>
    <path d="M 835 16 L 844 16 L 844 25"/>
    <path d="M 16 189 L 16 198 L 25 198"/>
    <path d="M 835 198 L 844 198 L 844 189"/>
  </g>

  <!-- Left editorial typography -->
  <text x="38" y="47" class="kicker">{kicker}</text>
  <text x="38" y="101" class="title">{display_name}</text>
  <text x="38" y="135" class="quote">{quote}</text>

  <line x1="38" y1="160" x2="490" y2="160" stroke="{t['divider']}" stroke-width="1"/>
  <text x="38" y="182" class="sub">{subtitle}</text>

  <!-- Right suspended monochrome gallery mobile -->
  <g>
    <line x1="560" y1="44" x2="824" y2="44" stroke="{t['wire']}" stroke-width="1"/>
    <circle cx="560" cy="44" r="2.2" fill="{t['ink']}" opacity="0.65"/>
    <circle cx="824" cy="44" r="2.2" fill="{t['ink']}" opacity="0.65"/>

    <!-- Ambient quiet micro-stars -->
    <path class="spark-1" d="M 650 69 L 651.3 72.7 L 655 74 L 651.3 75.3 L 650 79 L 648.7 75.3 L 645 74 L 648.7 72.7 Z" fill="{t['star_hi']}"/>
    <path class="spark-2" d="M 740 155 L 741.1 157.9 L 744 159 L 741.1 160.1 L 740 163 L 738.9 160.1 L 736 159 L 738.9 157.9 Z" fill="{t['subtle']}"/>

    <!-- Charm A: Hanging paper slip (nod to EnCopy) -->
    <g class="sway-a">
      <circle cx="604" cy="44" r="1.5" fill="{t['wire']}"/>
      <line x1="604" y1="44" x2="604" y2="80" stroke="{t['wire']}" stroke-width="1"/>
      <rect x="600" y="77" width="8" height="5" rx="1" fill="{t['muted']}"/>
      <rect x="584" y="81" width="40" height="52" rx="2.5" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
      <line x1="592" y1="95" x2="616" y2="95" stroke="{t['muted']}" stroke-width="1.1" stroke-linecap="round"/>
      <line x1="592" y1="104" x2="611" y2="104" stroke="{t['subtle']}" stroke-width="1" stroke-linecap="round" opacity="0.75"/>
      <line x1="592" y1="113" x2="614" y2="113" stroke="{t['subtle']}" stroke-width="1" stroke-linecap="round" opacity="0.55"/>
      <circle cx="604" cy="124" r="1.5" fill="{t['star_hi']}" opacity="0.85"/>
    </g>

    <!-- Charm B: Suspended four-point star (center focal) -->
    <g class="sway-b">
      <circle cx="694" cy="44" r="1.5" fill="{t['wire']}"/>
      <line x1="694" y1="44" x2="694" y2="104" stroke="{t['wire']}" stroke-width="1"/>
      <circle class="twinkle" cx="694" cy="124" r="24" fill="none" stroke="{t['star_hi']}" stroke-width="0.9" stroke-dasharray="2 3"/>
      <circle class="twinkle" cx="694" cy="124" r="15" fill="{t['star_hi']}" opacity="0.14"/>
      <path d="M 694 104 L 697.8 120.2 L 714 124 L 697.8 127.8 L 694 144 L 690.2 127.8 L 674 124 L 690.2 120.2 Z" fill="{t['ink']}"/>
      <circle cx="694" cy="124" r="2.3" fill="{t['star_hi']}"/>
    </g>

    <!-- Charm C: Miniature gallery frame (nod to EnWallPaper & 遠山江浸月) -->
    <g class="sway-c">
      <circle cx="780" cy="44" r="1.5" fill="{t['wire']}"/>
      <line x1="780" y1="44" x2="780" y2="76" stroke="{t['wire']}" stroke-width="1"/>
      <rect x="758" y="76" width="44" height="56" rx="2" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
      <rect x="765" y="83" width="30" height="36" fill="{t['subtle_bg']}" stroke="{t['divider']}" stroke-width="0.8"/>
      <circle cx="787" cy="92" r="3" fill="{t['star_hi']}" opacity="0.8"/>
      <path d="M 765 114 L 774 103 L 782 110 L 788 105 L 795 114 Z" fill="{t['muted']}" opacity="0.45"/>
      <line x1="771" y1="125" x2="789" y2="125" stroke="{t['subtle']}" stroke-width="1" opacity="0.65"/>
    </g>

    <text x="694" y="182" text-anchor="middle" class="micro">NO. 01 — ARCHIVAL EDITION</text>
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

    stars = int((repo_meta or {}).get("stargazerCount") or 0)
    forks = int((repo_meta or {}).get("forkCount") or 0)
    commits = int(
        (((repo_meta or {}).get("defaultBranchRef") or {}).get("target") or {})
        .get("history", {})
        .get("totalCount")
        or 0
    )
    release = ((repo_meta or {}).get("latestRelease") or {}).get("tagName")
    pushed_at = (repo_meta or {}).get("pushedAt")
    has_site = bool(((repo_meta or {}).get("homepageUrl") or "").strip())

    lang_label = item.get("lang_label") or ((repo_meta or {}).get("primaryLanguage") or {}).get("name") or ""
    lang_color = item.get("lang_color") or ((repo_meta or {}).get("primaryLanguage") or {}).get("color") or t["subtle"]

    freshness_label, is_recent = ("", False)
    if pushed_at:
        freshness_label, is_recent = format_freshness(pushed_at, now, lang)
    freshness_esc = esc(freshness_label)

    # Top-right badges: crisp release pill + subtle site tag
    top_right_elems: list[str] = []
    right_cursor = 400.0
    if release:
        pill_w = round(max(44.0, approx_text_px(release, 10.0, mono=True) + 16.0), 1)
        pill_x = round(right_cursor - pill_w, 1)
        top_right_elems.append(
            f'  <rect x="{pill_x}" y="14" width="{pill_w}" height="19" rx="9.5" '
            f'fill="{t["pill_bg"]}" stroke="{t["border"]}" stroke-width="1"/>'
        )
        top_right_elems.append(
            f'  <text x="{round(pill_x + pill_w / 2, 1)}" y="27" text-anchor="middle" class="pill">{esc(release)}</text>'
        )
        right_cursor = pill_x - 10.0
    if has_site:
        top_right_elems.append(
            f'  <text x="{round(right_cursor, 1)}" y="27" text-anchor="end" class="site-hint">site ↗</text>'
        )
    top_right_svg = "\n".join(top_right_elems)

    # Recessed footer metrics row: Language dot + ★ Stars + ⑂ Forks + ⊙ Commits
    metrics: list[str] = []
    cx = 20.0
    cy = 145.0
    text_y = 148.8

    if lang_label:
        metrics.append(f'  <circle cx="{cx + 4:.1f}" cy="{cy:.1f}" r="4" fill="{esc(lang_color)}"/>')
        metrics.append(f'  <text x="{cx + 12:.1f}" y="{text_y}" class="meta-lang">{esc(lang_label)}</text>')
        cx += 12.0 + approx_text_px(lang_label, 11.0, mono=False) + 14.0

    # Stars (always shown)
    star_str = f"{stars:,}"
    star_icon_fill = t["star_hi"] if stars > 0 else t["subtle"]
    star_text_cls = "meta-num-hi" if stars > 0 else "meta-num"
    metrics.append(
        f'  <g transform="translate({cx:.1f}, {cy - 6:.1f}) scale(0.75)">'
        f'<path d="{ICON_STAR}" fill="{star_icon_fill}"/></g>'
    )
    metrics.append(f'  <text x="{cx + 16:.1f}" y="{text_y}" class="{star_text_cls}">{star_str}</text>')
    cx += 16.0 + approx_text_px(star_str, 11.0, mono=True) + 14.0

    # Forks (always shown)
    fork_str = f"{forks:,}"
    fork_icon_fill = t["muted"] if forks > 0 else t["subtle"]
    metrics.append(
        f'  <g transform="translate({cx:.1f}, {cy - 6:.1f}) scale(0.75)">'
        f'<path d="{ICON_FORK}" fill="{fork_icon_fill}"/></g>'
    )
    metrics.append(f'  <text x="{cx + 15:.1f}" y="{text_y}" class="meta-num">{fork_str}</text>')
    cx += 15.0 + approx_text_px(fork_str, 11.0, mono=True) + 14.0

    # Commits (shown when > 0)
    if commits > 0:
        commit_str = f"{commits:,}"
        metrics.append(
            f'  <g transform="translate({cx:.1f}, {cy - 6:.1f}) scale(0.75)">'
            f'<path d="{ICON_COMMIT}" fill="{t["subtle"]}"/></g>'
        )
        metrics.append(f'  <text x="{cx + 17:.1f}" y="{text_y}" class="meta-num">{commit_str}</text>')

    metrics_svg = "\n".join(metrics)

    # Live pulse dot to the left of right-aligned freshness
    fresh_px = approx_text_px(freshness_label, 10.0, mono=True)
    dot_cx = round(400.0 - fresh_px - 9.5, 1)
    pulse_markup = ""
    if is_recent and freshness_label:
        pulse_markup = (
            f'  <circle class="pulse-ring" cx="{dot_cx}" cy="{cy:.1f}" r="4.8" fill="{t["live"]}" opacity="0.22"/>\n'
            f'  <circle cx="{dot_cx}" cy="{cy:.1f}" r="2.5" fill="{t["live"]}"/>'
        )

    title_size = "17" if len(item["repo"]) > 22 else "18.5"
    clip_id = f"clip-{item['slug']}-{theme_name}"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="420" height="166" viewBox="0 0 420 166" role="img" aria-label="{repo_name}">
  <title>{repo_name}</title>
  <style>
    .idx {{ font-family: {MONO}; font-size: 10px; font-weight: 600; letter-spacing: 0.8px; fill: {t['ink']}; }}
    .kicker {{ font-family: {MONO}; font-size: 9.5px; letter-spacing: 1px; fill: {t['subtle']}; }}
    .pill {{ font-family: {MONO}; font-size: 9.5px; font-weight: 500; fill: {t['muted']}; }}
    .site-hint {{ font-family: {MONO}; font-size: 9.5px; fill: {t['subtle']}; }}
    .title {{ font-family: {SERIF}; font-size: {title_size}px; font-weight: 600; letter-spacing: 0.2px; fill: {t['ink']}; }}
    .desc {{ font-family: {SANS}; font-size: 12.5px; fill: {t['muted']}; }}
    .meta-lang {{ font-family: {SANS}; font-size: 11px; fill: {t['muted']}; }}
    .meta-num {{ font-family: {MONO}; font-size: 11px; fill: {t['muted']}; }}
    .meta-num-hi {{ font-family: {MONO}; font-size: 11px; font-weight: 600; fill: {t['ink']}; }}
    .fresh {{ font-family: {MONO}; font-size: 10px; fill: {t['subtle']}; }}

    .pulse-ring {{ transform-origin: {dot_cx}px {cy:.1f}px; animation: pulseRing 3.6s ease-in-out infinite; }}
    @keyframes pulseRing {{
      0%, 100% {{ opacity: 0.16; transform: scale(0.85); }}
      50% {{ opacity: 0.45; transform: scale(1.25); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .pulse-ring {{ animation: none; }}
    }}
  </style>

  <defs>
    <clipPath id="{clip_id}">
      <rect x="0.5" y="0.5" width="419" height="165" rx="10"/>
    </clipPath>
  </defs>

  <!-- Native GitHub card container -->
  <rect x="0.5" y="0.5" width="419" height="165" rx="10" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>

  <!-- Recessed bottom metrics band -->
  <rect x="0.5" y="124" width="419" height="41.5" fill="{t['subtle_bg']}" clip-path="url(#{clip_id})"/>
  <line x1="1" y1="124" x2="419" y2="124" stroke="{t['divider']}" stroke-width="1"/>
  <!-- Outer border crisp re-stroke over clip -->
  <rect x="0.5" y="0.5" width="419" height="165" rx="10" fill="none" stroke="{t['border']}" stroke-width="1"/>

  <!-- Top row: index + kicker | release pill & site hint -->
  <text x="20" y="27" class="idx">{index}</text>
  <text x="40" y="27" class="kicker">{kicker}</text>
{top_right_svg}

  <!-- Title & description -->
  <text x="20" y="58" class="title">{repo_name}</text>
  <text x="20" y="84" class="desc">{line1}</text>
  <text x="20" y="103" class="desc">{line2}</text>

  <!-- Live repository metrics strip -->
{metrics_svg}
{pulse_markup}
  <text x="400" y="148.8" text-anchor="end" class="fresh">{freshness_esc}</text>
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

    bars: list[str] = []
    n_weeks = len(weekly)
    start_x = 28.0
    step = 16.0
    baseline_y = 98.0
    max_h = 50.0
    for i, (_, count) in enumerate(weekly):
        x = round(start_x + i * step, 1)
        is_tail = i >= n_weeks - 4
        if count == 0:
            bars.append(
                f'  <rect x="{x}" y="{baseline_y - 2}" width="7" height="2" rx="1" fill="{t["divider"]}"/>'
            )
        else:
            ratio = math.sqrt(count / max_wk)
            h = max(4.5, round(ratio * max_h, 1))
            y = round(baseline_y - h, 1)
            if is_tail:
                fill = t["bar_hi"]
                opacity = "0.92"
            elif ratio >= 0.72:
                fill = t["bar_hi"]
                opacity = "0.8"
            else:
                fill = t["bar_mid"]
                opacity = "0.65"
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

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="150" viewBox="0 0 860 150" role="img" aria-label="GitHub Activity Rhythm">
  <title>GitHub Activity Rhythm</title>
  <style>
    .kicker {{ font-family: {MONO}; font-size: 9.5px; font-weight: 600; letter-spacing: 1.3px; fill: {t['ink']}; }}
    .micro {{ font-family: {MONO}; font-size: 9.5px; letter-spacing: 0.5px; fill: {t['subtle']}; }}
    .label {{ font-family: {SANS}; font-size: 10.5px; letter-spacing: 0.5px; fill: {t['subtle']}; }}
    .val {{ font-family: {SERIF}; font-size: 22px; font-weight: 600; fill: {t['ink']}; }}
    .ship {{ font-family: {MONO}; font-size: {ship_font_size}px; font-weight: 600; fill: {t['ink']}; }}
    .foot {{ font-family: {MONO}; font-size: 9px; letter-spacing: 0.9px; fill: {t['subtle']}; }}

    .live-ring {{ transform-origin: 650px 97.5px; animation: livePulse 3.6s ease-in-out infinite; }}
    @keyframes livePulse {{
      0%, 100% {{ opacity: 0.16; transform: scale(0.85); }}
      50% {{ opacity: 0.48; transform: scale(1.3); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .live-ring {{ animation: none; }}
    }}
  </style>

  <defs>
    <clipPath id="pulse-clip-{theme_name}">
      <rect x="0.5" y="0.5" width="859" height="149" rx="10"/>
    </clipPath>
  </defs>

  <!-- Native GitHub surface frame -->
  <rect x="0.5" y="0.5" width="859" height="149" rx="10" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
  <!-- Recessed footer strip -->
  <rect x="0.5" y="122" width="859" height="27.5" fill="{t['subtle_bg']}" clip-path="url(#pulse-clip-{theme_name})"/>
  <line x1="1" y1="122" x2="859" y2="122" stroke="{t['divider']}" stroke-width="1"/>
  <rect x="0.5" y="0.5" width="859" height="149" rx="10" fill="none" stroke="{t['border']}" stroke-width="1"/>

  <!-- Left: 26-week monochrome cadence ruler -->
  <text x="28" y="29" class="kicker">{esc(chart_title)}</text>
  <text x="435" y="29" text-anchor="end" class="micro">{esc(peak_text)}</text>
  <line x1="28" y1="98.5" x2="435" y2="98.5" stroke="{t['divider']}" stroke-width="1"/>
{bars_svg}
  <text x="28" y="113" class="micro">{esc(start_label)}</text>
  <text x="435" y="113" text-anchor="end" class="micro">{esc(now_text)}</text>

  <!-- Center divider -->
  <line x1="460" y1="18" x2="460" y2="112" stroke="{t['divider']}" stroke-width="1"/>

  <!-- Right: 2x2 metrics -->
  <text x="484" y="29" class="label">{esc(l_repos)}</text>
  <text x="484" y="55" class="val">{orig_count}</text>

  <text x="644" y="29" class="label">{esc(l_stars)}</text>
  <text x="644" y="55" class="val">{total_stars}</text>

  <text x="484" y="81" class="label">{esc(l_contribs)}</text>
  <text x="484" y="106" class="val">{year_contribs}</text>

  <text x="644" y="81" class="label">{esc(l_ship)}</text>
  <circle class="live-ring" cx="650" cy="97.5" r="5" fill="{t['live']}" opacity="0.22"/>
  <circle cx="650" cy="97.5" r="2.6" fill="{t['live']}"/>
  <text x="662" y="101.5" class="ship">{latest_ship}</text>

  <!-- Footer timestamp -->
  <text x="832" y="139" text-anchor="end" class="foot">{esc(footer)}</text>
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

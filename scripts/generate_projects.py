#!/usr/bin/env python3
"""
Automatic GitHub Project Card Generator for Om-kumar-pandey/OM-KUMAR-PANDEY.

- Zero external dependencies (pure Python 3 standard library).
- Preserves manually curated featured projects (BuildBid, EduVision, SkillBarter)
  in their exact pinned order without overwriting their custom SVGs or descriptions.
- Renders the clean refined layout:
    1. Large, bold title SVG banner (no description inside banner).
    2. Colorful dark/light-aware official technology icons below the banner.
    3. Concise verified project description below the icons.
    4. Explore Repository link (plus Live Demo link only if verified).
- Discovers newly created eligible public repositories via GitHub REST API.
- Updates ONLY the content inside <!-- PROJECTS:START --> ... <!-- PROJECTS:END -->
  in README.md.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import os
import re
import textwrap
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

START_MARKER = "<!-- PROJECTS:START -->"
END_MARKER = "<!-- PROJECTS:END -->"

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "scripts" / "featured_projects.json"
README_PATH = ROOT / "README.md"
PROJECTS_DIR = ROOT / "assets" / "projects"

SKILL_ICONS_BASE = "https://raw.githubusercontent.com/tandpfun/skill-icons/main/icons"

# Direct GitHub-hosted colorful official technology icons (all verified 200 OK).
# Dark/light entries adapt cleanly to both GitHub themes.
TECH_ICON_MAP: dict[str, dict[str, str]] = {
    "C++": {"alt": "C++", "src": f"{SKILL_ICONS_BASE}/CPP.svg"},
    "C": {"alt": "C", "src": f"{SKILL_ICONS_BASE}/C.svg"},
    "Java": {
        "alt": "Java",
        "dark": f"{SKILL_ICONS_BASE}/Java-Dark.svg",
        "light": f"{SKILL_ICONS_BASE}/Java-Light.svg",
    },
    "Spring Boot": {
        "alt": "Spring Boot",
        "dark": f"{SKILL_ICONS_BASE}/Spring-Dark.svg",
        "light": f"{SKILL_ICONS_BASE}/Spring-Light.svg",
    },
    "Python": {
        "alt": "Python",
        "dark": f"{SKILL_ICONS_BASE}/Python-Dark.svg",
        "light": f"{SKILL_ICONS_BASE}/Python-Light.svg",
    },
    "JavaScript": {"alt": "JavaScript", "src": f"{SKILL_ICONS_BASE}/JavaScript.svg"},
    "TypeScript": {"alt": "TypeScript", "src": f"{SKILL_ICONS_BASE}/TypeScript.svg"},
    "HTML5": {"alt": "HTML5", "src": f"{SKILL_ICONS_BASE}/HTML.svg"},
    "HTML": {"alt": "HTML5", "src": f"{SKILL_ICONS_BASE}/HTML.svg"},
    "CSS3": {"alt": "CSS3", "src": f"{SKILL_ICONS_BASE}/CSS.svg"},
    "CSS": {"alt": "CSS3", "src": f"{SKILL_ICONS_BASE}/CSS.svg"},
    "React": {
        "alt": "React",
        "dark": f"{SKILL_ICONS_BASE}/React-Dark.svg",
        "light": f"{SKILL_ICONS_BASE}/React-Light.svg",
    },
    "Next.js": {
        "alt": "Next.js",
        "dark": f"{SKILL_ICONS_BASE}/NextJS-Dark.svg",
        "light": f"{SKILL_ICONS_BASE}/NextJS-Light.svg",
    },
    "Tailwind CSS": {
        "alt": "Tailwind CSS",
        "dark": f"{SKILL_ICONS_BASE}/TailwindCSS-Dark.svg",
        "light": f"{SKILL_ICONS_BASE}/TailwindCSS-Light.svg",
    },
    "Node.js": {
        "alt": "Node.js",
        "dark": f"{SKILL_ICONS_BASE}/NodeJS-Dark.svg",
        "light": f"{SKILL_ICONS_BASE}/NodeJS-Light.svg",
    },
    "MySQL": {
        "alt": "MySQL",
        "dark": f"{SKILL_ICONS_BASE}/MySQL-Dark.svg",
        "light": f"{SKILL_ICONS_BASE}/MySQL-Light.svg",
    },
    "PostgreSQL": {
        "alt": "PostgreSQL",
        "dark": f"{SKILL_ICONS_BASE}/PostgreSQL-Dark.svg",
        "light": f"{SKILL_ICONS_BASE}/PostgreSQL-Light.svg",
    },
    "MongoDB": {"alt": "MongoDB", "src": f"{SKILL_ICONS_BASE}/MongoDB.svg"},
    "Docker": {"alt": "Docker", "src": f"{SKILL_ICONS_BASE}/Docker.svg"},
    "Dockerfile": {"alt": "Docker", "src": f"{SKILL_ICONS_BASE}/Docker.svg"},
    "Git": {"alt": "Git", "src": f"{SKILL_ICONS_BASE}/Git.svg"},
    "GitHub": {
        "alt": "GitHub",
        "dark": f"{SKILL_ICONS_BASE}/Github-Dark.svg",
        "light": f"{SKILL_ICONS_BASE}/Github-Light.svg",
    },
    "Kotlin": {
        "alt": "Kotlin",
        "dark": f"{SKILL_ICONS_BASE}/Kotlin-Dark.svg",
        "light": f"{SKILL_ICONS_BASE}/Kotlin-Light.svg",
    },
    "Go": {"alt": "Go", "src": f"{SKILL_ICONS_BASE}/GoLang.svg"},
    "Rust": {"alt": "Rust", "src": f"{SKILL_ICONS_BASE}/Rust.svg"},
    "Shell": {
        "alt": "Bash",
        "dark": f"{SKILL_ICONS_BASE}/Bash-Dark.svg",
        "light": f"{SKILL_ICONS_BASE}/Bash-Light.svg",
    },
}

# Exact curated display metadata matching the refined README layout so automated
# runs NEVER overwrite curated descriptions, role labels, or accent colors.
CURATED_DISPLAY_OVERRIDES: dict[str, dict[str, Any]] = {
    "buildbid": {
        "description_html": (
            "<strong>Primary Project · Construction Tech</strong> — A construction planning, "
            "cost estimation, contractor bidding, professional hiring, and material marketplace "
            "platform built to simplify procurement, quotations, orders, and project tracking. "
            "<em>(AI-assisted planning is proposed on the roadmap and is not yet implemented.)</em>"
        ),
        "role_label": "Role:",
        "role_text": "Led the majority of development and contributed extensively to core technical implementation.",
        "button_color": "0891B2",
        "img_alt": "BuildBid — Primary Featured Project",
        "icon_size": 24,
    },
    "eduvision": {
        "description_html": (
            "A centralized AICTE dashboard for tracking institution-related complaints across "
            "the Regulation Bureau, PGRC, and other cells. It brings case status, ownership, "
            "action history, and reports together, while flagging potential overlaps and "
            "deadline risks to help officials coordinate effectively and resolve grievances "
            "on time."
        ),
        "role_label": None,
        "role_text": None,
        "button_color": "7C3AED",
        "img_alt": "EduVision – Complaint Monitoring Portal",
        "icon_size": 22,
    },
    "skillbarter": {
        "description_html": (
            "A collaborative student skill-exchange platform where peers swap skills through "
            "direct barters or skill credits, featuring scheduling, verified profiles, and "
            "JARVIS — a Gemini-powered AI learning assistant."
        ),
        "role_label": "My Contributions:",
        "role_text": "Frontend development, structural & strategic planning, social media marketing, and team collaboration.",
        "button_color": "059669",
        "img_alt": "SkillBarter",
        "icon_size": 22,
    },
}

ACCENT_PALETTES = [
    {
        "dark_bg1": "#050C18", "dark_bg2": "#0B162B",
        "dark_ban1": "#0D1A32", "dark_ban2": "#081325",
        "dark_accent": "#22D3EE", "dark_accent2": "#38BDF8",
        "dark_word1": "#FFFFFF", "dark_word2": "#E0F7FF", "dark_word3": "#7DD3FC",
        "dark_glow": "#06B6D4", "dark_chip_bg": "#082032",
        "light_bg1": "#FFFFFF", "light_bg2": "#F2F8FF",
        "light_ban1": "#EBF5FF", "light_ban2": "#DCEBFA",
        "light_accent": "#0891B2", "light_accent2": "#0284C7",
        "light_word1": "#0F172A", "light_word2": "#0C3B66", "light_word3": "#0284C7",
        "light_chip_bg": "#E0F2FE", "button_color": "0891B2",
    },
    {
        "dark_bg1": "#060B18", "dark_bg2": "#0D1428",
        "dark_ban1": "#111A36", "dark_ban2": "#091326",
        "dark_accent": "#A78BFA", "dark_accent2": "#7C3AED",
        "dark_word1": "#FFFFFF", "dark_word2": "#EDE9FE", "dark_word3": "#C4B5FD",
        "dark_glow": "#7C3AED", "dark_chip_bg": "#181F44",
        "light_bg1": "#FFFFFF", "light_bg2": "#F5F7FF",
        "light_ban1": "#EEF2FF", "light_ban2": "#E0E7FF",
        "light_accent": "#7C3AED", "light_accent2": "#6366F1",
        "light_word1": "#0F172A", "light_word2": "#312E81", "light_word3": "#6D28D9",
        "light_chip_bg": "#F3E8FF", "button_color": "7C3AED",
    },
    {
        "dark_bg1": "#051018", "dark_bg2": "#071B24",
        "dark_ban1": "#072227", "dark_ban2": "#0A192D",
        "dark_accent": "#34D399", "dark_accent2": "#22D3EE",
        "dark_word1": "#FFFFFF", "dark_word2": "#D1FAE5", "dark_word3": "#6EE7B7",
        "dark_glow": "#10B981", "dark_chip_bg": "#062826",
        "light_bg1": "#FFFFFF", "light_bg2": "#F2FBF7",
        "light_ban1": "#ECFDF5", "light_ban2": "#E0F2FE",
        "light_accent": "#059669", "light_accent2": "#0891B2",
        "light_word1": "#0F172A", "light_word2": "#065F46", "light_word3": "#059669",
        "light_chip_bg": "#ECFDF5", "button_color": "059669",
    },
]


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "project"


def xml_esc(text: str) -> str:
    return html.escape(text, quote=True)


def github_get_json(url: str, token: str | None = None) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "OM-KUMAR-PANDEY-Profile-Generator/2.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_public_repos(username: str, token: str | None = None) -> list[dict[str, Any]]:
    repos: list[dict[str, Any]] = []
    page = 1
    while True:
        url = (
            f"https://api.github.com/users/{username}/repos"
            f"?per_page=100&type=owner&sort=updated&page={page}"
        )
        batch = github_get_json(url, token)
        if not isinstance(batch, list) or not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def fetch_repo_languages(owner: str, repo_name: str, token: str | None = None) -> list[str]:
    try:
        data = github_get_json(
            f"https://api.github.com/repos/{owner}/{repo_name}/languages",
            token,
        )
        if isinstance(data, dict):
            return [lang for lang, _ in sorted(data.items(), key=lambda x: -x[1])]
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        pass
    return []


def extract_readme_summary(owner: str, repo_name: str, token: str | None = None) -> str:
    """Extract the first concise plain-text paragraph from a repo's README."""
    try:
        data = github_get_json(
            f"https://api.github.com/repos/{owner}/{repo_name}/readme",
            token,
        )
        raw_b64 = data.get("content", "")
        if not raw_b64:
            return ""
        text = base64.b64decode(raw_b64).decode("utf-8", errors="ignore")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
        return ""

    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)

    for block in re.split(r"\n\s*\n", text):
        cleaned_lines = []
        for line in block.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith(("#", ">", "|", "<", "-", "*", "![")):
                continue
            cleaned_lines.append(stripped)
        candidate = " ".join(cleaned_lines)
        candidate = re.sub(r"[*_`]+", "", candidate)
        candidate = re.sub(r"\s+", " ", candidate).strip()
        if len(candidate) >= 30:
            return candidate
    return ""


def truncate_description(text: str, max_len: int = 240) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= max_len:
        return cleaned
    return textwrap.shorten(cleaned, width=max_len, placeholder="…")


def infer_category(repo: dict[str, Any], languages: list[str]) -> str:
    topics = " ".join(repo.get("topics") or []).lower()
    desc = (repo.get("description") or "").lower()
    combined = f"{topics} {desc}"

    if any(k in combined for k in ("ai", "ml", "machine learning", "llm", "gemini", "openai")):
        return "AI · Software"
    if any(k in combined for k in ("dashboard", "analytics", "portal", "monitoring")):
        return "Web Platform"
    if any(k in combined for k in ("api", "backend", "spring", "fastapi", "express")):
        return "Backend API"
    if any(k in combined for k in ("android", "flutter", "mobile", "react native")):
        return "Mobile App"
    if any(k in combined for k in ("cli", "tool", "automation", "script")):
        return "Developer Tool"
    if any(lang in ("HTML", "CSS", "JavaScript", "TypeScript") for lang in languages):
        return "Web Application"
    if languages:
        return f"{languages[0]} Project"
    return "Software Project"


def normalize_tech_stack(languages: list[str], fallback_lang: str | None = None) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    candidates = list(languages)
    if fallback_lang and fallback_lang not in candidates:
        candidates.append(fallback_lang)

    for lang in candidates:
        mapped = {
            "HTML": "HTML5",
            "CSS": "CSS3",
            "Dockerfile": "Docker",
        }.get(lang, lang)
        if mapped in TECH_ICON_MAP and mapped not in seen:
            seen.add(mapped)
            result.append(mapped)
    return result[:7]


def compute_title_font_size(title: str) -> int:
    """Scale bold banner title cleanly inside 584px width without clipping."""
    n = len(title)
    if n <= 9:
        return 76
    if n <= 11:
        return 70
    if n <= 14:
        return 58
    if n <= 18:
        return 48
    return 40


def render_svg_card(project: dict[str, Any], theme: str, palette_idx: int) -> str:
    """Generate a clean 584x248 dark or light SVG banner with ONLY a large bold title + visual."""
    pal = ACCENT_PALETTES[palette_idx % len(ACCENT_PALETTES)]
    is_dark = theme == "dark"
    p = "dark" if is_dark else "light"

    bg1 = pal[f"{p}_bg1"]
    bg2 = pal[f"{p}_bg2"]
    ban1 = pal[f"{p}_ban1"]
    ban2 = pal[f"{p}_ban2"]
    accent = pal[f"{p}_accent"]
    accent2 = pal[f"{p}_accent2"]
    word1 = pal[f"{p}_word1"]
    word2 = pal[f"{p}_word2"]
    word3 = pal[f"{p}_word3"]
    chip_bg = pal[f"{p}_chip_bg"]
    border = "#1E293B" if is_dark else "#CBD5E1"
    banner_border = "#1E3A5F" if is_dark else "#CBD5E1"
    tile_bg = "#0B1328" if is_dark else "#FFFFFF"
    bar_track = "#1E293B" if is_dark else "#E2E8F0"
    muted = "#334155" if is_dark else "#CBD5E1"
    glow_color = pal["dark_glow"] if is_dark else "#0F172A"
    glow_opacity = "0.52" if is_dark else "0.14"

    raw_title = project["title"].strip()
    display_title = raw_title if len(raw_title) <= 22 else raw_title[:20].rstrip() + "…"
    font_size = compute_title_font_size(display_title)
    title_y = 198 if font_size >= 60 else 192
    uid = f"{project['slug']}-{'d' if is_dark else 'l'}"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 584 248" width="100%" role="img" aria-labelledby="{uid}-t">
  <title id="{uid}-t">{xml_esc(raw_title)} ({theme.title()} Theme)</title>

  <defs>
    <linearGradient id="{uid}-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{bg1}"/>
      <stop offset="100%" stop-color="{bg2}"/>
    </linearGradient>
    <linearGradient id="{uid}-ban" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{ban1}"/>
      <stop offset="100%" stop-color="{ban2}"/>
    </linearGradient>
    <linearGradient id="{uid}-top" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{accent}"/>
      <stop offset="65%" stop-color="{accent2}"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0.45"/>
    </linearGradient>
    <linearGradient id="{uid}-word" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{word1}"/>
      <stop offset="70%" stop-color="{word2}"/>
      <stop offset="100%" stop-color="{word3}"/>
    </linearGradient>
    <filter id="{uid}-glow" x="-10%" y="-35%" width="120%" height="170%">
      <feDropShadow dx="0" dy="0" stdDeviation="6" flood-color="{glow_color}" flood-opacity="{glow_opacity}"/>
    </filter>
    <pattern id="{uid}-grid" width="22" height="22" patternUnits="userSpaceOnUse">
      <path d="M 22 0 L 0 0 0 22" fill="none" stroke="{accent}" stroke-width="0.5" stroke-opacity="0.14"/>
    </pattern>
    <clipPath id="{uid}-clip">
      <rect x="1" y="1" width="582" height="246" rx="16"/>
    </clipPath>
    <clipPath id="{uid}-bclip">
      <rect x="14" y="14" width="556" height="98" rx="12"/>
    </clipPath>
    <style>
      .sans {{ font-family: 'Segoe UI', 'Inter', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Arial, sans-serif; }}
    </style>
  </defs>

  <g clip-path="url(#{uid}-clip)">
    <rect x="0" y="0" width="584" height="248" fill="url(#{uid}-bg)"/>
    <rect x="0" y="0" width="584" height="4" fill="url(#{uid}-top)"/>
  </g>
  <rect x="1" y="1" width="582" height="246" rx="16" fill="none" stroke="{border}" stroke-width="1.3"/>

  <g clip-path="url(#{uid}-bclip)">
    <rect x="14" y="14" width="556" height="98" fill="url(#{uid}-ban)"/>
    <rect x="14" y="14" width="556" height="98" fill="url(#{uid}-grid)"/>

    <g transform="translate(82, 34)">
      <rect x="0" y="0" width="58" height="58" rx="14" fill="{chip_bg}" stroke="{accent}" stroke-width="1.5"/>
      <polyline points="21,21 13,29 21,37" fill="none" stroke="{accent}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
      <polyline points="37,21 45,29 37,37" fill="none" stroke="{accent2}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
      <line x1="31" y1="18" x2="27" y2="40" stroke="{word1}" stroke-width="2" stroke-linecap="round" opacity="0.85"/>
    </g>

    <g transform="translate(168, 33)">
      <rect x="0" y="0" width="144" height="60" rx="10" fill="{tile_bg}" fill-opacity="0.92" stroke="{banner_border}" stroke-width="1"/>
      <circle cx="18" cy="18" r="3.5" fill="{accent}"/>
      <circle cx="30" cy="18" r="3.5" fill="{accent2}" opacity="0.8"/>
      <circle cx="42" cy="18" r="3.5" fill="{muted}"/>
      <rect x="14" y="31" width="114" height="6" rx="3" fill="{bar_track}"/>
      <rect x="14" y="31" width="84" height="6" rx="3" fill="{accent}"/>
      <rect x="14" y="44" width="114" height="6" rx="3" fill="{bar_track}"/>
      <rect x="14" y="44" width="56" height="6" rx="3" fill="{accent2}"/>

      <rect x="160" y="0" width="174" height="60" rx="10" fill="{tile_bg}" fill-opacity="0.92" stroke="{banner_border}" stroke-width="1"/>
      <rect x="176" y="36" width="16" height="12" rx="2.5" fill="{accent2}"/>
      <rect x="200" y="26" width="16" height="22" rx="2.5" fill="{accent}"/>
      <rect x="224" y="16" width="16" height="32" rx="2.5" fill="{accent2}"/>
      <rect x="248" y="22" width="16" height="26" rx="2.5" fill="{accent}"/>
      <rect x="272" y="30" width="16" height="18" rx="2.5" fill="{accent2}"/>
      <rect x="296" y="20" width="16" height="28" rx="2.5" fill="{accent}"/>
    </g>
  </g>
  <rect x="14" y="14" width="556" height="98" rx="12" fill="none" stroke="{banner_border}" stroke-width="0.9"/>

  <text x="292" y="{title_y}" text-anchor="middle" class="sans" font-size="{font_size}" font-weight="900" fill="url(#{uid}-word)" letter-spacing="-1.5" filter="url(#{uid}-glow)">{xml_esc(display_title)}</text>
  <rect x="218" y="216" width="148" height="4.5" rx="2.25" fill="url(#{uid}-top)"/>
</svg>
"""


def render_tech_icon_html(tech_name: str, size: int = 22) -> str:
    info = TECH_ICON_MAP.get(tech_name)
    if not info:
        return ""
    alt = xml_esc(info["alt"])
    if "dark" in info and "light" in info:
        dark_u = xml_esc(info["dark"])
        light_u = xml_esc(info["light"])
        return (
            f'<picture>'
            f'<source media="(prefers-color-scheme: dark)" srcset="{dark_u}" />'
            f'<source media="(prefers-color-scheme: light)" srcset="{light_u}" />'
            f'<img alt="{alt}" title="{alt}" src="{dark_u}" width="{size}" height="{size}" align="absmiddle" />'
            f'</picture>'
        )
    src_u = xml_esc(info["src"])
    return (
        f'<img alt="{alt}" title="{alt}" src="{src_u}" '
        f'width="{size}" height="{size}" align="absmiddle" />'
    )


def render_tech_icons_block(tech_stack: list[str], indent: str, size: int = 22) -> str:
    lines = [render_tech_icon_html(t, size=size) for t in tech_stack if t in TECH_ICON_MAP]
    if not lines:
        return ""
    inner = f" &nbsp;\n{indent}  ".join(lines)
    return (
        f'{indent}<p align="left">\n'
        f'{indent}  {inner}\n'
        f'{indent}</p>\n'
    )


def render_action_links(repo_url: str, live_url: str | None, button_color: str = "0891B2") -> str:
    links = [
        f'<a href="{xml_esc(repo_url)}">'
        f'<img alt="Explore Repository" src="https://img.shields.io/badge/Explore%20Repository-%E2%86%97-{button_color}?style=flat-square&amp;labelColor=0B1120&amp;color={button_color}" />'
        f'</a>'
    ]
    if live_url and live_url.startswith(("https://", "http://")):
        links.append(
            f'<a href="{xml_esc(live_url)}">'
            f'<img alt="Live Demo" src="https://img.shields.io/badge/Live%20Demo-%E2%86%97-059669?style=flat-square&amp;labelColor=0B1120&amp;color=059669" />'
            f'</a>'
        )
    return " &nbsp;".join(links)


def get_display_meta(project: dict[str, Any], palette_idx: int = 0) -> dict[str, Any]:
    override = CURATED_DISPLAY_OVERRIDES.get(project["repo"].lower())
    if override:
        return dict(override)

    pal = ACCENT_PALETTES[palette_idx % len(ACCENT_PALETTES)]
    role_note = project.get("role_note")
    return {
        "description_html": xml_esc(truncate_description(project["description"])),
        "role_label": "Role:" if role_note else None,
        "role_text": role_note,
        "button_color": pal["button_color"],
        "img_alt": project["title"],
        "icon_size": 22,
    }


def render_primary_card_block(project: dict[str, Any]) -> str:
    meta = get_display_meta(project, palette_idx=0)
    repo_url = xml_esc(project["repo_url"])
    img_alt = xml_esc(meta["img_alt"])
    dark_src = xml_esc(project["svg_dark"])
    light_src = xml_esc(project["svg_light"])
    tech_block = render_tech_icons_block(project["tech_stack"], indent="      ", size=meta["icon_size"])
    actions_html = render_action_links(
        project["repo_url"],
        project.get("live_url"),
        button_color=meta["button_color"],
    )
    role_block = ""
    if meta.get("role_label") and meta.get("role_text"):
        role_block = (
            f'      <p align="left"><sub><strong>{xml_esc(meta["role_label"])}</strong> '
            f'{xml_esc(meta["role_text"])}</sub></p>\n'
        )

    return (
        '<table width="100%" cellspacing="0" cellpadding="0">\n'
        '  <tr>\n'
        '    <td width="100%" align="left">\n'
        f'      <a href="{repo_url}">\n'
        '        <picture>\n'
        f'          <source media="(prefers-color-scheme: dark)" srcset="{dark_src}" />\n'
        f'          <source media="(prefers-color-scheme: light)" srcset="{light_src}" />\n'
        f'          <img alt="{img_alt}" src="{dark_src}" width="100%" />\n'
        '        </picture>\n'
        '      </a>\n'
        '      <br /><br />\n'
        f'{tech_block}'
        f'      <p align="left">{meta["description_html"]}</p>\n'
        f'{role_block}'
        f'      <p align="left">{actions_html}</p>\n'
        '    </td>\n'
        '  </tr>\n'
        '</table>'
    )


def render_secondary_cell(project: dict[str, Any], palette_idx: int) -> str:
    meta = get_display_meta(project, palette_idx=palette_idx)
    repo_url = xml_esc(project["repo_url"])
    img_alt = xml_esc(meta["img_alt"])
    dark_src = xml_esc(project["svg_dark"])
    light_src = xml_esc(project["svg_light"])
    tech_block = render_tech_icons_block(project["tech_stack"], indent="      ", size=meta["icon_size"])
    actions_html = render_action_links(
        project["repo_url"],
        project.get("live_url"),
        button_color=meta["button_color"],
    )
    role_block = ""
    if meta.get("role_label") and meta.get("role_text"):
        role_block = (
            f'      <p align="left"><sub><strong>{xml_esc(meta["role_label"])}</strong> '
            f'{xml_esc(meta["role_text"])}</sub></p>\n'
        )

    return (
        '    <td width="50%" valign="top">\n'
        f'      <a href="{repo_url}">\n'
        '        <picture>\n'
        f'          <source media="(prefers-color-scheme: dark)" srcset="{dark_src}" />\n'
        f'          <source media="(prefers-color-scheme: light)" srcset="{light_src}" />\n'
        f'          <img alt="{img_alt}" src="{dark_src}" width="100%" />\n'
        '        </picture>\n'
        '      </a>\n'
        '      <br /><br />\n'
        f'{tech_block}'
        f'      <p align="left">{meta["description_html"]}</p>\n'
        f'{role_block}'
        f'      <p align="left">{actions_html}</p>\n'
        '    </td>'
    )


def render_projects_section(projects: list[dict[str, Any]]) -> str:
    primary_list = [p for p in projects if p.get("primary")]
    secondary_list = [p for p in projects if not p.get("primary")]

    blocks: list[str] = []
    for p in primary_list:
        blocks.append(render_primary_card_block(p))

    if secondary_list:
        rows: list[str] = []
        for i in range(0, len(secondary_list), 2):
            left = render_secondary_cell(secondary_list[i], palette_idx=i + 1)
            if i + 1 < len(secondary_list):
                right = render_secondary_cell(secondary_list[i + 1], palette_idx=i + 2)
            else:
                right = '    <td width="50%" valign="top"></td>'
            rows.append(f'  <tr>\n{left}\n{right}\n  </tr>')
        blocks.append(
            '<table width="100%" cellspacing="8" cellpadding="0">\n'
            + "\n".join(rows)
            + "\n</table>"
        )

    return "\n\n".join(blocks)


def discover_new_projects(
    config: dict[str, Any],
    repos: list[dict[str, Any]],
    token: str | None = None,
    fetch_details: bool = True,
) -> list[dict[str, Any]]:
    featured_names = {p["repo"].lower() for p in config["featured"]}
    excluded_names = {n.lower() for n in config.get("excluded_repos", [])}
    excluded_names.add(config.get("profile_repo", "").lower())
    excluded_names.add(config.get("username", "").lower())

    username = config["username"]
    next_index = len(config["featured"]) + 1
    discovered: list[dict[str, Any]] = []
    seen_slugs: set[str] = {p["slug"].lower() for p in config["featured"]}

    eligible_repos = []
    seen_names: set[str] = set()
    for repo in repos:
        name = repo.get("name", "")
        lname = name.lower()
        if not name or lname in seen_names:
            continue
        seen_names.add(lname)
        if lname in featured_names or lname in excluded_names:
            continue
        if repo.get("private") or repo.get("archived") or repo.get("fork"):
            continue
        if (repo.get("size") or 0) <= 0:
            continue
        eligible_repos.append(repo)

    eligible_repos.sort(key=lambda r: (r.get("created_at") or "", r.get("name", "").lower()))

    for repo in eligible_repos:
        name = repo["name"]
        description = (repo.get("description") or "").strip()
        languages: list[str] = []

        if fetch_details:
            languages = fetch_repo_languages(username, name, token)
            if len(description) < 20:
                readme_summary = extract_readme_summary(username, name, token)
                if readme_summary:
                    description = readme_summary
        elif repo.get("language"):
            languages = [repo["language"]]

        if not description and not languages:
            continue
        if not description:
            description = f"Public repository built with {', '.join(languages[:3])}."

        slug = slugify(name)
        if slug in seen_slugs:
            continue
        seen_slugs.add(slug)

        live_url = (repo.get("homepage") or "").strip()
        if not live_url.startswith(("https://", "http://")):
            live_url = None

        category = infer_category(repo, languages)
        discovered.append(
            {
                "repo": name,
                "slug": slug,
                "index": f"{next_index:02d}",
                "title": name,
                "category": category,
                "badge_label": category,
                "role_note": None,
                "primary": False,
                "preserve_svgs": False,
                "svg_dark": f"./assets/projects/{slug}-dark.svg",
                "svg_light": f"./assets/projects/{slug}-light.svg",
                "repo_url": repo.get("html_url") or f"https://github.com/{username}/{name}",
                "live_url": live_url,
                "description": description,
                "tech_stack": normalize_tech_stack(languages, repo.get("language")),
            }
        )
        next_index += 1

    return discovered


def sync_featured_live_urls(
    featured: list[dict[str, Any]],
    repos: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_name = {r.get("name", "").lower(): r for r in repos}
    synced: list[dict[str, Any]] = []
    for item in featured:
        copy = dict(item)
        if not copy.get("live_url"):
            api_repo = by_name.get(copy["repo"].lower())
            homepage = (api_repo.get("homepage") or "").strip() if api_repo else ""
            if homepage.startswith(("https://", "http://")):
                copy["live_url"] = homepage
        synced.append(copy)
    return synced


def update_readme(readme_text: str, generated_block: str) -> str:
    if START_MARKER not in readme_text or END_MARKER not in readme_text:
        raise ValueError(
            f"README.md is missing required markers: {START_MARKER} and {END_MARKER}"
        )
    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        flags=re.S,
    )
    replacement = f"{START_MARKER}\n\n{generated_block}\n\n{END_MARKER}"
    updated, count = pattern.subn(lambda _: replacement, readme_text, count=1)
    if count != 1:
        raise RuntimeError("Failed to replace projects marker block cleanly.")
    return updated


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate GitHub profile project cards.")
    parser.add_argument("--dry-run", action="store_true", help="Do not write README or SVG files.")
    parser.add_argument("--offline", action="store_true", help="Skip GitHub API discovery.")
    parser.add_argument(
        "--mock-repos",
        type=Path,
        default=None,
        help="Optional JSON file of mock GitHub API repo objects for testing.",
    )
    args = parser.parse_args()

    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    token = os.environ.get("GITHUB_TOKEN") or None

    repos: list[dict[str, Any]] = []
    if args.mock_repos:
        repos = json.loads(args.mock_repos.read_text(encoding="utf-8"))
    elif not args.offline:
        try:
            repos = fetch_public_repos(config["username"], token)
            print(f"Fetched {len(repos)} public repositories for {config['username']}.")
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            print(f"Warning: GitHub API unavailable ({exc}); keeping curated featured projects only.")
            repos = []

    featured = sync_featured_live_urls(config["featured"], repos)
    new_projects = discover_new_projects(
        config,
        repos,
        token=token,
        fetch_details=not args.mock_repos and not args.offline,
    )

    all_projects = featured + new_projects
    print(f"Total rendered projects: {len(all_projects)} ({len(featured)} pinned, {len(new_projects)} auto-discovered).")

    # Generate SVGs only for auto-discovered projects (never overwrite curated SVGs)
    if not args.dry_run:
        PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
        for i, proj in enumerate(new_projects):
            if proj.get("preserve_svgs"):
                continue
            dark_path = ROOT / proj["svg_dark"].lstrip("./")
            light_path = ROOT / proj["svg_light"].lstrip("./")
            dark_path.write_text(render_svg_card(proj, "dark", i), encoding="utf-8")
            light_path.write_text(render_svg_card(proj, "light", i), encoding="utf-8")
            print(f"Generated SVG cards for {proj['repo']}.")

    generated_block = render_projects_section(all_projects)

    readme_text = README_PATH.read_text(encoding="utf-8")
    updated_readme = update_readme(readme_text, generated_block)

    if args.dry_run:
        print("=== DRY RUN OUTPUT ===")
        print(generated_block)
        return 0

    if updated_readme != readme_text:
        README_PATH.write_text(updated_readme, encoding="utf-8")
        print("Updated README.md Featured Projects section cleanly.")
    else:
        print("README.md Featured Projects section is already up to date.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

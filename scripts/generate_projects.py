#!/usr/bin/env python3
"""
Automatic GitHub Project Card Generator for Om-kumar-pandey/OM-KUMAR-PANDEY.

- Zero external dependencies (pure Python 3 standard library).
- Preserves manually curated featured projects (BuildBid, EduVision, SkillBarter)
  in their exact pinned order without overwriting their custom SVGs or descriptions.
- Discovers newly created eligible public repositories via GitHub REST API.
- Generates matching dark/light SVG cards for new eligible repositories.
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

# Colorful official technology icon definitions (Devicon CDN, verified 200 OK)
# Dark/light dicts handle monochrome logos like Next.js or GitHub cleanly.
TECH_ICON_MAP: dict[str, dict[str, str]] = {
    "C++": {
        "alt": "C++",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/cplusplus/cplusplus-original.svg",
    },
    "C": {
        "alt": "C",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/c/c-original.svg",
    },
    "Java": {
        "alt": "Java",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/java/java-original.svg",
    },
    "Spring Boot": {
        "alt": "Spring Boot",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/spring/spring-original.svg",
    },
    "Python": {
        "alt": "Python",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/python/python-original.svg",
    },
    "JavaScript": {
        "alt": "JavaScript",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/javascript/javascript-original.svg",
    },
    "TypeScript": {
        "alt": "TypeScript",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/typescript/typescript-original.svg",
    },
    "HTML5": {
        "alt": "HTML5",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/html5/html5-original.svg",
    },
    "HTML": {
        "alt": "HTML5",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/html5/html5-original.svg",
    },
    "CSS3": {
        "alt": "CSS3",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/css3/css3-original.svg",
    },
    "CSS": {
        "alt": "CSS3",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/css3/css3-original.svg",
    },
    "React": {
        "alt": "React",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/react/react-original.svg",
    },
    "Next.js": {
        "alt": "Next.js",
        "dark": "https://skillicons.dev/icons?i=nextjs&theme=dark",
        "light": "https://skillicons.dev/icons?i=nextjs&theme=light",
    },
    "Tailwind CSS": {
        "alt": "Tailwind CSS",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/tailwindcss/tailwindcss-original.svg",
    },
    "Node.js": {
        "alt": "Node.js",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/nodejs/nodejs-original.svg",
    },
    "MySQL": {
        "alt": "MySQL",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/mysql/mysql-original.svg",
    },
    "PostgreSQL": {
        "alt": "PostgreSQL",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/postgresql/postgresql-original.svg",
    },
    "MongoDB": {
        "alt": "MongoDB",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/mongodb/mongodb-original.svg",
    },
    "Docker": {
        "alt": "Docker",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/docker/docker-original.svg",
    },
    "Dockerfile": {
        "alt": "Docker",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/docker/docker-original.svg",
    },
    "Git": {
        "alt": "Git",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/git/git-original.svg",
    },
    "GitHub": {
        "alt": "GitHub",
        "dark": "https://skillicons.dev/icons?i=github&theme=dark",
        "light": "https://skillicons.dev/icons?i=github&theme=light",
    },
    "Kotlin": {
        "alt": "Kotlin",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/kotlin/kotlin-original.svg",
    },
    "Go": {
        "alt": "Go",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/go/go-original.svg",
    },
    "Rust": {
        "alt": "Rust",
        "dark": "https://skillicons.dev/icons?i=rust&theme=dark",
        "light": "https://skillicons.dev/icons?i=rust&theme=light",
    },
    "Shell": {
        "alt": "Bash",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/bash/bash-original.svg",
    },
    "Jupyter Notebook": {
        "alt": "Jupyter",
        "src": "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/jupyter/jupyter-original.svg",
    },
}

ACCENT_PALETTES = [
    {"dark": "#22D3EE", "dark_soft": "#0891B2", "dark_bg": "#082032", "light": "#0891B2", "light_bg": "#E0F2FE"},
    {"dark": "#A78BFA", "dark_soft": "#7C3AED", "dark_bg": "#1B163A", "light": "#7C3AED", "light_bg": "#F3E8FF"},
    {"dark": "#34D399", "dark_soft": "#059669", "dark_bg": "#062A26", "light": "#059669", "light_bg": "#ECFDF5"},
    {"dark": "#38BDF8", "dark_soft": "#0284C7", "dark_bg": "#0A2038", "light": "#0284C7", "light_bg": "#E0F2FE"},
]


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "project"


def xml_esc(text: str) -> str:
    return html.escape(text, quote=True)


def github_get_json(url: str, token: str | None = None) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "OM-KUMAR-PANDEY-Profile-Generator/1.0",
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

    # Strip HTML comments, code blocks, images, and badges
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


def render_svg_card(project: dict[str, Any], theme: str, palette_idx: int) -> str:
    """Generate a dark or light 584x296 SVG project card matching the profile design."""
    pal = ACCENT_PALETTES[palette_idx % len(ACCENT_PALETTES)]
    is_dark = theme == "dark"

    bg1 = "#060C18" if is_dark else "#FFFFFF"
    bg2 = "#0C1528" if is_dark else "#F4F8FF"
    banner1 = "#0D1A32" if is_dark else "#EEF5FF"
    banner2 = "#091325" if is_dark else "#E2EDFB"
    border = "#1E293B" if is_dark else "#CBD5E1"
    banner_border = "#1E3A5F" if is_dark else "#CBD5E1"
    title_color = "#F8FAFC" if is_dark else "#0F172A"
    body_color = "#CBD5E1" if is_dark else "#334155"
    muted_color = "#94A3B8" if is_dark else "#64748B"
    accent = pal["dark"] if is_dark else pal["light"]
    accent_bg = pal["dark_bg"] if is_dark else pal["light_bg"]
    divider = "#1E293B" if is_dark else "#CBD5E1"

    idx = xml_esc(project["index"])
    title = project["title"]
    short_title = title if len(title) <= 26 else title[:24].rstrip() + "…"
    category = xml_esc(project["category"].upper())
    badge_text = xml_esc(f"{idx} · {project['category'].upper()}"[:22])
    lang_label = xml_esc(" · ".join(project["tech_stack"][:3]).upper() or "OPEN SOURCE")
    repo_name = xml_esc(project["repo"])

    desc_clean = re.sub(r"\s+", " ", project["description"]).strip()
    wrapped = textwrap.wrap(desc_clean, width=76)[:4]
    if len(desc_clean) > len(" ".join(wrapped)) and wrapped:
        wrapped[-1] = wrapped[-1][:72].rstrip(" ,.;:-") + "…"

    desc_lines_svg = "\n".join(
        f'  <text x="24" y="{180 + i * 19}" class="sans" font-size="12.2" fill="{body_color}">{xml_esc(line)}</text>'
        for i, line in enumerate(wrapped)
    )

    uid = f"{project['slug']}-{'d' if is_dark else 'l'}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 584 296" width="100%" role="img" aria-labelledby="{uid}-t {uid}-d">
  <title id="{uid}-t">{idx} · {xml_esc(title)} ({theme.title()} Theme)</title>
  <desc id="{uid}-d">{xml_esc(desc_clean)}</desc>

  <defs>
    <linearGradient id="{uid}-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{bg1}"/>
      <stop offset="100%" stop-color="{bg2}"/>
    </linearGradient>
    <linearGradient id="{uid}-ban" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{banner1}"/>
      <stop offset="100%" stop-color="{banner2}"/>
    </linearGradient>
    <linearGradient id="{uid}-top" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{accent}"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0.35"/>
    </linearGradient>
    <pattern id="{uid}-grid" width="22" height="22" patternUnits="userSpaceOnUse">
      <path d="M 22 0 L 0 0 0 22" fill="none" stroke="{accent}" stroke-width="0.5" stroke-opacity="0.14"/>
    </pattern>
    <clipPath id="{uid}-clip">
      <rect x="1" y="1" width="582" height="294" rx="16"/>
    </clipPath>
    <clipPath id="{uid}-bclip">
      <rect x="14" y="14" width="556" height="106" rx="11"/>
    </clipPath>
    <style>
      .sans {{ font-family: 'Segoe UI', 'Inter', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Arial, sans-serif; }}
      .mono {{ font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace; }}
    </style>
  </defs>

  <g clip-path="url(#{uid}-clip)">
    <rect x="0" y="0" width="584" height="296" fill="url(#{uid}-bg)"/>
    <rect x="0" y="0" width="584" height="3.5" fill="url(#{uid}-top)"/>
  </g>
  <rect x="1" y="1" width="582" height="294" rx="16" fill="none" stroke="{border}" stroke-width="1.2"/>

  <g clip-path="url(#{uid}-bclip)">
    <rect x="14" y="14" width="556" height="106" fill="url(#{uid}-ban)"/>
    <rect x="14" y="14" width="556" height="106" fill="url(#{uid}-grid)"/>

    <g transform="translate(34, 38)">
      <rect x="0" y="0" width="58" height="58" rx="13" fill="{accent_bg}" stroke="{accent}" stroke-width="1.3"/>
      <polyline points="21,21 13,29 21,37" fill="none" stroke="{accent}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
      <polyline points="37,21 45,29 37,37" fill="none" stroke="{accent}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
      <line x1="31" y1="18" x2="27" y2="40" stroke="{title_color}" stroke-width="1.9" stroke-linecap="round" opacity="0.8"/>
    </g>

    <g transform="translate(116, 40)">
      <rect x="0" y="0" width="224" height="54" rx="9" fill="{bg1}" fill-opacity="0.85" stroke="{banner_border}" stroke-width="0.9"/>
      <circle cx="16" cy="17" r="3" fill="{accent}"/>
      <circle cx="27" cy="17" r="3" fill="{muted_color}" opacity="0.5"/>
      <circle cx="38" cy="17" r="3" fill="{muted_color}" opacity="0.35"/>
      <text x="16" y="39" class="mono" font-size="10" font-weight="600" fill="{title_color}">repo/{repo_name[:22]}</text>
    </g>

    <rect x="412" y="26" width="144" height="22" rx="11" fill="{accent_bg}" stroke="{accent}" stroke-width="0.9" stroke-opacity="0.7"/>
    <text x="484" y="41" text-anchor="middle" class="mono" font-size="9.2" font-weight="700" fill="{accent}" letter-spacing="0.5">{badge_text}</text>
  </g>
  <rect x="14" y="14" width="556" height="106" rx="11" fill="none" stroke="{banner_border}" stroke-width="0.9"/>

  <text x="24" y="150" class="sans" font-size="22" font-weight="800" fill="{title_color}" letter-spacing="-0.3">{xml_esc(short_title)}</text>

{desc_lines_svg}

  <line x1="24" y1="262" x2="560" y2="262" stroke="{divider}" stroke-width="1"/>
  <text x="24" y="280" class="mono" font-size="9.6" fill="{muted_color}" letter-spacing="0.5">{category}</text>
  <text x="560" y="280" text-anchor="end" class="mono" font-size="9.6" font-weight="600" fill="{accent}" letter-spacing="0.4">{lang_label}</text>
</svg>
"""


def render_tech_icon_html(tech_name: str, size: int = 20) -> str:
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


def render_tech_row(tech_stack: list[str], size: int = 20) -> str:
    icons = [render_tech_icon_html(t, size=size) for t in tech_stack if t in TECH_ICON_MAP]
    return " &nbsp;".join(icons)


def render_action_links(repo_url: str, live_url: str | None) -> str:
    links = [
        f'<a href="{xml_esc(repo_url)}">'
        f'<img alt="Explore Repository" src="https://img.shields.io/badge/Explore%20Repository-%E2%86%97-0891B2?style=flat-square&amp;labelColor=0B1120&amp;color=0891B2" />'
        f'</a>'
    ]
    if live_url and live_url.startswith(("https://", "http://")):
        links.append(
            f'<a href="{xml_esc(live_url)}">'
            f'<img alt="Live Demo" src="https://img.shields.io/badge/Live%20Demo-%E2%86%97-059669?style=flat-square&amp;labelColor=0B1120&amp;color=059669" />'
            f'</a>'
        )
    return " &nbsp;".join(links)


def render_primary_card_block(project: dict[str, Any]) -> str:
    repo_url = xml_esc(project["repo_url"])
    title = xml_esc(project["title"])
    dark_src = xml_esc(project["svg_dark"])
    light_src = xml_esc(project["svg_light"])
    tech_html = render_tech_row(project["tech_stack"], size=22)
    actions_html = render_action_links(project["repo_url"], project.get("live_url"))
    role_note = project.get("role_note")
    role_html = (
        f'\n      <sub><strong>Role:</strong> {xml_esc(role_note)}</sub>'
        if role_note
        else ""
    )

    return (
        '<table width="100%" cellspacing="0" cellpadding="0">\n'
        '  <tr>\n'
        '    <td width="100%" align="left">\n'
        f'      <a href="{repo_url}">\n'
        '        <picture>\n'
        f'          <source media="(prefers-color-scheme: dark)" srcset="{dark_src}" />\n'
        f'          <source media="(prefers-color-scheme: light)" srcset="{light_src}" />\n'
        f'          <img alt="{title} — Primary Featured Project" src="{dark_src}" width="100%" />\n'
        '        </picture>\n'
        '      </a>\n'
        '      <br /><br />\n'
        f'      <p align="left">{tech_html} &nbsp;&nbsp;|&nbsp;&nbsp; {actions_html}</p>'
        f'{role_html}\n'
        '    </td>\n'
        '  </tr>\n'
        '</table>'
    )


def render_secondary_cell(project: dict[str, Any]) -> str:
    repo_url = xml_esc(project["repo_url"])
    title = xml_esc(project["title"])
    dark_src = xml_esc(project["svg_dark"])
    light_src = xml_esc(project["svg_light"])
    tech_html = render_tech_row(project["tech_stack"], size=20)
    actions_html = render_action_links(project["repo_url"], project.get("live_url"))
    role_note = project.get("role_note")
    role_line = (
        f'\n      <sub>{xml_esc(role_note)}</sub>'
        if role_note
        else ""
    )
    tech_block = f'{tech_html}<br /><br />' if tech_html else ""

    return (
        '    <td width="50%" valign="top">\n'
        f'      <a href="{repo_url}">\n'
        '        <picture>\n'
        f'          <source media="(prefers-color-scheme: dark)" srcset="{dark_src}" />\n'
        f'          <source media="(prefers-color-scheme: light)" srcset="{light_src}" />\n'
        f'          <img alt="{title}" src="{dark_src}" width="100%" />\n'
        '        </picture>\n'
        '      </a>\n'
        '      <br /><br />\n'
        f'      <p align="left">{tech_block}{actions_html}</p>'
        f'{role_line}\n'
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
            left = render_secondary_cell(secondary_list[i])
            if i + 1 < len(secondary_list):
                right = render_secondary_cell(secondary_list[i + 1])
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

    eligible_repos = []
    for repo in repos:
        name = repo.get("name", "")
        lname = name.lower()
        if not name:
            continue
        if lname in featured_names or lname in excluded_names:
            continue
        if repo.get("private") or repo.get("archived") or repo.get("fork"):
            continue
        if (repo.get("size") or 0) <= 0:
            continue
        eligible_repos.append(repo)

    # Sort deterministically by creation date ascending (oldest new project first after pinned 3)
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

        # Skip empty/irrelevant repos without meaningful info
        if not description and not languages:
            continue
        if not description:
            description = f"Public repository built with {', '.join(languages[:3])}."

        slug = slugify(name)
        live_url = (repo.get("homepage") or "").strip()
        if not live_url.startswith(("https://", "http://")):
            live_url = None

        discovered.append(
            {
                "repo": name,
                "slug": slug,
                "index": f"{next_index:02d}",
                "title": name,
                "category": infer_category(repo, languages),
                "badge_label": infer_category(repo, languages),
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

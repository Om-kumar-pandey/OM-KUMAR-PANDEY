#!/usr/bin/env python3
"""Unit tests for scripts/generate_projects.py (zero external dependencies)."""

from __future__ import annotations

import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import generate_projects as gp  # noqa: E402


class TestGenerateProjects(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = json.loads((SCRIPTS_DIR / "featured_projects.json").read_text(encoding="utf-8"))
        cls.readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    def test_curated_order_keeps_buildbid_first(self) -> None:
        names = [p["repo"] for p in self.config["featured"]]
        self.assertEqual(names, ["BuildBid", "EduVision", "SkillBarter"])
        self.assertTrue(self.config["featured"][0]["primary"])
        self.assertFalse(self.config["featured"][1]["primary"])
        self.assertFalse(self.config["featured"][2]["primary"])

    def test_output_matches_current_refined_readme_exactly(self) -> None:
        generated = gp.render_projects_section(self.config["featured"])
        current = (
            self.readme.split(gp.START_MARKER)[1]
            .split(gp.END_MARKER)[0]
            .strip()
            .replace("\r\n", "\n")
        )
        self.assertEqual(generated.replace("\r\n", "\n"), current)

    def test_idempotency_running_twice(self) -> None:
        block = gp.render_projects_section(self.config["featured"])
        first = gp.update_readme(self.readme, block)
        second = gp.update_readme(first, block)
        self.assertEqual(first, second)
        self.assertEqual(first.replace("\r\n", "\n"), self.readme.replace("\r\n", "\n"))

    def test_preserves_content_outside_markers(self) -> None:
        sentinel = "<p>Sentinel Block</p>"
        updated = gp.update_readme(self.readme, sentinel)
        self.assertEqual(
            updated.split(gp.START_MARKER)[0],
            self.readme.split(gp.START_MARKER)[0],
        )
        self.assertEqual(
            updated.split(gp.END_MARKER)[1],
            self.readme.split(gp.END_MARKER)[1],
        )

    def test_auto_discovery_filters_duplicates_and_ineligible_repos(self) -> None:
        mock_repos = [
            {"name": "BuildBid", "fork": False, "archived": False, "private": False, "size": 200, "language": "Java", "description": "Duplicate curated"},
            {"name": "EduVision", "fork": False, "archived": False, "private": False, "size": 200, "language": "Java", "description": "Duplicate curated"},
            {"name": "SkillBarter", "fork": True, "archived": False, "private": False, "size": 200, "language": "Java", "description": "Duplicate fork"},
            {"name": "OM-KUMAR-PANDEY", "fork": False, "archived": False, "private": False, "size": 50, "language": None, "description": "Profile repo"},
            {"name": "github-snake", "fork": False, "archived": False, "private": False, "size": 10, "language": None, "description": "profile enhancement"},
            {"name": "ForkedTool", "fork": True, "archived": False, "private": False, "size": 120, "language": "Python", "description": "Fork should be excluded"},
            {"name": "OldProject", "fork": False, "archived": True, "private": False, "size": 120, "language": "Python", "description": "Archived should be excluded"},
            {"name": "PrivateApp", "fork": False, "archived": False, "private": True, "size": 120, "language": "Python", "description": "Private should be excluded"},
            {"name": "EmptyRepo", "fork": False, "archived": False, "private": False, "size": 0, "language": None, "description": ""},
            {
                "name": "NovaCLI",
                "fork": False, "archived": False, "private": False, "size": 250,
                "language": "Python", "description": "Fast CLI automation tool for developer workflows.",
                "homepage": "https://novacli.example.com", "created_at": "2027-01-01T00:00:00Z",
                "html_url": "https://github.com/Om-kumar-pandey/NovaCLI",
            },
            {
                "name": "NovaCLI",  # Duplicate in API payload itself
                "fork": False, "archived": False, "private": False, "size": 250,
                "language": "Python", "description": "Duplicate API entry.",
                "homepage": "https://novacli.example.com", "created_at": "2027-01-01T00:00:00Z",
                "html_url": "https://github.com/Om-kumar-pandey/NovaCLI",
            },
            {
                "name": "CampusAPI",
                "fork": False, "archived": False, "private": False, "size": 400,
                "language": "Java", "description": "REST backend API for campus <events> & scheduling.",
                "homepage": None, "created_at": "2027-01-02T00:00:00Z",
                "html_url": "https://github.com/Om-kumar-pandey/CampusAPI",
            },
        ]
        discovered = gp.discover_new_projects(self.config, mock_repos, fetch_details=False)
        self.assertEqual([d["repo"] for d in discovered], ["NovaCLI", "CampusAPI"])
        self.assertEqual(discovered[0]["index"], "04")
        self.assertEqual(discovered[1]["index"], "05")
        self.assertEqual(discovered[0]["live_url"], "https://novacli.example.com")
        self.assertIsNone(discovered[1]["live_url"])

        # Rendered block keeps BuildBid first, appends 04 & 05, places descriptions below banners,
        # and gates Live Demo badge strictly to verified homepage URLs.
        combined = self.config["featured"] + discovered
        block = gp.render_projects_section(combined)
        order = [
            block.index("BuildBid"),
            block.index("EduVision"),
            block.index("SkillBarter"),
            block.index("NovaCLI"),
            block.index("CampusAPI"),
        ]
        self.assertEqual(order, sorted(order))
        self.assertEqual(block.count("Live%20Demo"), 1)
        self.assertIn("Fast CLI automation tool for developer workflows.", block)
        self.assertIn("REST backend API for campus &lt;events&gt; &amp; scheduling.", block)
        self.assertIn("Python-Dark.svg", block)
        self.assertIn("Java-Dark.svg", block)

    def test_generated_svg_banners_are_title_only_and_valid_xml(self) -> None:
        mock_proj = {
            "repo": "CampusAPI",
            "slug": "campusapi",
            "title": "CampusAPI",
            "description": "This description MUST NOT appear inside the SVG banner.",
            "tech_stack": ["Java", "Spring Boot"],
        }
        for theme in ("dark", "light"):
            svg_text = gp.render_svg_card(mock_proj, theme, palette_idx=0)
            root = ET.fromstring(svg_text)
            self.assertTrue(root.tag.endswith("svg"))
            texts = re.findall(r"<text[^>]*>(.*?)</text>", svg_text, flags=re.S)
            self.assertEqual(texts, ["CampusAPI"])
            self.assertNotIn("MUST NOT appear", svg_text)
            self.assertNotIn("https://", svg_text)

    def test_curated_svgs_never_marked_for_overwrite(self) -> None:
        for proj in self.config["featured"]:
            self.assertTrue(proj["preserve_svgs"])


if __name__ == "__main__":
    unittest.main()

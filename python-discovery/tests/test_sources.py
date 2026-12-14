from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from python_discovery import sources


class SourceParsingTests(unittest.TestCase):
    def test_pypi_feed_is_normalized_and_keeps_raw_fields(self) -> None:
        feed = """<?xml version="1.0"?>
        <rss version="2.0"><channel><item>
          <title>cool-lib added to PyPI</title>
          <link>https://pypi.org/project/cool-lib/</link>
          <description>A useful library.</description>
          <pubDate>Mon, 14 Dec 2026 14:41:22 GMT</pubDate>
        </item></channel></rss>"""
        with patch.object(sources, "fetch_text", return_value=feed):
            findings = sources.fetch_pypi_new_packages(limit=5)

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].id, "pypi:cool-lib")
        self.assertEqual(findings[0].title, "cool-lib")
        self.assertEqual(findings[0].summary, "A useful library.")
        self.assertEqual(findings[0].raw["title"], "cool-lib added to PyPI")

    def test_hacker_news_story_is_normalized_and_keeps_source_payload(self) -> None:
        hit = {
            "objectID": "123",
            "title": "New Python package",
            "url": "https://example.test/package",
            "created_at": "2026-12-14T13:32:02Z",
            "points": 17,
            "num_comments": 4,
            "author": "reader",
        }
        with patch.object(sources, "fetch_json", return_value={"hits": [hit]}):
            findings = sources.fetch_hacker_news(limit=5)

        self.assertEqual(findings[0].id, "hackernews:123")
        self.assertEqual(findings[0].metadata["points"], 17)
        self.assertEqual(findings[0].raw, hit)

    def test_marketplace_parser_extracts_action_and_app_listings(self) -> None:
        parser = sources._MarketplaceParser()
        parser.feed(
            '<a href="/marketplace/actions/python-linter">'
            "<strong>Python</strong> linter action</a>"
            '<a href="/marketplace/apps/python-helper">Python Helper</a>'
            '<a href="/marketplace/categories/ci">Ignore category</a>'
        )

        self.assertEqual(
            parser.links,
            [
                (
                    "https://github.com/marketplace/actions/python-linter",
                    "Python linter action",
                ),
                (
                    "https://github.com/marketplace/apps/python-helper",
                    "Python Helper",
                ),
            ],
        )

    def test_marketplace_search_normalizes_json_results(self) -> None:
        actions = {
            "results": [
                {
                    "name": f"Python action {index}",
                    "slug": f"python-action-{index}",
                    "description": "Set up Python for workflows.",
                    "id": index,
                }
                for index in range(4)
            ]
        }
        apps = {
            "results": [
                {
                    "name": f"Python app {index}",
                    "slug": f"python-app-{index}",
                    "shortDescription": "Review Python code.",
                    "id": index,
                }
                for index in range(4)
            ]
        }
        with patch.object(
            sources, "fetch_text", side_effect=[json.dumps(actions), json.dumps(apps)]
        ):
            findings = sources.fetch_github_marketplace(limit=4)

        self.assertEqual(len(findings), 4)
        self.assertEqual(findings[0].title, "Python action 0")
        self.assertEqual(
            findings[0].url,
            "https://github.com/marketplace/actions/python-action-0",
        )
        self.assertEqual(findings[0].summary, "Set up Python for workflows.")
        self.assertEqual(findings[0].raw["id"], 0)
        self.assertEqual(
            [finding.metadata["listing_type"] for finding in findings],
            ["actions", "actions", "apps", "apps"],
        )
        self.assertEqual(findings[2].summary, "Review Python code.")

    def test_pypi_parse_errors_are_reported(self) -> None:
        with patch.object(sources, "fetch_text", return_value="<rss><broken>"):
            with self.assertRaises(sources.SourceFetchError):
                sources.fetch_pypi_new_packages()


if __name__ == "__main__":
    unittest.main()

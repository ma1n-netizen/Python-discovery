from __future__ import annotations

import urllib.parse
import unittest
from unittest.mock import patch

from python_discovery import sources


class SourceParsingTests(unittest.TestCase):
    def test_hacker_news_story_is_normalized_and_keeps_source_payload(self) -> None:
        hit = {
            "objectID": "123",
            "title": "New JavaScript framework",
            "url": "https://example.test/package",
            "created_at": "2026-12-14T13:32:02Z",
            "points": 17,
            "num_comments": 4,
            "author": "reader",
        }
        with patch.object(sources, "fetch_json", return_value={"hits": [hit]}) as fetch:
            findings = sources.fetch_hacker_news(limit=5)

        request_url = fetch.call_args.args[0]
        parsed_url = urllib.parse.urlparse(request_url)
        self.assertEqual(parsed_url.netloc, "hn.algolia.com")
        self.assertEqual(parsed_url.path, "/api/v1/search_by_date")
        self.assertEqual(urllib.parse.parse_qs(parsed_url.query)["tags"], ["story"])
        self.assertEqual(findings[0].id, "hackernews:123")
        self.assertEqual(findings[0].metadata["points"], 17)
        self.assertEqual(findings[0].metadata["topics"], ["web_technologies"])
        self.assertEqual(findings[0].raw, hit)

    def test_hacker_news_searches_topics_and_merges_duplicate_stories(self) -> None:
        shared_hit = {
            "objectID": "shared",
            "title": "A new JavaScript tool",
            "url": "https://example.test/shared",
        }

        def search_response(url: str) -> dict[str, object]:
            query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)[
                "query"
            ][0]
            if query == "JavaScript framework":
                hits = [shared_hit, {"objectID": "framework", "title": "Framework"}]
            elif query == "JavaScript library":
                hits = [shared_hit, {"objectID": "library", "title": "Library"}]
            else:
                hits = [{"objectID": query, "title": query}]
            return {"hits": hits}

        with patch.object(sources, "fetch_json", side_effect=search_response):
            findings, source_reports = sources.collect_sources(limit=3)

        self.assertEqual(len(findings), 3)
        shared = next(
            finding for finding in findings if finding.id == "hackernews:shared"
        )
        self.assertEqual(
            shared.metadata["topics"],
            ["javascript_frameworks", "javascript_libraries"],
        )
        self.assertEqual(len(source_reports), len(sources.HACKER_NEWS_TOPICS))
        self.assertTrue(
            all(report["status"] == "ok" for report in source_reports.values())
        )

    def test_hacker_news_topic_failure_does_not_discard_other_results(self) -> None:
        def search_response(url: str) -> dict[str, object]:
            query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)[
                "query"
            ][0]
            if query == "CSS tool":
                raise sources.SourceFetchError("temporary error")
            return {"hits": []}

        with patch.object(sources, "fetch_json", side_effect=search_response):
            findings, source_reports = sources.collect_sources(limit=5)

        self.assertEqual(findings, [])
        self.assertEqual(source_reports["css_tools"]["status"], "error")
        self.assertTrue(
            all(
                report["status"] == "ok"
                for topic, report in source_reports.items()
                if topic != "css_tools"
            )
        )

if __name__ == "__main__":
    unittest.main()

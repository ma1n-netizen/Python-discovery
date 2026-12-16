"""Public, read-only sources for web development discoveries."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .models import Finding

USER_AGENT = "Web-Dev-Scout/0.1 (+https://github.com)"
HACKER_NEWS_URL = "https://hn.algolia.com/api/v1/search_by_date"
HACKER_NEWS_TOPICS = (
    ("javascript_frameworks", "JavaScript framework"),
    ("javascript_libraries", "JavaScript library"),
    ("css_tools", "CSS tool"),
    ("css_frameworks", "CSS framework"),
    ("web_technologies", "frontend"),
)


class SourceFetchError(RuntimeError):
    """Raised when a source cannot be retrieved or parsed."""


def fetch_text(url: str, timeout: float = 20) -> str:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return response.read().decode(charset, errors="replace")
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SourceFetchError(f"Request failed for {url}: {exc}") from exc


def fetch_json(url: str, timeout: float = 20) -> dict[str, Any]:
    payload = fetch_text(url, timeout)
    try:
        result = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise SourceFetchError(f"Invalid JSON from {url}: {exc}") from exc
    if not isinstance(result, dict):
        raise SourceFetchError(f"Expected a JSON object from {url}.")
    return result


def fetch_hacker_news(
    limit: int = 20,
    query: str = "frontend",
    topic: str = "web_technologies",
) -> list[Finding]:
    """Search recent Hacker News stories for one web development topic."""
    encoded_query = urllib.parse.urlencode(
        {
            "query": query,
            "tags": "story",
            "hitsPerPage": min(max(limit, 1), 100),
        }
    )
    payload = fetch_json(f"{HACKER_NEWS_URL}?{encoded_query}")
    hits = payload.get("hits")
    if not isinstance(hits, list):
        raise SourceFetchError("Hacker News response has no hits array.")

    findings: list[Finding] = []
    for hit in hits[:limit]:
        if not isinstance(hit, dict):
            continue
        title = str(hit.get("title") or "").strip()
        object_id = str(hit.get("objectID") or "").strip()
        if not title or not object_id:
            continue
        url = str(hit.get("url") or f"https://news.ycombinator.com/item?id={object_id}")
        summary = str(hit.get("story_text") or "").strip()
        findings.append(
            Finding(
                id=f"hackernews:{object_id}",
                source="hackernews",
                title=title,
                url=url,
                summary=summary,
                published_at=hit.get("created_at"),
                metadata={
                    "points": hit.get("points"),
                    "comments": hit.get("num_comments"),
                    "author": hit.get("author"),
                    "hn_url": f"https://news.ycombinator.com/item?id={object_id}",
                    "topics": [topic],
                },
                raw=hit,
            )
        )
    return findings


def collect_sources(limit: int) -> tuple[list[Finding], dict[str, dict[str, Any]]]:
    """Collect topic searches independently, preserving failures and diversity."""
    source_reports: dict[str, dict[str, Any]] = {}
    topic_findings: dict[str, list[Finding]] = {}
    findings_by_id: dict[str, Finding] = {}

    for topic, query in HACKER_NEWS_TOPICS:
        try:
            findings = fetch_hacker_news(limit, query=query, topic=topic)
        except SourceFetchError as exc:
            source_reports[topic] = {
                "status": "error",
                "fetched_count": 0,
                "error": str(exc),
            }
            continue
        source_reports[topic] = {
            "status": "ok",
            "fetched_count": len(findings),
            "error": None,
        }
        topic_findings[topic] = []
        for finding in findings:
            existing = findings_by_id.get(finding.id)
            if existing is None:
                findings_by_id[finding.id] = finding
            else:
                existing.metadata["topics"].append(topic)
            topic_findings[topic].append(finding.id)

    selected: list[Finding] = []
    selected_ids: set[str] = set()
    max_topic_results = max(
        (len(topic_ids) for topic_ids in topic_findings.values()), default=0
    )
    for index in range(max_topic_results):
        for topic, _ in HACKER_NEWS_TOPICS:
            topic_ids = topic_findings.get(topic, [])
            if index < len(topic_ids):
                finding_id = topic_ids[index]
                if finding_id not in selected_ids:
                    selected.append(findings_by_id[finding_id])
                    selected_ids.add(finding_id)
                    if len(selected) == limit:
                        return selected, source_reports
    return selected, source_reports

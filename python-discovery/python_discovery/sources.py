"""Public, read-only discovery sources for Python ecosystem updates."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from typing import Any

from .models import Finding

USER_AGENT = "GameZone-Python-Discovery/0.1 (+https://github.com)"
PYPI_NEW_PACKAGES_URL = "https://pypi.org/rss/packages.xml"
HACKER_NEWS_URL = "https://hn.algolia.com/api/v1/search_by_date"
GITHUB_MARKETPLACE_URL = "https://github.com/marketplace"


class SourceFetchError(RuntimeError):
    """Raised when a source cannot be retrieved or parsed."""


def fetch_text(url: str, timeout: float = 20) -> str:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, application/rss+xml, application/xml, text/html",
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


def fetch_pypi_new_packages(limit: int = 20) -> list[Finding]:
    """Read the PyPI feed for newly registered projects."""
    try:
        root = ET.fromstring(fetch_text(PYPI_NEW_PACKAGES_URL))
    except ET.ParseError as exc:
        raise SourceFetchError(f"Invalid PyPI RSS feed: {exc}") from exc

    findings: list[Finding] = []
    for item in root.findall("./channel/item")[:limit]:
        title = _xml_text(item, "title")
        url = _xml_text(item, "link")
        if not title or not url:
            continue
        package_name = _package_name_from_url(url)
        summary = _xml_text(item, "description")
        published_at = _xml_text(item, "pubDate") or None
        raw = {
            child.tag: (child.text or "").strip()
            for child in item
            if isinstance(child.tag, str)
        }
        findings.append(
            Finding(
                id=f"pypi:{package_name}",
                source="pypi",
                title=package_name or title,
                url=url,
                summary=summary,
                published_at=published_at,
                metadata={"package_name": package_name},
                raw=raw,
            )
        )
    return findings


def _xml_text(element: ET.Element, tag: str) -> str:
    child = element.find(tag)
    return (child.text or "").strip() if child is not None else ""


def _package_name_from_url(url: str) -> str:
    match = re.search(r"/project/([^/]+)/?", urllib.parse.urlparse(url).path)
    return urllib.parse.unquote(match.group(1)) if match else ""


def fetch_hacker_news(limit: int = 20) -> list[Finding]:
    """Search recent Hacker News stories mentioning Python."""
    query = urllib.parse.urlencode(
        {"query": "python", "tags": "story", "hitsPerPage": min(max(limit, 1), 100)}
    )
    payload = fetch_json(f"{HACKER_NEWS_URL}?{query}")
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
                },
                raw=hit,
            )
        )
    return findings


class _MarketplaceParser(HTMLParser):
    """Extract public Marketplace listing links and their visible card text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._active_href: str | None = None
        self._active_text: list[str] = []
        self.links: list[tuple[str, str]] = []

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        if tag != "a":
            return
        href = dict(attrs).get("href")
        if href and re.match(r"^/marketplace/(actions|apps)/[^/?#]+", href):
            self._active_href = urllib.parse.urljoin(
                "https://github.com", href.split("?", 1)[0]
            )
            self._active_text = []

    def handle_data(self, data: str) -> None:
        if self._active_href:
            text = " ".join(data.split())
            if text:
                self._active_text.append(text)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._active_href:
            text = " ".join(" ".join(self._active_text).split())
            if text:
                self.links.append((self._active_href, text))
            self._active_href = None
            self._active_text = []


def fetch_github_marketplace(limit: int = 20) -> list[Finding]:
    """Search public GitHub Marketplace listings for Python-related tools."""
    findings: list[Finding] = []
    seen_urls: set[str] = set()
    remaining = limit
    listing_types = ("actions", "apps")
    for index, listing_type in enumerate(listing_types):
        if remaining <= 0:
            break
        types_left = len(listing_types) - index
        type_limit = (remaining + types_left - 1) // types_left
        query = urllib.parse.urlencode({"type": listing_type, "query": "python"})
        page_url = f"{GITHUB_MARKETPLACE_URL}?{query}"
        response = fetch_text(page_url)
        try:
            payload = json.loads(response)
        except json.JSONDecodeError:
            parser = _MarketplaceParser()
            parser.feed(response)
            entries = [
                (url, _marketplace_title(url), card_text, {"visible_text": card_text})
                for url, card_text in parser.links
            ]
        else:
            if not isinstance(payload, dict) or not isinstance(
                payload.get("results"), list
            ):
                raise SourceFetchError(
                    f"Invalid GitHub Marketplace response for {listing_type}."
                )
            entries = []
            for item in payload["results"]:
                if not isinstance(item, dict):
                    continue
                slug = item.get("slug")
                if not isinstance(slug, str) or not slug.strip():
                    continue
                name = item.get("name")
                title = name.strip() if isinstance(name, str) and name.strip() else slug
                description = item.get("description") or item.get("shortDescription")
                summary = description.strip() if isinstance(description, str) else ""
                url = f"{GITHUB_MARKETPLACE_URL}/{listing_type}/{urllib.parse.quote(slug, safe='-')}"
                entries.append((url, title, summary, item))

        for url, title, summary, raw in entries[:type_limit]:
            if url in seen_urls:
                continue
            seen_urls.add(url)
            path = urllib.parse.urlparse(url).path.rstrip("/")
            findings.append(
                Finding(
                    id=f"github-marketplace:{path}",
                    source="github_marketplace",
                    title=title,
                    url=url,
                    summary=summary[:800],
                    metadata={"listing_type": listing_type},
                    raw=raw,
                )
            )
            remaining -= 1
    return findings


def _marketplace_title(url: str) -> str:
    slug = urllib.parse.urlparse(url).path.rstrip("/").rsplit("/", 1)[-1]
    return urllib.parse.unquote(slug).replace("-", " ")


def collect_sources(limit: int) -> tuple[list[Finding], dict[str, dict[str, Any]]]:
    """Collect all sources independently, preserving per-source failures."""
    collectors = {
        "pypi": fetch_pypi_new_packages,
        "hackernews": fetch_hacker_news,
        "github_marketplace": fetch_github_marketplace,
    }
    all_findings: list[Finding] = []
    source_reports: dict[str, dict[str, Any]] = {}
    seen_ids: set[str] = set()

    for source_name, collector in collectors.items():
        try:
            findings = collector(limit)
        except SourceFetchError as exc:
            source_reports[source_name] = {
                "status": "error",
                "fetched_count": 0,
                "error": str(exc),
            }
            continue
        source_reports[source_name] = {
            "status": "ok",
            "fetched_count": len(findings),
            "error": None,
        }
        for finding in findings:
            if finding.id not in seen_ids:
                seen_ids.add(finding.id)
                all_findings.append(finding)
    return all_findings, source_reports

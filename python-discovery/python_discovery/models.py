"""Shared types and JSON serialization helpers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class Finding:
    """A normalized record from one of the discovery sources."""

    id: str
    source: str
    title: str
    url: str
    summary: str
    published_at: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)
    analysis: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source": self.source,
            "title": self.title,
            "url": self.url,
            "summary": self.summary,
            "published_at": self.published_at,
            "metadata": self.metadata,
            "raw": self.raw,
            "analysis": self.analysis,
        }


@dataclass(slots=True)
class SourceReport:
    """The result and status of querying one source."""

    status: str
    fetched_count: int
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "fetched_count": self.fetched_count,
            "error": self.error,
        }

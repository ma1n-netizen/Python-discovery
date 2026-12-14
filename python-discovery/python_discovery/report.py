"""Write complete discovery runs as an atomic UTF-8 JSON report."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import Finding


def build_report(
    findings: list[Finding],
    source_reports: dict[str, dict[str, Any]],
    model: str,
    analysis_status: str,
    analysis_error: str | None = None,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "analyzer": {
            "provider": "ollama",
            "model": model,
            "status": analysis_status,
            "error": analysis_error,
        },
        "sources": source_reports,
        "finding_count": len(findings),
        "findings": [finding.to_dict() for finding in findings],
    }


def write_report(report: dict[str, Any], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_name(f".{output_path.name}.tmp")
    serialized = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    try:
        temporary_path.write_text(serialized + "\n", encoding="utf-8")
        os.replace(temporary_path, output_path)
    finally:
        temporary_path.unlink(missing_ok=True)

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from python_discovery.models import Finding
from python_discovery.report import build_report, write_report


class ReportTests(unittest.TestCase):
    def test_report_is_utf8_json_with_raw_source_data(self) -> None:
        finding = Finding(
            id="pypi:cool-lib",
            source="pypi",
            title="cool-lib",
            url="https://pypi.org/project/cool-lib/",
            summary="Новая библиотека",
            raw={"description": "Исходное описание"},
            analysis={"status": "skipped"},
        )
        report = build_report(
            [finding],
            {"pypi": {"status": "ok", "fetched_count": 1, "error": None}},
            model="qwen2.5:0.5b",
            analysis_status="skipped",
        )

        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "nested" / "latest.json"
            write_report(report, path)
            saved = json.loads(path.read_text(encoding="utf-8"))

        self.assertEqual(saved["finding_count"], 1)
        self.assertEqual(saved["findings"][0]["summary"], "Новая библиотека")
        self.assertEqual(
            saved["findings"][0]["raw"]["description"], "Исходное описание"
        )


if __name__ == "__main__":
    unittest.main()

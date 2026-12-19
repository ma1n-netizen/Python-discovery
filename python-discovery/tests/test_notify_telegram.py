from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from scripts.notify_telegram import build_message, send_message


class TelegramNotificationTests(unittest.TestCase):
    def test_missing_report_returns_warning_message(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            report_path = Path(temporary_directory) / "missing.json"

            message = build_message(report_path)

        self.assertIn("не найден", message)

    def test_empty_report_returns_warning_message(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            report_path = Path(temporary_directory) / "latest.json"
            report_path.write_text(" \n\t", encoding="utf-8")

            message = build_message(report_path)

        self.assertIn("пуст", message)

    def test_finding_summary_reads_report_schema(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            report_path = Path(temporary_directory) / "latest.json"
            report_path.write_text(
                """
                {
                  "generated_at": "2026-12-18T11:23:50Z",
                  "finding_count": 1,
                  "findings": [{
                    "title": "New library",
                    "url": "https://example.com",
                    "analysis": {"category": "javascript_library"}
                  }]
                }
                """,
                encoding="utf-8",
            )

            message = build_message(report_path)

        self.assertIn("находок: 1", message)
        self.assertIn("New library (javascript_library)", message)
        self.assertIn("https://example.com", message)

    @patch("scripts.notify_telegram.urllib.request.urlopen")
    def test_sends_plain_text_to_telegram_send_message(self, urlopen: Mock) -> None:
        urlopen.return_value = io.BytesIO(b'{"ok": true}')

        send_message("Scout report", "test-token", "123")

        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(request.full_url, "https://api.telegram.org/bottest-token/sendMessage")
        self.assertEqual(payload["chat_id"], "123")
        self.assertEqual(payload["text"], "Scout report")
        self.assertNotIn("parse_mode", payload)


if __name__ == "__main__":
    unittest.main()

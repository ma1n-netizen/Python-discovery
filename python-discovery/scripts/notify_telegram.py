"""Send a concise summary of the latest discovery report to Telegram."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


REPORT_PATH = Path(__file__).resolve().parents[1] / "data" / "latest.json"
TELEGRAM_MESSAGE_LIMIT = 4096


def _one_line(value: Any, limit: int = 300) -> str:
    return " ".join(str(value).split())[:limit]


def build_message(report_path: Path = REPORT_PATH) -> str:
    if not report_path.is_file():
        return "⚠️ Python Discovery Scout: файл data/latest.json не найден."

    raw_report = report_path.read_text(encoding="utf-8")
    if not raw_report.strip():
        return "⚠️ Python Discovery Scout: файл data/latest.json пуст."

    try:
        report = json.loads(raw_report)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Некорректный JSON в отчёте (строка {error.lineno})."
        ) from error

    if isinstance(report, list):
        findings = report
        generated_at = None
    elif isinstance(report, dict):
        findings = report.get("findings", report.get("items", []))
        generated_at = report.get("generated_at")
        if not isinstance(findings, list):
            raise ValueError("Поле findings в отчёте должно быть списком.")
    else:
        raise ValueError("Формат отчёта должен быть JSON-объектом или списком.")

    lines = [f"🛰 Python Discovery Scout — находок: {len(findings)}"]
    if generated_at:
        lines.append(f"Сформирован: {_one_line(generated_at, 100)}")

    for finding in findings[:10]:
        if isinstance(finding, dict):
            title = finding.get("title") or finding.get("name") or "Без названия"
            analysis = finding.get("analysis")
            analysis = analysis if isinstance(analysis, dict) else {}
            category = analysis.get("category") or finding.get("category")
            line = f"• {_one_line(title)}"
            if category:
                line += f" ({_one_line(category, 80)})"
            url = finding.get("url")
            if url:
                line += f"\n  {_one_line(url, 300)}"
        else:
            line = f"• {_one_line(finding)}"

        current_length = len("\n".join(lines))
        addition = f"\n{line}"
        if current_length + len(addition) > TELEGRAM_MESSAGE_LIMIT:
            if current_length + len("\n…") <= TELEGRAM_MESSAGE_LIMIT:
                lines.append("…")
            break
        lines.append(line)

    return "\n".join(lines)


def send_message(text: str, token: str, chat_id: str) -> None:
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps(
        {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": True,
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(
            f"Telegram API вернул HTTP {error.code}: {detail}"
        ) from error
    except urllib.error.URLError as error:
        raise RuntimeError(
            f"Не удалось связаться с Telegram API: {error.reason}"
        ) from error

    if not isinstance(result, dict):
        raise RuntimeError("Telegram API вернул ответ неожиданного формата.")
    if not result.get("ok"):
        description = result.get("description", "неизвестная ошибка API")
        raise RuntimeError(f"Telegram API отклонил сообщение: {description}")


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise RuntimeError(
            "Задайте секреты TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID."
        )

    send_message(build_message(), token, chat_id)
    print("Telegram report sent.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as error:
        raise SystemExit(f"Telegram notification failed: {error}") from error

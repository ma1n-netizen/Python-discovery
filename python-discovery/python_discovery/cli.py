"""Command-line entry point for the Web Development Scout."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .ollama_agent import OllamaAgent, OllamaError
from .report import build_report, write_report
from .sources import collect_sources


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Find and analyze recent web development discoveries."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/latest.json"),
        help="Path to the JSON report (default: data/latest.json).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Maximum findings in the report (1-100).",
    )
    parser.add_argument(
        "--model",
        default=os.getenv("OLLAMA_MODEL", "qwen2.5:0.5b"),
        help="Ollama model name (default: OLLAMA_MODEL or qwen2.5:0.5b).",
    )
    parser.add_argument(
        "--ollama-url",
        default=os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"),
        help="Ollama base URL (default: OLLAMA_HOST or localhost).",
    )
    parser.add_argument(
        "--skip-analysis",
        action="store_true",
        help="Collect source data without calling Ollama.",
    )
    return parser.parse_args()


def main() -> int:
    args = _arguments()
    if not 1 <= args.limit <= 100:
        print("--limit must be between 1 and 100.", file=sys.stderr)
        return 2

    findings, source_reports = collect_sources(args.limit)
    analysis_error: str | None = None
    if args.skip_analysis:
        analysis_status = "skipped"
        for finding in findings:
            finding.analysis = {"status": "skipped"}
    elif not findings:
        analysis_status = "skipped"
    else:
        agent = OllamaAgent(model=args.model, base_url=args.ollama_url)
        try:
            analyses = agent.analyze(findings)
        except OllamaError as exc:
            analysis_status = "error"
            analysis_error = str(exc)
            for finding in findings:
                finding.analysis = {
                    "status": "error",
                    "error": analysis_error,
                }
        else:
            fallback_count = sum(
                result["status"] == "fallback" for result in analyses.values()
            )
            analysis_status = "partial" if fallback_count else "ok"
            if fallback_count:
                analysis_error = (
                    f"Used fallback analysis for {fallback_count} finding(s)."
                )
            for finding in findings:
                finding.analysis = analyses[finding.id]

    report = build_report(
        findings=findings,
        source_reports=source_reports,
        model=args.model,
        analysis_status=analysis_status,
        analysis_error=analysis_error,
    )
    try:
        write_report(report, args.output)
    except OSError as exc:
        print(f"Could not write JSON report to {args.output}: {exc}", file=sys.stderr)
        return 1

    print(
        f"Saved {len(findings)} finding(s) to {args.output} "
        f"(analysis: {analysis_status})."
    )
    if analysis_error:
        print(analysis_error, file=sys.stderr)
    for source_name, source_report in source_reports.items():
        print(
            f"- {source_name}: {source_report['status']} "
            f"({source_report['fetched_count']} item(s))"
        )
        if source_report["error"]:
            print(f"  {source_report['error']}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import io
import json
import urllib.error
import unittest
from unittest.mock import patch

from python_discovery.models import Finding
from python_discovery.ollama_agent import OllamaAgent, OllamaError


class OllamaResponseTests(unittest.TestCase):
    def test_analyze_returns_explicit_fallback_after_request_retries_fail(self) -> None:
        finding = Finding(
            id="hackernews:123",
            source="hackernews",
            title="New CSS tool",
            url="https://example.com/123",
            summary="A discovery.",
        )

        with patch(
            "python_discovery.ollama_agent.urllib.request.urlopen",
            side_effect=urllib.error.URLError("offline"),
        ) as urlopen:
            results = OllamaAgent().analyze([finding])

        self.assertEqual(urlopen.call_count, 2)
        self.assertEqual(results[finding.id]["status"], "fallback")
        self.assertIn("Ollama request failed", results[finding.id]["error"])
        self.assertEqual(results[finding.id]["category"], "other")

    def test_analyze_retries_only_findings_missing_from_model_response(self) -> None:
        findings = [
            Finding(
                id=f"hackernews:{item_id}",
                source="hackernews",
                title=f"Finding {item_id}",
                url=f"https://example.com/{item_id}",
                summary="A discovery.",
            )
            for item_id in ("123", "456")
        ]
        requests = []

        def respond(request, timeout):
            submitted = json.loads(
                json.loads(request.data)["messages"][1]["content"]
            )["findings"]
            requests.append(submitted)
            returned = submitted if len(requests) == 2 else submitted[:1]
            analyses = [
                {
                    "id": finding["id"],
                    "summary": "A JavaScript utility.",
                    "why_it_matters": "It was recently announced.",
                    "category": "javascript_library",
                    "tags": ["utility"],
                    "relevance_score": 83,
                    "recommendation": "изучить",
                }
                for finding in returned
            ]
            response = {
                "message": {"content": json.dumps({"analyses": analyses})}
            }
            return io.BytesIO(json.dumps(response).encode())

        with patch(
            "python_discovery.ollama_agent.urllib.request.urlopen",
            side_effect=respond,
        ) as urlopen:
            results = OllamaAgent().analyze(findings)

        self.assertEqual(urlopen.call_count, 2)
        self.assertEqual([finding["id"] for finding in requests[1]], ["hackernews:456"])
        self.assertEqual(set(results), {finding.id for finding in findings})

    def test_analyze_sends_findings_in_bounded_batches(self) -> None:
        findings = [
            Finding(
                id=f"hackernews:{item_id}",
                source="hackernews",
                title=f"Finding {item_id}",
                url=f"https://example.com/{item_id}",
                summary="A discovery.",
            )
            for item_id in range(22)
        ]

        def respond(request, timeout):
            payload = json.loads(request.data)
            self.assertEqual(payload["options"]["num_predict"], 1024)
            schema = payload["format"]["properties"]["analyses"]["items"][
                "properties"
            ]
            self.assertEqual(schema["summary"]["maxLength"], 100)
            self.assertEqual(schema["tags"]["maxItems"], 3)
            submitted = json.loads(payload["messages"][1]["content"])["findings"]
            self.assertLessEqual(len(submitted), 5)
            analyses = [
                {
                    "id": finding["id"],
                    "summary": "A JavaScript utility.",
                    "why_it_matters": "It was recently announced.",
                    "category": "javascript_library",
                    "tags": ["utility"],
                    "relevance_score": 83,
                    "recommendation": "изучить",
                }
                for finding in submitted
            ]
            response = {
                "message": {"content": json.dumps({"analyses": analyses})}
            }
            return io.BytesIO(json.dumps(response).encode())

        with patch(
            "python_discovery.ollama_agent.urllib.request.urlopen",
            side_effect=respond,
        ) as urlopen:
            results = OllamaAgent().analyze(findings)

        self.assertEqual(urlopen.call_count, 5)
        self.assertTrue(
            all(call.kwargs["timeout"] == 90 for call in urlopen.call_args_list)
        )
        self.assertEqual(set(results), {finding.id for finding in findings})

    def test_analysis_json_is_validated_and_indexed_by_finding_id(self) -> None:
        response = {
            "analyses": [
                {
                    "id": "hackernews:123",
                    "summary": "A JavaScript utility.",
                    "why_it_matters": "It was recently announced.",
                    "category": "javascript_library",
                    "tags": ["utility"],
                    "relevance_score": 83,
                    "recommendation": "изучить",
                }
            ]
        }
        result = OllamaAgent.parse_analyses(
            json.dumps(response), {"hackernews:123"}
        )

        self.assertEqual(result["hackernews:123"]["status"], "ok")
        self.assertEqual(result["hackernews:123"]["relevance_score"], 83)
        self.assertEqual(result["hackernews:123"]["category"], "javascript_library")

    def test_analysis_rejects_missing_or_invalid_result(self) -> None:
        with self.assertRaises(OllamaError):
            OllamaAgent.parse_analyses('{"analyses":[]}', {"pypi:missing"})

        with self.assertRaises(OllamaError):
            OllamaAgent.parse_analyses("not json", {"pypi:missing"})

        malformed_entry = {
            "analyses": [
                {
                    "id": ["not", "an", "id"],
                    "summary": "",
                    "why_it_matters": "",
                    "category": [],
                    "tags": [],
                    "relevance_score": 0,
                    "recommendation": [],
                }
            ]
        }
        with self.assertRaises(OllamaError):
            OllamaAgent.parse_analyses(
                json.dumps(malformed_entry), {"pypi:missing"}
            )


if __name__ == "__main__":
    unittest.main()

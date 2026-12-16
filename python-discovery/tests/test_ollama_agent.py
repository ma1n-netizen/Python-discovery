from __future__ import annotations

import json
import unittest

from python_discovery.ollama_agent import OllamaAgent, OllamaError


class OllamaResponseTests(unittest.TestCase):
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

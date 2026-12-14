from __future__ import annotations

import json
import unittest

from python_discovery.ollama_agent import OllamaAgent, OllamaError


class OllamaResponseTests(unittest.TestCase):
    def test_analysis_json_is_validated_and_indexed_by_finding_id(self) -> None:
        response = {
            "analyses": [
                {
                    "id": "pypi:cool-lib",
                    "summary": "A Python utility.",
                    "why_it_matters": "It was newly published.",
                    "tags": ["utility"],
                    "relevance_score": 83,
                    "recommendation": "изучить",
                }
            ]
        }
        result = OllamaAgent.parse_analyses(
            json.dumps(response), {"pypi:cool-lib"}
        )

        self.assertEqual(result["pypi:cool-lib"]["status"], "ok")
        self.assertEqual(result["pypi:cool-lib"]["relevance_score"], 83)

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

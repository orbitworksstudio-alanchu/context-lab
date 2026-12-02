"""Temporary mini-projects for tests."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict

REPO = Path(__file__).resolve().parent.parent
EXAMPLE = REPO / "examples" / "library-app"

PROMPT = """---
name: test-prompt
version: 1
---
Project {project}. Task: {task}
{context}
"""


def manifest_dict(**overrides: Any) -> Dict[str, Any]:
    data = {
        "schema_version": 1,
        "name": "mini",
        "include": ["src/**", "docs/**"],
        "pinned": ["README.md"],
        "weights": [{"pattern": "src/**", "weight": 0.1}],
        "budget_tokens": 400,
        "min_relevance": 0.1,
        "near_duplicate_threshold": 0.8,
        "prompt": "prompt.md",
    }
    data.update(overrides)
    return data


class ProjectCase(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="contextlab-test-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.write("README.md", "Mini project for tests.\n")
        self.write("prompt.md", PROMPT)
        self.write("src/billing.py", "def invoice_total(items):\n    return sum(item.price for item in items)\n")
        self.write("src/shipping.py", "def shipping_cost(weight_kg):\n    return 5 + weight_kg * 2\n")
        self.write("docs/billing.md", "Invoices add up item prices. Billing happens monthly.\n")

    def write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def manifest_path(self, **overrides: Any) -> Path:
        return self.write("context.json", json.dumps(manifest_dict(**overrides)))

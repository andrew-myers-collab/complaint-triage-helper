"""Rule 7: no decision phrase in the tool source or the default flow."""

import ast
import json
import os
import unittest

from ctriage import guard
from tests.util import ROOT, SAMPLES

PKG = os.path.join(ROOT, "ctriage")


def strings_in(path):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    found = [n.value for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    return found + [text]  # also scan comments and raw text


class Guard(unittest.TestCase):
    def test_source_has_no_decision_phrase(self):
        scanned = 0
        for name in sorted(os.listdir(PKG)):
            if not name.endswith(".py") or name == "guard.py":
                continue
            scanned += 1
            for s in strings_in(os.path.join(PKG, name)):
                self.assertEqual(guard.find_phrases(s), [], f"{name}: {s[:60]!r}")
        self.assertGreaterEqual(scanned, 8)

    def test_sample_flow_has_no_decision_phrase(self):
        with open(os.path.join(SAMPLES, "flows", "demo-intake.json"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertEqual(guard.find_phrases(text), [])
        flow = json.loads(text)
        for txt in [n["text"] for n in flow["nodes"].values()] + list(flow["flags"].values()):
            self.assertEqual(guard.find_phrases(txt), [])
        self.assertEqual(guard.find_phrases("This IS Reportable"), ["is reportable"])


if __name__ == "__main__":
    unittest.main()

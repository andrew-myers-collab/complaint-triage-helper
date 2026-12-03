import unittest

from ctriage.cli import build_parser
from ctriage.decide import Refused, decide
from ctriage.record import canonical_hash
from tests.util import TempDirMixin

RATIONALE = "Reviewed the reporter e-mail and the call notes in full."


class Decide(TempDirMixin, unittest.TestCase):
    def test_refused_when_record_has_errors(self):
        rec = self.record("incomplete", 4, "2026-05-02")
        with self.assertRaises(Refused):
            decide(rec, "Reviewer text", "Reviewer", RATIONALE, "2026-05-03")
        self.assertIsNone(rec["decision"])

    def test_refused_short_rationale(self):
        rec = self.record()
        with self.assertRaises(Refused):
            decide(rec, "Reviewer text", "Reviewer", "  too short reason  ", "2026-03-05")
        self.assertIsNone(rec["decision"])

    def test_refused_when_decision_exists(self):
        rec = self.record()
        decide(rec, "First", "Reviewer", RATIONALE, "2026-03-05")
        with self.assertRaises(Refused):
            decide(rec, "Second", "Reviewer", RATIONALE, "2026-03-06")
        self.assertEqual(rec["decision"]["decision"], "First")

    def test_stored_text_equals_input(self):
        rec = self.record()
        text = "  Free text exactly as typed: café, 50%, \"quotes\"  "
        decide(rec, text, "QA reviewer (demo)", RATIONALE, "2026-03-05")
        d = rec["decision"]
        self.assertEqual((d["decision"], d["by"], d["rationale"], d["date"]),
                         (text, "QA reviewer (demo)", RATIONALE, "2026-03-05"))
        self.assertEqual(d["record_sha256"], canonical_hash(rec))

    def test_no_default_decision(self):
        parser = build_parser()
        sub = parser._subparsers._group_actions[0].choices["decide"]
        action = next(a for a in sub._actions if a.dest == "decision")
        self.assertTrue(action.required)
        self.assertIsNone(action.default)
        with self.assertRaises(SystemExit) as cm, self._quiet():
            parser.parse_args(["decide", "r.json", "--by", "R", "--rationale", RATIONALE])
        self.assertEqual(cm.exception.code, 2)
        self.assertIsNone(self.record()["decision"])

    def _quiet(self):
        import contextlib
        import io
        return contextlib.redirect_stderr(io.StringIO())


if __name__ == "__main__":
    unittest.main()

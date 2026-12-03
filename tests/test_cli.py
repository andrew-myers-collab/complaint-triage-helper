import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest

from ctriage.cli import main
from tests.util import SAMPLES

FLOW = os.path.join(SAMPLES, "flows", "demo-intake.json")


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class Cli(unittest.TestCase):
    def test_exit_0(self):
        self.assertEqual(run("flow-check", FLOW)[0], 0)
        code, out, _ = run("demo")
        self.assertEqual(code, 0)
        self.assertIn("Complaint intake CT-DEMO-0002 (flow DEMO-INTAKE 1.0)", out)
        self.assertIn("Reportability decision: NOT MADE. This tool does not decide reportability.", out)
        self.assertIn("+30 calendar days 2026-04-02; +5 work days 2026-03-10", out)
        code, out, _ = run("--format", "json", "report", os.path.join(SAMPLES, "records", "CT-DEMO-0002.json"))
        self.assertEqual((code, json.loads(out)["record_id"]), (0, "CT-DEMO-0002"))
        self.assertIn("## Points for the reviewer",
                      run("report", os.path.join(SAMPLES, "records", "CT-DEMO-0003.json"), "--format", "md")[1])

    def test_exit_1(self):
        code, out, _ = run("flow-check", os.path.join(SAMPLES, "flows", "bad-flow.json"))
        self.assertEqual(code, 1)
        for rule in ("FLW001", "FLW003", "FLW004", "FLW006"):
            self.assertIn(rule, out)
        self.assertEqual(run("check", os.path.join(SAMPLES, "records", "CT-DEMO-0004.json"))[0], 1)
        self.assertEqual(run("check", os.path.join(SAMPLES, "records", "CT-DEMO-0005.json"))[0], 1)
        with tempfile.TemporaryDirectory() as tmp:
            rec = shutil.copy(os.path.join(SAMPLES, "records", "CT-DEMO-0002.json"), tmp)
            args = ("decide", rec, "--decision", "Reviewer text", "--by", "Reviewer")
            self.assertEqual(run(*args, "--rationale", "short")[0], 1)
            self.assertEqual(run(*args, "--rationale", "Reviewed all intake answers and notes.",
                                 "--date", "2026-03-05")[0], 0)
            self.assertEqual(run(*args, "--rationale", "Reviewed all intake answers and notes.")[0], 1)
            self.assertEqual(run("check", rec)[0], 0)

    def test_exit_2(self):
        self.assertEqual(run("check", os.path.join(SAMPLES, "no-such-file.json"))[0], 2)
        self.assertEqual(run("bogus")[0], 2)
        with tempfile.TemporaryDirectory() as tmp:
            answers = os.path.join(tmp, "a.json")
            with open(answers, "w", encoding="utf-8") as fh:
                json.dump({"q_event": {"answer": "x", "reason": ""}}, fh)
            out = os.path.join(tmp, "r.json")
            self.assertEqual(run("run", FLOW, "--out", out, "--entered-by", "R", "--answers", answers)[0], 2)
            self.assertFalse(os.path.exists(out))
            good = os.path.join(SAMPLES, "answers", "injury-mention.json")
            self.assertEqual(run("run", FLOW, "--out", out, "--entered-by", "R", "--answers", good,
                                 "--today", "2026-03-04")[0], 0)
            with open(out, encoding="utf-8") as fh:
                self.assertEqual(json.load(fh)["record_id"], "CT-DEMO-0001")
            self.assertEqual(run("run", FLOW, "--out", out, "--entered-by", "R", "--answers", good)[0], 2)


if __name__ == "__main__":
    unittest.main()

import json
import os
import tempfile
import unittest

from ctriage.flow import UsageError
from ctriage.runner import REASON_PROMPT, normalize, run_flow
from ctriage.samples import write_samples
from tests.util import SAMPLES, TempDirMixin, answers, demo_flow


def flag_ids(record):
    return [f["id"] for f in record["flags"]]


class ScriptedRun(TempDirMixin, unittest.TestCase):
    def test_cosmetic_packaging_has_no_flags(self):
        rec = self.record("cosmetic-packaging", 1, "2026-02-11")
        self.assertEqual(flag_ids(rec), [])
        self.assertEqual(rec["decision"], None)
        self.assertEqual(rec["answers"][5]["answer"], "no")  # "n" stored as "no"

    def test_injury_mention_raises_flag_and_dates(self):
        rec = self.record()
        self.assertEqual(flag_ids(rec), ["INJURY_MENTIONED"])
        self.assertEqual(rec["record_id"], "CT-DEMO-0002")
        self.assertEqual(rec["reference_dates"]["plus_5_work_days"], "2026-03-10")

    def test_malfunction_raises_flag(self):
        rec = self.record("malfunction-no-injury", 3, "2026-04-15")
        self.assertEqual(flag_ids(rec), ["MALFUNCTION_DESCRIBED"])
        nodes = [a["node"] for a in rec["answers"]]
        self.assertNotIn("q_injury_detail", nodes)
        self.assertIn("q_recurrence", nodes)

    def test_incomplete_records_empty_values(self):
        rec = self.record("incomplete", 4, "2026-05-02")
        by = {a["node"]: a for a in rec["answers"]}
        self.assertEqual(by["q_catalog"]["answer"], "")
        self.assertEqual(by["q_injury"]["reason"], "")
        self.assertIsNone(by["q_event"]["reason"])
        self.assertNotIn("q_lot", by)  # optional node with no answer is skipped

    def test_bad_answer_types_and_missing_answer_exit_2(self):
        for node, bad in (("q_injury", "maybe"), ("q_aware", "03/03/2026"), ("q_units", "two"),
                          ("q_labeled", "sometimes"), ("q_aware", "2026-02-30")):
            a = answers("injury-mention")
            a[node]["answer"] = bad
            with self.assertRaises(UsageError, msg=f"{node}={bad}"):
                run_flow(self.flow_path, "Complaint handler", "CT-DEMO-0001", answers=a, today="2026-03-04")
        a = answers("injury-mention")
        del a["q_units"]
        with self.assertRaises(UsageError):
            run_flow(self.flow_path, "Complaint handler", "CT-DEMO-0001", answers=a, today="2026-03-04")

    def test_interactive_run_with_patched_input(self):
        replies = iter([
            "Kit lid cracked.",                 # q_event
            "DEMO-1001", "label photo",         # q_catalog + reason
            "",                                 # q_lot (optional, skipped)
            "YES", "per caller",                # q_labeled
            "perhaps", "n", "caller said no",   # q_injury: bad answer, then good
            "no", "no failure",                 # q_malfunction
            "y", "lid only",                    # q_packaging
            "expected",                         # q_returned
            "x", "1.5",                         # q_units: bad, then good
            "Distributor",                      # q_reporter
            "2026-06-01", "call log",           # q_aware
            "",                                 # q_notes
        ])
        prompts, said = [], []

        def fake_input(prompt):
            prompts.append(prompt)
            return next(replies)

        rec = run_flow(self.flow_path, "Customer service", "CT-DEMO-0009", ask=fake_input, say=said.append,
                       today="2026-06-02")
        self.assertEqual(len(said), 2)
        self.assertEqual(sum(p.startswith(REASON_PROMPT) for p in prompts), 6)
        by = {a["node"]: a for a in rec["answers"]}
        self.assertEqual((by["q_labeled"]["answer"], by["q_reporter"]["answer"]), ("yes", "distributor"))
        self.assertEqual(by["q_units"]["answer"], "1.5")
        self.assertEqual(flag_ids(rec), [])

    def test_yes_no_synonyms(self):
        node = demo_flow()["nodes"]["q_packaging"]
        for raw, want in (("y", "yes"), ("Yes", "yes"), (" YES ", "yes"), ("n", "no"), ("No", "no")):
            self.assertEqual(normalize(node, raw), want)
        for raw in ("yep", "1", "true"):
            with self.assertRaises(ValueError):
                normalize(node, raw)

    def test_committed_samples_match_generator(self):
        with tempfile.TemporaryDirectory() as tmp:
            for path in write_samples(tmp):
                rel = os.path.relpath(path, tmp)
                with open(path, encoding="utf-8") as a, open(os.path.join(SAMPLES, rel), encoding="utf-8") as b:
                    self.assertEqual(json.load(a), json.load(b), rel)


if __name__ == "__main__":
    unittest.main()

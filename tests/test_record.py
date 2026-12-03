import copy
import hashlib
import os
import unittest

from ctriage.decide import decide
from ctriage.flow import load_flow
from ctriage.record import canonical_hash, check_record, load_record, next_record_id, save_record
from tests.util import SAMPLES, TempDirMixin, demo_flow


def ids(findings):
    return [f["id"] for f in findings]


class RecordRules(TempDirMixin, unittest.TestCase):
    def test_rec001_required_answer_missing(self):
        rec = self.record("incomplete", 4, "2026-05-02")
        self.assertIn("REC001", ids(check_record(rec)))
        # With the flow: a required node missing from the path also fires.
        rec2 = self.record("cosmetic-packaging", 1, "2026-02-11")
        rec2["answers"] = [a for a in rec2["answers"] if a["node"] != "q_units"]
        found = [f for f in check_record(rec2, demo_flow()) if f["id"] == "REC001"]
        self.assertEqual([f["where"] for f in found], ["q_units"])

    def test_rec002_empty_reason(self):
        rec = self.record("incomplete", 4, "2026-05-02")
        where = [f["where"] for f in check_record(rec, demo_flow()) if f["id"] == "REC002"]
        self.assertEqual(where, ["q_catalog", "q_injury"])

    def test_rec003_aware_after_created(self):
        rec = self.record("cosmetic-packaging", 1, "2026-02-11")
        self.assertNotIn("REC003", ids(check_record(rec)))
        rec["created"] = "2026-02-09T09:00:00"
        self.assertIn("REC003", ids(check_record(rec)))

    def test_rec004_edit_after_decision(self):
        rec = self.record()
        decide(rec, "Reviewer text", "Reviewer", "Reviewed the report and the follow-up call notes.", "2026-03-05")
        self.assertNotIn("REC004", ids(check_record(rec)))
        rec["answers"][0]["answer"] += " (edited)"
        self.assertIn("REC004", ids(check_record(rec)))

    def test_rec005_flags_without_decision(self):
        rec = self.record()
        found = [f for f in check_record(rec) if f["id"] == "REC005"]
        self.assertEqual(found[0]["sev"], "WARN")
        self.assertEqual(check_record(self.record("cosmetic-packaging", 1, "2026-02-11")), [])

    def test_rec006_flow_file_differs(self):
        rec = self.record()
        flow, sha = load_flow(self.flow_path)
        self.assertNotIn("REC006", ids(check_record(rec, flow, sha)))
        self.assertIn("REC006", ids(check_record(rec, flow, hashlib.sha256(b"other").hexdigest())))

    def test_canonical_hash_stable(self):
        rec = self.record()
        h = canonical_hash(rec)
        shuffled = dict(reversed(list(copy.deepcopy(rec).items())))
        self.assertEqual(canonical_hash(shuffled), h)
        rec["decision"] = {"decision": "x"}
        self.assertEqual(canonical_hash(rec), h)  # decision key is left out
        path = os.path.join(self.tmp, "r.json")
        save_record(path, rec)
        self.assertEqual(canonical_hash(load_record(path)), h)

    def test_hash_changes_on_edit_and_next_id(self):
        rec = self.record()
        h = canonical_hash(rec)
        rec["answers"][3]["reason"] += "."
        self.assertNotEqual(canonical_hash(rec), h)
        self.assertEqual(next_record_id(os.path.join(SAMPLES, "records")), "CT-DEMO-0006")
        self.assertEqual(next_record_id(os.path.join(self.tmp, "empty")), "CT-DEMO-0001")


if __name__ == "__main__":
    unittest.main()

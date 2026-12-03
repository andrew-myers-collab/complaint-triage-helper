import unittest

from ctriage import guard
from ctriage.flow import check_flow, walk_order
from ctriage.samples import bad_flow
from tests.util import demo_flow


def ids(findings):
    return sorted({f["id"] for f in findings})


class FlowRules(unittest.TestCase):
    def test_good_flow_is_silent(self):
        self.assertEqual(check_flow(demo_flow()), [])

    def test_flw001_bad_target_and_start(self):
        f = demo_flow()
        f["nodes"]["q_event"]["next"] = "q_nowhere"
        f["start"] = "q_missing"
        found = [x for x in check_flow(f) if x["id"] == "FLW001"]
        self.assertEqual({x["where"] for x in found}, {"start", "q_event"})

    def test_flw002_unreachable(self):
        f = demo_flow()
        f["nodes"]["q_orphan"] = {"type": "text", "text": "Orphan", "reason": False, "next": "end"}
        found = [x for x in check_flow(f) if x["id"] == "FLW002"]
        self.assertEqual([x["where"] for x in found], ["q_orphan"])
        self.assertEqual(found[0]["sev"], "WARN")

    def test_flw003_cycle(self):
        f = demo_flow()
        f["nodes"]["q_notes"]["next"] = "q_aware"
        self.assertIn("FLW003", ids(check_flow(f)))

    def test_flw004_next_map_and_flag_key(self):
        f = demo_flow()
        del f["nodes"]["q_injury"]["next"]["no"]
        f["nodes"]["q_labeled"]["flags"]["maybe"] = ["USE_UNKNOWN"]
        msgs = [x["msg"] for x in check_flow(f) if x["id"] == "FLW004"]
        self.assertEqual(len(msgs), 2)

    def test_flw005_unknown_flag_and_no_end(self):
        f = demo_flow()
        f["nodes"]["q_injury"]["flags"]["yes"] = ["NOT_DEFINED"]
        self.assertIn("FLW005", ids(check_flow(f)))
        g = {"start": "a", "flags": {}, "nodes": {"a": {"type": "text", "text": "A", "next": "b"},
                                                  "b": {"type": "text", "text": "B", "next": "a"}}}
        msgs = [x["msg"] for x in check_flow(g) if x["id"] == "FLW005"]
        self.assertTrue(any("reaches" in m for m in msgs))

    def test_flw006_decision_phrase_in_node_and_flag(self):
        f = demo_flow()
        f["nodes"]["q_event"]["text"] = "Event " + guard.PHRASES[1].upper()
        f["flags"]["RECURRENCE"] = "Trend " + guard.PHRASES[4]
        self.assertEqual(len([x for x in check_flow(f) if x["id"] == "FLW006"]), 2)

    def test_flw007_flags_without_reason(self):
        f = demo_flow()
        f["nodes"]["q_injury"]["reason"] = False
        found = [x for x in check_flow(f) if x["id"] == "FLW007"]
        self.assertEqual([(x["where"], x["sev"]) for x in found], [("q_injury", "WARN")])

    def test_bad_flow_has_planted_ids_and_walk_order(self):
        self.assertEqual(ids(check_flow(bad_flow())), ["FLW001", "FLW003", "FLW004", "FLW006"])
        order = walk_order(demo_flow())
        self.assertEqual(order[:5], ["q_event", "q_catalog", "q_lot", "q_labeled", "q_injury"])
        self.assertEqual(order[5:7], ["q_injury_detail", "q_malfunction"])
        self.assertEqual(len(order), len(demo_flow()["nodes"]))


if __name__ == "__main__":
    unittest.main()

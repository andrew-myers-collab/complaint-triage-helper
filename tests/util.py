"""Shared test helpers."""

import copy
import os
import tempfile

from ctriage.samples import ANSWERS, DEMO_FLOW, _write_json, make_record

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")


def demo_flow():
    return copy.deepcopy(DEMO_FLOW)


def answers(name):
    return copy.deepcopy(ANSWERS[name])


class TempDirMixin:
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.flow_path = os.path.join(self.tmp, "flow.json")
        _write_json(self.flow_path, DEMO_FLOW)

    def tearDown(self):
        self._tmp.cleanup()

    def record(self, name="injury-mention", number=2, today="2026-03-04"):
        return make_record(self.flow_path, name, number, today)

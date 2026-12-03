"""Synthetic sample data: flows, answer files, and records. All text is fictional."""

import json
import os

from . import guard
from .decide import decide
from .record import save_record
from .runner import run_flow

REVIEW = "A qualified person must review it against the company MDR procedure."


def _node(kind, text, nxt, reason=True, **extra):
    return {"type": kind, "text": text, "reason": reason, "next": nxt, **extra}


DEMO_FLOW = {
    "flow_id": "DEMO-INTAKE",
    "version": "1.0",
    "start": "q_event",
    "nodes": {
        "q_event": _node("text", "Describe the event in the reporter's words.", "q_catalog", reason=False),
        "q_catalog": _node("text", "DEMO catalog number of the device (for example DEMO-1001).", "q_lot"),
        "q_lot": _node("text", "Lot number, if known.", "q_labeled", reason=False, required=False),
        "q_labeled": _node("choice", "Was the device used as labeled, according to the reporter?", "q_injury",
                           choices=["yes", "no", "unknown"],
                           flags={"no": ["USE_NOT_AS_LABELED"], "unknown": ["USE_UNKNOWN"]}),
        "q_injury": _node("yes_no", "Does the report mention any injury or medical treatment?",
                          {"yes": "q_injury_detail", "no": "q_malfunction"},
                          flags={"yes": ["INJURY_MENTIONED"]}),
        "q_injury_detail": _node("text", "Describe the injury or treatment as reported. Do not enter patient identity.",
                                 "q_malfunction"),
        "q_malfunction": _node("yes_no", "Does the report describe a device malfunction (the device did not "
                               "perform as intended)?", {"yes": "q_malfunction_detail", "no": "q_packaging"},
                               flags={"yes": ["MALFUNCTION_DESCRIBED"]}),
        "q_malfunction_detail": _node("text", "Describe the malfunction as reported.", "q_recurrence"),
        "q_recurrence": _node("choice", "Has the same problem been reported before for this device?", "q_returned",
                              choices=["first report", "known recurrence", "unknown"],
                              flags={"known recurrence": ["RECURRENCE"]}),
        "q_packaging": _node("yes_no", "Is the complaint about packaging, labeling, or appearance only?",
                             "q_returned"),
        "q_returned": _node("choice", "Has the device been returned for evaluation?", "q_units",
                            reason=False, choices=["yes", "no", "expected"]),
        "q_units": _node("number", "Number of units involved.", "q_reporter", reason=False),
        "q_reporter": _node("choice", "Reporter type.", "q_aware", reason=False,
                            choices=["clinician", "distributor", "sales representative", "patient", "other"]),
        "q_aware": _node("date", "Date the company first became aware of the event", "q_notes"),
        "q_notes": _node("text", "Other notes for the reviewer.", "end", reason=False, required=False),
    },
    "flags": {
        "INJURY_MENTIONED": "The report mentions an injury. " + REVIEW,
        "MALFUNCTION_DESCRIBED": "The report describes a device malfunction. " + REVIEW,
        "USE_NOT_AS_LABELED": "The reporter says the device was not used as labeled. A qualified person "
                              "must review the use and the labeling.",
        "USE_UNKNOWN": "The use of the device is not known. Ask the reporter for more information.",
        "RECURRENCE": "The same problem was reported before. A qualified person must review the trend.",
    },
}


def bad_flow():
    """A flow with FLW001, FLW003, FLW004, and FLW006 planted. The phrase comes from guard."""
    return {
        "flow_id": "DEMO-BAD",
        "version": "0.1",
        "start": "q_start",
        "nodes": {
            "q_start": _node("yes_no", "Was the device opened?", {"yes": "q_loop_a"}),
            "q_loop_a": _node("yes_no", "Loop step A?", {"yes": "q_loop_b", "no": "q_ghost"}),
            "q_loop_b": _node("yes_no", "Loop step B?", {"yes": "q_loop_a", "no": "q_final"}),
            "q_final": _node("text", "Confirm that the event " + guard.PHRASES[0] + ".", "end"),
        },
        "flags": {},
    }


def _a(answer, reason=""):
    return {"answer": answer, "reason": reason}


ANSWERS = {
    "cosmetic-packaging": {
        "q_event": _a("Outer carton of a DEMO-1001 kit arrived crushed; product inside looked intact."),
        "q_catalog": _a("DEMO-1001", "catalog number printed on the carton label photo"),
        "q_lot": _a("DEMO-LOT-07"),
        "q_labeled": _a("yes", "device was not used; complaint is about the carton"),
        "q_injury": _a("no", "intake call notes: no use, no person involved"),
        "q_malfunction": _a("n", "product was not used"),
        "q_packaging": _a("yes", "photo shows crushed outer carton only"),
        "q_returned": _a("expected"),
        "q_units": _a("2"),
        "q_reporter": _a("distributor"),
        "q_aware": _a("2026-02-10", "date of the intake call log entry DEMO-LOG-0110"),
    },
    "injury-mention": {
        "q_event": _a("Clinician says a DEMO-2002 instrument edge caught a glove during a procedure."),
        "q_catalog": _a("DEMO-2002", "catalog number given by the reporter"),
        "q_labeled": _a("yes", "reporter states normal use per the instructions for use"),
        "q_injury": _a("Y", 'reporter e-mail of 2026-03-03 says "minor cut, bandage applied"'),
        "q_injury_detail": _a("Minor cut to a staff member's finger; bandage applied.", "same e-mail"),
        "q_malfunction": _a("no", "reporter does not describe a device failure"),
        "q_packaging": _a("no", "complaint is not about packaging"),
        "q_returned": _a("no"),
        "q_units": _a("1"),
        "q_reporter": _a("clinician"),
        "q_aware": _a("2026-03-03", "date stamp of the reporter e-mail in the demo intake log"),
    },
    "malfunction-no-injury": {
        "q_event": _a("DEMO-3003 handpiece stopped after 10 seconds of use; procedure finished with a spare."),
        "q_catalog": _a("DEMO-3003", "catalog number on the returned unit label"),
        "q_lot": _a("DEMO-LOT-31"),
        "q_labeled": _a("yes", "reporter confirms use per the instructions for use"),
        "q_injury": _a("no", "reporter states no injury and no delay of treatment"),
        "q_malfunction": _a("yes", "device stopped during use"),
        "q_malfunction_detail": _a("Motor stopped; no smoke or heat noted.", "intake call notes"),
        "q_recurrence": _a("first report", "no earlier complaint for DEMO-3003 in the demo log"),
        "q_returned": _a("yes"),
        "q_units": _a("1"),
        "q_reporter": _a("sales representative"),
        "q_aware": _a("2026-04-14", "date of the sales representative call"),
        "q_notes": _a("Unit received at the demo returns desk."),
    },
    "incomplete": {
        "q_event": _a("Reporter says a DEMO kit was missing one part."),
        "q_catalog": _a("", ""),
        "q_labeled": _a("unknown", "reporter did not say"),
        "q_injury": _a("no", ""),
        "q_malfunction": _a("no", "missing part, not a malfunction"),
        "q_packaging": _a("yes", "kit content complaint"),
        "q_returned": _a("no"),
        "q_units": _a("1"),
        "q_reporter": _a("other"),
        "q_aware": _a("2026-05-01", "date of the web form entry"),
    },
}

# (record number, answers name, intake date)
RUNS = [
    (1, "cosmetic-packaging", "2026-02-11"),
    (2, "injury-mention", "2026-03-04"),
    (3, "malfunction-no-injury", "2026-04-15"),
    (4, "incomplete", "2026-05-02"),
]


def _write_json(path, data):
    with open(path, "wb") as fh:
        fh.write((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def make_record(flow_path, name, number, today):
    return run_flow(flow_path, "Complaint handler", f"CT-DEMO-{number:04d}", answers=ANSWERS[name], today=today)


def write_samples(out):
    """Write flows, answer files, and records under out. Return the list of written paths."""
    dirs = {d: os.path.join(out, d) for d in ("flows", "answers", "records")}
    for d in dirs.values():
        os.makedirs(d, exist_ok=True)
    written = []
    flow_path = os.path.join(dirs["flows"], "demo-intake.json")
    _write_json(flow_path, DEMO_FLOW)
    _write_json(os.path.join(dirs["flows"], "bad-flow.json"), bad_flow())
    written += [flow_path, os.path.join(dirs["flows"], "bad-flow.json")]
    for name, answers in ANSWERS.items():
        path = os.path.join(dirs["answers"], name + ".json")
        _write_json(path, answers)
        written.append(path)
    for number, name, today in RUNS:
        path = os.path.join(dirs["records"], f"CT-DEMO-{number:04d}.json")
        save_record(path, make_record(flow_path, name, number, today))
        written.append(path)
    # Record 5: a person decides, then someone edits the record (REC004).
    rec = make_record(flow_path, "malfunction-no-injury", 5, "2026-04-15")
    decide(rec, "Demo reviewer decision text, entered by the reviewer.", "Qualified reviewer (demo)",
           "Reviewed the malfunction details and the returned unit plan; see demo file DEMO-CF-0005.",
           "2026-04-20")
    rec["answers"][6]["reason"] = "intake call notes (edited after the decision)"
    path = os.path.join(dirs["records"], "CT-DEMO-0005.json")
    save_record(path, rec)
    written.append(path)
    return written

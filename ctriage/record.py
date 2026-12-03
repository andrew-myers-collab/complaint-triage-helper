"""Intake record files: load, save, hash, and check (rules REC001 to REC006)."""

import hashlib
import json
import os
import re
from datetime import date

from .flow import END, UsageError, finding, read_json

ID_PREFIX = "CT-DEMO-"
ID_RE = re.compile(r"^CT-DEMO-(\d{4})$")
KEYS = ("record_id", "flow_id", "flow_version", "flow_sha256", "entered_by", "created",
        "answers", "flags", "reference_dates", "decision")


def canonical_hash(record):
    """SHA-256 of the canonical JSON of the record without the decision key."""
    body = {k: v for k, v in record.items() if k != "decision"}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_record(path):
    record, _ = read_json(path, "record")
    if not isinstance(record, dict) or not isinstance(record.get("answers"), list):
        raise UsageError(f"{path}: not an intake record (no 'answers' list)")
    for key in KEYS:
        record.setdefault(key, None)
    return record


def save_record(path, record):
    """Write the record as UTF-8 JSON with LF line ends."""
    text = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
    with open(path, "wb") as fh:
        fh.write(text.encode("utf-8"))


def next_record_id(folder):
    """Return the next free CT-DEMO-NNNN ID among the JSON records in folder."""
    top = 0
    if os.path.isdir(folder):
        for name in os.listdir(folder):
            if not name.lower().endswith(".json"):
                continue
            try:
                with open(os.path.join(folder, name), encoding="utf-8") as fh:
                    rid = json.load(fh).get("record_id", "")
            except (OSError, ValueError, AttributeError):
                continue
            m = ID_RE.match(str(rid))
            if m:
                top = max(top, int(m.group(1)))
    return f"{ID_PREFIX}{top + 1:04d}"


def _parse_day(text):
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def _answered_path(record, flow):
    """Walk the flow along the recorded answers. Yield (node ID, node, entry or None)."""
    by_node = {a.get("node"): a for a in record["answers"]}
    nid, seen = flow["start"], set()
    while nid != END and nid in flow["nodes"] and nid not in seen:
        seen.add(nid)
        node, entry = flow["nodes"][nid], by_node.get(nid)
        yield nid, node, entry
        nxt = node.get("next")
        if isinstance(nxt, dict):
            if entry is None or entry.get("answer") not in nxt:
                return
            nxt = nxt[entry["answer"]]
        nid = nxt


def check_record(record, flow=None, flow_sha=None):
    """Return the REC findings. With a flow, use its required and reason settings."""
    out = []
    if flow is not None:
        for nid, node, entry in _answered_path(record, flow):
            if node.get("required", True) and (entry is None or str(entry.get("answer", "")) == ""):
                out.append(finding("REC001", "ERROR", nid, "required question has no answer"))
            if entry is not None and node.get("reason") and not (entry.get("reason") or "").strip():
                out.append(finding("REC002", "ERROR", nid, "reason or evidence is empty"))
    else:
        # Without the flow: an empty answer is recorded only for a required node,
        # and reason is null only when the node did not ask for one.
        for entry in record["answers"]:
            nid = entry.get("node", "?")
            if str(entry.get("answer", "")) == "":
                out.append(finding("REC001", "ERROR", nid, "required question has no answer"))
            if entry.get("reason") is not None and not str(entry["reason"]).strip():
                out.append(finding("REC002", "ERROR", nid, "reason or evidence is empty"))
    for entry in record["answers"]:
        if entry.get("node") == "q_aware":
            aware, created = _parse_day(entry.get("answer")), _parse_day(record.get("created"))
            if aware and created and aware > created:
                out.append(finding("REC003", "ERROR", "q_aware",
                                   f"awareness date {aware} is after the record created date {created}"))
    decision = record.get("decision")
    if decision is not None:
        if not isinstance(decision, dict) or decision.get("record_sha256") != canonical_hash(record):
            out.append(finding("REC004", "ERROR", "decision",
                               "record changed after the decision (record_sha256 does not match)"))
    elif record.get("flags"):
        out.append(finding("REC005", "WARN", "decision",
                           f"{len(record['flags'])} flag(s) and no decision recorded (open item for the reviewer)"))
    if flow_sha is not None and flow_sha != record.get("flow_sha256"):
        out.append(finding("REC006", "ERROR", "flow_sha256", "flow file differs from the flow used for this record"))
    return out


def has_error(findings):
    return any(f["sev"] == "ERROR" for f in findings)

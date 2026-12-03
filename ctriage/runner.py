"""Run a flow: ask each node, record the answer and its reason, collect flags."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .dates import reference_dates
from .flow import END, UsageError, check_flow, load_flow
from .record import has_error

REASON_PROMPT = "Reason or evidence for this answer"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def normalize(node, raw):
    """Return the answer in stored form, or raise ValueError with a message."""
    raw = str(raw).strip()
    if raw == "":
        if isinstance(node.get("next"), dict):
            raise ValueError("an answer is needed to choose the next question")
        return ""
    kind = node["type"]
    if kind == "yes_no":
        low = raw.lower()
        if low in ("y", "yes"):
            return "yes"
        if low in ("n", "no"):
            return "no"
        raise ValueError("answer y, yes, n, or no")
    if kind == "choice":
        for choice in node["choices"]:
            if raw.lower() == str(choice).lower():
                return str(choice)
        raise ValueError("answer one of: " + ", ".join(str(c) for c in node["choices"]))
    if kind == "date":
        try:
            if not DATE_RE.match(raw):
                raise ValueError
            return date.fromisoformat(raw).isoformat()
        except ValueError:
            raise ValueError("answer a date as YYYY-MM-DD") from None
    if kind == "number":
        try:
            if not Decimal(raw).is_finite():
                raise InvalidOperation
        except InvalidOperation:
            raise ValueError("answer a decimal number") from None
        return raw
    return raw


def _prompt(node):
    text = node["text"]
    if node["type"] == "yes_no":
        text += " [y/n]"
    elif node["type"] == "choice":
        text += " [" + " / ".join(str(c) for c in node["choices"]) + "]"
    elif node["type"] == "date":
        text += " [YYYY-MM-DD]"
    if not node.get("required", True):
        text += " (optional, press Enter to skip)"
    return text + ": "


def _ask(ask, prompt):
    try:
        return ask(prompt)
    except EOFError:
        raise UsageError("input ended before the flow was complete") from None


def _interactive_answer(node, ask, say):
    while True:
        try:
            return normalize(node, _ask(ask, _prompt(node)))
        except ValueError as exc:
            say(f"  Not accepted: {exc}. Try again.")


def _scripted_answer(nid, node, answers):
    item = answers.get(nid)
    if item is None:
        if node.get("required", True):
            raise UsageError(f"answers file has no answer for node {nid}")
        return "", ""
    if not isinstance(item, dict) or "answer" not in item:
        raise UsageError(f"answers file: node {nid} needs an object with an 'answer' key")
    try:
        answer = normalize(node, item["answer"])
    except ValueError as exc:
        raise UsageError(f"answers file: node {nid}: {exc}") from None
    return answer, str(item.get("reason", "") or "")


def run_flow(flow_path, entered_by, record_id, answers=None, today=None, ask=input, say=print):
    """Ask each node in order and return a new intake record (decision is null)."""
    flow, sha = load_flow(flow_path)
    if has_error(check_flow(flow)):
        raise UsageError(f"{flow_path}: the flow has errors; run flow-check first")
    if answers is not None and not isinstance(answers, dict):
        raise UsageError("answers file must be a JSON object")
    if today:
        try:
            created = date.fromisoformat(today).isoformat() + "T09:00:00"
        except ValueError:
            raise UsageError("--today must be YYYY-MM-DD") from None
    else:
        created = datetime.now().isoformat(timespec="seconds")
    entries, flags, refs = [], [], {}
    nid = flow["start"]
    while nid != END:
        node = flow["nodes"][nid]
        if answers is None:
            answer = _interactive_answer(node, ask, say)
            reason = ""
            if node.get("reason") and answer != "":
                reason = _ask(ask, REASON_PROMPT + ": ").strip()
        else:
            answer, reason = _scripted_answer(nid, node, answers)
        if answer != "" or node.get("required", True):
            entries.append({
                "node": nid,
                "question": node["text"],
                "answer": answer,
                "reason": reason if node.get("reason") else None,
                "time": created if today else datetime.now().isoformat(timespec="seconds"),
            })
        for fid in node.get("flags", {}).get(answer, []):
            if fid not in flags:
                flags.append(fid)
        if nid == "q_aware" and node["type"] == "date" and answer:
            refs = reference_dates(answer)
        nxt = node["next"]
        nid = nxt[answer] if isinstance(nxt, dict) else nxt
    return {
        "record_id": record_id,
        "flow_id": flow.get("flow_id"),
        "flow_version": flow.get("version"),
        "flow_sha256": sha,
        "entered_by": entered_by,
        "created": created,
        "answers": entries,
        # Keep the flag text with the ID so the record reads without the flow file.
        "flags": [{"id": fid, "text": flow.get("flags", {}).get(fid, "")} for fid in flags],
        "reference_dates": refs,
        "decision": None,
    }

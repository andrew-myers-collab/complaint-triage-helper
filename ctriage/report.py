"""Print an intake record and rule findings as text, Markdown, or JSON."""

import json

from .dates import LABEL

NO_DECISION = ("Reportability decision: NOT MADE. This tool does not decide reportability. "
               "Decision by: ____ Date: ____")


def _flags(record):
    # Accept flag objects ({"id", "text"}) or bare flag IDs.
    for f in record.get("flags") or []:
        yield (f.get("id"), f.get("text", "")) if isinstance(f, dict) else (f, "")


def _ref_line(refs):
    return (f"Reference dates only: aware {refs['aware']}; +30 calendar days "
            f"{refs['plus_30_calendar_days']}; +5 work days {refs['plus_5_work_days']}")


def render_text(record):
    lines = [
        f"Complaint intake {record['record_id']} (flow {record['flow_id']} {record['flow_version']})",
        f"  Entered by: {record['entered_by']}  Created: {record['created']}",
        f"  Flow SHA-256: {record['flow_sha256']}",
        "Answers",
    ]
    for a in record["answers"]:
        lines.append(f"  Q: {a['question']}  A: {a['answer'] if a['answer'] != '' else '(no answer)'}")
        if a.get("reason") is not None:
            lines.append(f"     Reason: {a['reason'] or '(empty)'}")
    lines.append("Points for the reviewer")
    flags = list(_flags(record))
    lines += [f"  - {fid}: {text}" for fid, text in flags] or ["  (none)"]
    refs = record.get("reference_dates") or {}
    if refs:
        lines += [_ref_line(refs), f"  {LABEL}"]
    else:
        lines.append("Reference dates: none (no awareness date recorded)")
    lines += _decision_lines(record.get("decision"))
    return "\n".join(lines)


def _decision_lines(d, md=False):
    if d is None:
        return [NO_DECISION]
    b = "**" if md else ""
    return [
        f"{b}Reportability decision (entered by a person):{b} {d.get('decision')}",
        f"  Decision by: {d.get('by')}  Date: {d.get('date')}",
        f"  Rationale: {d.get('rationale')}",
        f"  Record SHA-256 at decision: {d.get('record_sha256')}",
    ]


def render_md(record):
    lines = [
        f"# Complaint intake {record['record_id']}",
        "",
        f"Flow {record['flow_id']} {record['flow_version']} (SHA-256 `{record['flow_sha256']}`). "
        f"Entered by {record['entered_by']} on {record['created']}.",
        "",
        "## Answers",
        "",
        "| Question | Answer | Reason or evidence |",
        "|---|---|---|",
    ]
    for a in record["answers"]:
        reason = "-" if a.get("reason") is None else (a["reason"] or "(empty)")
        cells = [a["question"], a["answer"] or "(no answer)", reason]
        lines.append("| " + " | ".join(str(c).replace("|", "\\|") for c in cells) + " |")
    lines += ["", "## Points for the reviewer", ""]
    lines += [f"- **{fid}**: {text}" for fid, text in _flags(record)] or ["(none)"]
    lines += ["", "## Reference dates", ""]
    refs = record.get("reference_dates") or {}
    lines += [_ref_line(refs), "", f"_{LABEL}_"] if refs else ["None (no awareness date recorded)."]
    lines += ["", "## Decision", ""] + [x.strip() + "  " for x in _decision_lines(record.get("decision"), md=True)]
    return "\n".join(lines)


def render_record(record, fmt):
    if fmt == "json":
        return json.dumps(record, indent=2, ensure_ascii=False)
    return render_md(record) if fmt == "md" else render_text(record)


def render_findings(findings, fmt, title):
    if fmt == "json":
        return json.dumps({"target": title, "findings": findings}, indent=2)
    errors = sum(f["sev"] == "ERROR" for f in findings)
    warns = len(findings) - errors
    summary = f"{title}: {errors} error(s), {warns} warning(s)"
    if fmt == "md":
        rows = ["| ID | Sev | Where | Message |", "|---|---|---|---|"]
        rows += [f"| {f['id']} | {f['sev']} | {f['where']} | {f['msg']} |" for f in findings]
        return "\n".join([f"**{summary}**", ""] + (rows if findings else []))
    return "\n".join([f"{f['sev']:5} {f['id']} {f['where']}: {f['msg']}" for f in findings] + [summary])

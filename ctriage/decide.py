"""Append the reviewer's own decision. This is the only code that writes a decision."""

from datetime import date

from .flow import UsageError
from .record import canonical_hash, check_record

MIN_RATIONALE = 20


class Refused(Exception):
    """decide does not write the decision. The CLI exits with code 1."""


def decide(record, decision, by, rationale, on_date=None):
    """Store the decision text exactly as the person gave it. Return the record."""
    if record.get("decision") is not None:
        raise Refused("a decision already exists; it is not overwritten. Make a new record copy for a new decision.")
    errors = [f for f in check_record(record) if f["sev"] == "ERROR"]
    if errors:
        raise Refused("the record has errors: " + ", ".join(f"{f['id']} {f['where']}" for f in errors))
    if len(rationale.strip()) < MIN_RATIONALE:
        raise Refused(f"the rationale needs at least {MIN_RATIONALE} characters")
    if on_date is None:
        on_date = date.today().isoformat()
    try:
        date.fromisoformat(on_date)
    except ValueError:
        raise UsageError("--date must be YYYY-MM-DD") from None
    record["decision"] = {
        "decision": decision,
        "by": by,
        "rationale": rationale,
        "date": on_date,
        "record_sha256": canonical_hash(record),
    }
    return record

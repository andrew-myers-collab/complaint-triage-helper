"""Command line: python -m ctriage <command>."""

import argparse
import os
import sys
import tempfile

from .decide import Refused, decide
from .flow import UsageError, check_flow, load_flow, read_json
from .record import check_record, has_error, load_record, next_record_id, save_record
from .report import render_findings, render_record
from .runner import run_flow
from .samples import DEMO_FLOW, _write_json, make_record, write_samples


def build_parser():
    fmt = argparse.ArgumentParser(add_help=False)
    fmt.add_argument("--format", choices=("text", "json", "md"), default=argparse.SUPPRESS,
                     help="output format (default text)")
    p = argparse.ArgumentParser(prog="ctriage", parents=[fmt],
                                description="Guided complaint intake. A person decides reportability, never this tool.")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("flow-check", parents=[fmt], help="validate a flow (rules FLW)")
    s.add_argument("flow")

    s = sub.add_parser("run", parents=[fmt], help="ask the flow questions and save a record")
    s.add_argument("flow")
    s.add_argument("--out", required=True)
    s.add_argument("--entered-by", required=True, metavar="ROLE")
    s.add_argument("--answers")
    s.add_argument("--today", metavar="YYYY-MM-DD")

    s = sub.add_parser("check", parents=[fmt], help="check a record (rules REC)")
    s.add_argument("record")
    s.add_argument("--flow", help="flow file to compare with flow_sha256 (REC006)")

    s = sub.add_parser("report", parents=[fmt], help="print an intake record")
    s.add_argument("record")

    # No default for --decision: the tool never offers or suggests a decision.
    s = sub.add_parser("decide", parents=[fmt], help="append the reviewer's own decision")
    s.add_argument("record")
    s.add_argument("--decision", required=True, metavar="TEXT")
    s.add_argument("--by", required=True, metavar="ROLE")
    s.add_argument("--rationale", required=True, metavar="TEXT")
    s.add_argument("--date", metavar="YYYY-MM-DD")

    s = sub.add_parser("sample-data", parents=[fmt], help="write the synthetic sample files")
    s.add_argument("--out", required=True)

    sub.add_parser("demo", parents=[fmt], help="run the injury-mention sample, print the report and the check")
    return p


def cmd_flow_check(args):
    flow, _ = load_flow(args.flow)
    findings = check_flow(flow)
    print(render_findings(findings, args.format, args.flow))
    return 1 if has_error(findings) else 0


def cmd_run(args):
    if os.path.exists(args.out):
        raise UsageError(f"{args.out} exists; records are not overwritten")
    answers = read_json(args.answers, "answers")[0] if args.answers else None
    record_id = next_record_id(os.path.dirname(os.path.abspath(args.out)))
    record = run_flow(args.flow, args.entered_by, record_id, answers=answers, today=args.today)
    save_record(args.out, record)
    print(f"Saved {record['record_id']} to {args.out}")
    return 0


def cmd_check(args):
    record = load_record(args.record)
    flow, sha = load_flow(args.flow) if args.flow else (None, None)
    findings = check_record(record, flow, sha)
    print(render_findings(findings, args.format, args.record))
    return 1 if has_error(findings) else 0


def cmd_report(args):
    print(render_record(load_record(args.record), args.format))
    return 0


def cmd_decide(args):
    record = load_record(args.record)
    try:
        decide(record, args.decision, args.by, args.rationale, args.date)
    except Refused as exc:
        print(f"decide refused: {exc}", file=sys.stderr)
        return 1
    save_record(args.record, record)
    print(f"Decision by {args.by} saved to {args.record}")
    return 0


def cmd_sample_data(args):
    for path in write_samples(args.out):
        print(path)
    return 0


def cmd_demo(args):
    with tempfile.TemporaryDirectory() as tmp:
        flow_path = os.path.join(tmp, "demo-intake.json")
        _write_json(flow_path, DEMO_FLOW)
        # Same inputs and ID as samples/records/CT-DEMO-0002.json.
        record = make_record(flow_path, "injury-mention", 2, "2026-03-04")
        print(render_record(record, args.format))
        print()
        findings = check_record(record, DEMO_FLOW)
        print(render_findings(findings, args.format, f"check {record['record_id']}"))
    return 1 if has_error(findings) else 0


COMMANDS = {
    "flow-check": cmd_flow_check, "run": cmd_run, "check": cmd_check, "report": cmd_report,
    "decide": cmd_decide, "sample-data": cmd_sample_data, "demo": cmd_demo,
}


def main(argv=None):
    args = build_parser().parse_args(argv)
    if not hasattr(args, "format"):
        args.format = "text"
    try:
        return COMMANDS[args.command](args)
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

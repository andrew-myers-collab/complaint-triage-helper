# complaint-triage-helper

This tool never decides whether a complaint is reportable. A qualified person decides.

[![ci](https://github.com/andrew-myers-collab/complaint-triage-helper/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/complaint-triage-helper/actions/workflows/ci.yml)

## Problem

Complaint intake often starts as a free-text e-mail. The facts a reviewer needs (what happened, any injury,
was the device used as labeled, when the company became aware) are often missing or have no stated basis.
`ctriage` runs a guided question flow, records each answer with the reason or evidence for it, raises review
prompts (flags) for a person, and produces a complete intake record. The reviewer then enters their own
decision and rationale. The tool has no rule, score, or default that suggests a reportability outcome.

## Quick start

Python 3.12 or later, standard library only. No install step.

```
python -m ctriage demo                                   # run the injury-mention sample, print report and check
python -m ctriage flow-check samples/flows/demo-intake.json
python -m ctriage run samples/flows/demo-intake.json --out my-records/new.json --entered-by "Complaint handler"
python -m ctriage check my-records/new.json --flow samples/flows/demo-intake.json
python -m ctriage report my-records/new.json --format md
python -m ctriage decide my-records/new.json --decision "<your decision>" --by "<your role>" --rationale "<your reasons>"
python -m unittest discover -s tests -t .
```

`run` without `--answers` asks each question with `input()`. With `--answers FILE` it takes the answers from a
JSON file and exits 2 on a missing or bad answer. The output folder must exist; `run` does not overwrite a file.

## Sample output (real)

Output of `python -m ctriage demo` (the flow hash line is cut here):

```
Complaint intake CT-DEMO-0002 (flow DEMO-INTAKE 1.0)
  Entered by: Complaint handler  Created: 2026-03-04T09:00:00
  Flow SHA-256: 0b70c9c3...
Answers
  Q: Describe the event in the reporter's words.  A: Clinician says a DEMO-2002 instrument edge caught a glove during a procedure.
  Q: DEMO catalog number of the device (for example DEMO-1001).  A: DEMO-2002
     Reason: catalog number given by the reporter
  Q: Was the device used as labeled, according to the reporter?  A: yes
     Reason: reporter states normal use per the instructions for use
  Q: Does the report mention any injury or medical treatment?  A: yes
     Reason: reporter e-mail of 2026-03-03 says "minor cut, bandage applied"
  Q: Describe the injury or treatment as reported. Do not enter patient identity.  A: Minor cut to a staff member's finger; bandage applied.
     Reason: same e-mail
  Q: Does the report describe a device malfunction (the device did not perform as intended)?  A: no
     Reason: reporter does not describe a device failure
  Q: Is the complaint about packaging, labeling, or appearance only?  A: no
     Reason: complaint is not about packaging
  Q: Has the device been returned for evaluation?  A: no
  Q: Number of units involved.  A: 1
  Q: Reporter type.  A: clinician
  Q: Date the company first became aware of the event  A: 2026-03-03
     Reason: date stamp of the reporter e-mail in the demo intake log
Points for the reviewer
  - INJURY_MENTIONED: The report mentions an injury. A qualified person must review it against the company MDR procedure.
Reference dates only: aware 2026-03-03; +30 calendar days 2026-04-02; +5 work days 2026-03-10
  Reference dates only. The reviewer decides which time frame, if any, applies (see 21 CFR 803.50 and 803.53).
Reportability decision: NOT MADE. This tool does not decide reportability. Decision by: ____ Date: ____

WARN  REC005 decision: 1 flag(s) and no decision recorded (open item for the reviewer)
check CT-DEMO-0002: 0 error(s), 1 warning(s)
```

## Commands

| Command | Exit codes |
|---|---|
| `flow-check FLOW.json` | 0 no ERROR, 1 one or more ERROR, 2 unreadable file |
| `run FLOW.json --out RECORD.json --entered-by ROLE [--answers ANSWERS.json] [--today YYYY-MM-DD]` | 0 saved, 2 usage error |
| `check RECORD.json [--flow FLOW.json]` | 0 no ERROR, 1 one or more ERROR, 2 unreadable file |
| `report RECORD.json` | 0, or 2 unreadable file |
| `decide RECORD.json --decision TEXT --by ROLE --rationale TEXT [--date YYYY-MM-DD]` | 0 saved, 1 refused, 2 usage error |
| `sample-data --out DIR`, `demo` | 0 |

Global option: `--format text|json|md` (before or after the command).

## Flow file format

```json
{"flow_id": "DEMO-INTAKE", "version": "1.0", "start": "q_event",
 "nodes": {
  "q_event": {"type": "text", "text": "Describe the event in the reporter's words.", "reason": false, "next": "q_injury"},
  "q_injury": {"type": "yes_no", "text": "Does the report mention any injury or medical treatment?", "reason": true,
               "next": {"yes": "q_injury_detail", "no": "q_aware"},
               "flags": {"yes": ["INJURY_MENTIONED"]}},
  "q_aware": {"type": "date", "text": "Date the company first became aware of the event", "reason": true, "next": "end"}},
 "flags": {"INJURY_MENTIONED": "The report mentions an injury. A qualified person must review it against the company MDR procedure."}}
```

Node fields: `type` (`yes_no`, `choice`, `date`, `text`, `number`), `text`, `reason` (ask "Reason or evidence for
this answer"), `required` (default true), `choices` (for `choice`), `next` (node ID, `"end"`, or a map from
answer to node ID), `flags` (map from answer to a list of flag IDs). Answer checks: yes/no accepts `y`, `yes`,
`n`, `no`; a date is `YYYY-MM-DD`; a number is a decimal. A branch node needs an answer. An optional node with
no answer is left out of the record. A required non-branch node with no answer is recorded empty, and `check`
reports it (REC001).

Answers file: `{"q_event": {"answer": "...", "reason": ""}, ...}`.

## Record format and hashes

```
{"record_id", "flow_id", "flow_version", "flow_sha256", "entered_by", "created",
 "answers": [{"node", "question", "answer", "reason", "time"}],
 "flags": [{"id", "text"}], "reference_dates": {...},
 "decision": null | {"decision", "by", "rationale", "date", "record_sha256"}}
```

- `record_id` is `CT-DEMO-` plus 4 digits, the next free number among the records in the output folder.
- `reason` is `null` when the node does not ask for a reason, so `check` works without the flow file.
- `flags` keeps the flag text with the ID, so the record reads without the flow file.
- `flow_sha256` is the SHA-256 of the flow file bytes. `check --flow` compares it (REC006).
- `record_sha256` is the SHA-256 of `json.dumps(record_without_decision, sort_keys=True, separators=(",", ":"))`.
  Any edit after the decision makes `check` fail with REC004.
- Only `decide` writes the `decision` block. It stores the text exactly as the person typed it. It refuses
  (exit 1) when `check` has an ERROR, when the rationale has fewer than 20 characters, or when a decision
  already exists. A new decision needs a new record copy.

## Rules

| ID | Sev | Fires when |
|---|---|---|
| FLW001 | ERROR | `start` or a `next` target is not a node ID and not `"end"`. |
| FLW002 | WARN | A node cannot be reached from `start`. |
| FLW003 | ERROR | A cycle in the `next` graph. |
| FLW004 | ERROR | A `yes_no` or `choice` node with a `next` map that misses an answer, or a `flags` key that is not an allowed answer. |
| FLW005 | ERROR | A flag ID used by a node is not in the top-level `flags` map; or no path reaches `"end"`. |
| FLW006 | ERROR | Node or flag text contains a decision phrase (the list is in `ctriage/guard.py`). |
| FLW007 | WARN | A `yes_no` or `choice` node with `reason: false` raises flags (a flag answer needs a stated basis). |
| REC001 | ERROR | A required node on the answered path has no answer. |
| REC002 | ERROR | A node with `reason: true` has an empty reason. |
| REC003 | ERROR | `q_aware` date is after the record `created` date. |
| REC004 | ERROR | A decision exists and `record_sha256` no longer matches (record changed after the decision). |
| REC005 | WARN | Flags exist and no decision is recorded (open item for the reviewer). |
| REC006 | ERROR | `flow_sha256` differs from the flow file given with `--flow`. |

A unit test scans every source file of the package (except `guard.py`) and the sample flow for the decision
phrases and fails if one occurs.

## Reference dates and their limits

When a `date` node has the ID `q_aware`, the record gets two reference dates: awareness date + 30 calendar
days, and awareness date + 5 work days (Monday to Friday). There is no holiday calendar, so a public holiday
counts as a work day. The report labels them: "Reference dates only. The reviewer decides which time frame, if
any, applies (see 21 CFR 803.50 and 803.53)." The tool does not say which time frame applies.

## What it does not do

- No automatic reportability, MDR, vigilance, or seriousness decision.
- No score or probability of reportability. Flags are prompts for a person, never conclusions.
- No e-mail or CRM integration.
- No EU MDR vigilance forms, no FDA Form 3500A, no eMDR files.
- No patient identity fields. No database: records are JSON files.

## Privacy

The flow schema has no field type for a name, birth date, address, or phone number. Do not enter patient
identity in free-text answers; the sample injury question tells the user this. Do not paste e-mail bodies into
the record; record a short summary and where the source is kept.

## No compliance claim

This is a drafting and intake aid. It makes no claim of conformity with 21 CFR Part 803, 21 CFR Part 820,
ISO 13485:2016, or EU MDR 2017/745. Records need human review before use in a quality system.

## Design notes

- Standard library only, about 900 lines in `ctriage/`. Modules: `flow` (load, FLW rules), `runner` (question
  loop), `record` (hash, REC rules), `decide`, `report`, `dates`, `guard`, `samples`, `cli`.
- `samples/` is written by `python -m ctriage sample-data --out samples`; a test checks the committed files match.
- `.gitattributes` keeps LF line ends so the flow hash is the same on every OS.

## Synthetic data

All data in this repository is synthetic. DEMO catalog numbers, lot numbers, events, and roles are fictional.
There are no patient names, dates of birth, or places.

## License

MIT. See `LICENSE`.

"""Load a question flow and validate it (rules FLW001 to FLW007)."""

import hashlib
import json
from collections import deque

from . import guard

TYPES = ("yes_no", "choice", "date", "text", "number")
END = "end"


class UsageError(Exception):
    """Bad input or unreadable file. The CLI exits with code 2."""


def finding(rule, sev, where, msg):
    return {"id": rule, "sev": sev, "where": where, "msg": msg}


def read_json(path, what):
    """Read a JSON file. Return (data, raw bytes). Raise UsageError on failure."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        return json.loads(raw.decode("utf-8")), raw
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise UsageError(f"cannot read {what} {path}: {exc}") from None


def load_flow(path):
    """Return (flow, sha256 of the file bytes)."""
    flow, raw = read_json(path, "flow")
    check_shape(flow, path)
    return flow, hashlib.sha256(raw).hexdigest()


def check_shape(flow, path="flow"):
    """Reject a file that is not a flow at all (exit 2, not a rule finding)."""
    if not isinstance(flow, dict) or not isinstance(flow.get("nodes"), dict) or "start" not in flow:
        raise UsageError(f"{path}: a flow needs 'start' and a 'nodes' object")
    if not isinstance(flow.get("flags", {}), dict):
        raise UsageError(f"{path}: 'flags' must be an object")
    for nid, node in flow["nodes"].items():
        if nid == END:
            raise UsageError(f"{path}: '{END}' is reserved and cannot be a node ID")
        if not isinstance(node, dict) or node.get("type") not in TYPES:
            raise UsageError(f"{path}: node {nid} needs a type from {', '.join(TYPES)}")
        if node["type"] == "choice" and not (isinstance(node.get("choices"), list) and node["choices"]):
            raise UsageError(f"{path}: choice node {nid} needs a non-empty 'choices' list")
        if not isinstance(node.get("flags", {}), dict):
            raise UsageError(f"{path}: node {nid} 'flags' must be an object")


def allowed_answers(node):
    if node["type"] == "yes_no":
        return ["yes", "no"]
    if node["type"] == "choice":
        return [str(c) for c in node["choices"]]
    return []


def targets(node):
    """Return the next targets of a node in declared order."""
    nxt = node.get("next")
    if isinstance(nxt, dict):
        return list(nxt.values())
    return [nxt]


def walk_order(flow):
    """Return node IDs reachable from start, breadth first, in declared order."""
    nodes = flow["nodes"]
    seen, order, queue = set(), [], deque([flow["start"]])
    while queue:
        nid = queue.popleft()
        if nid in seen or nid not in nodes:
            continue
        seen.add(nid)
        order.append(nid)
        queue.extend(t for t in targets(nodes[nid]) if isinstance(t, str))
    return order


def reaches_end(flow):
    return any(END in targets(flow["nodes"][nid]) for nid in walk_order(flow))


def find_cycles(flow):
    """Return one node path per back edge in the next graph."""
    nodes = flow["nodes"]
    state, cycles = {}, []

    def visit(nid, path):
        state[nid] = "open"
        for t in targets(nodes[nid]):
            if t not in nodes:
                continue
            if state.get(t) == "open":
                cycles.append(path[path.index(t):] + [t])
            elif t not in state:
                visit(t, path + [t])
        state[nid] = "done"

    for nid in nodes:
        if nid not in state:
            visit(nid, [nid])
    return cycles


def check_flow(flow):
    """Return the list of FLW findings for a flow."""
    nodes, flag_texts = flow["nodes"], flow.get("flags", {})
    out = []
    if flow["start"] not in nodes:
        out.append(finding("FLW001", "ERROR", "start", f"start '{flow['start']}' is not a node ID"))
    for nid, node in nodes.items():
        for t in targets(node):
            if t != END and t not in nodes:
                out.append(finding("FLW001", "ERROR", nid, f"next target '{t}' is not a node ID or '{END}'"))
    reached = set(walk_order(flow))
    for nid in nodes:
        if nid not in reached:
            out.append(finding("FLW002", "WARN", nid, "node cannot be reached from start"))
    for cyc in find_cycles(flow):
        out.append(finding("FLW003", "ERROR", cyc[0], "cycle: " + " -> ".join(cyc)))
    for nid, node in nodes.items():
        allowed = allowed_answers(node)
        nxt = node.get("next")
        if node["type"] in ("yes_no", "choice") and isinstance(nxt, dict):
            for ans in allowed:
                if ans not in nxt:
                    out.append(finding("FLW004", "ERROR", nid, f"next map has no entry for answer '{ans}'"))
        for ans in node.get("flags", {}):
            if ans not in allowed:
                out.append(finding("FLW004", "ERROR", nid, f"flags key '{ans}' is not an allowed answer"))
    for nid, node in nodes.items():
        for ids in node.get("flags", {}).values():
            for fid in ids:
                if fid not in flag_texts:
                    out.append(finding("FLW005", "ERROR", nid, f"flag '{fid}' is not in the top-level flags map"))
    if flow["start"] in nodes and not reaches_end(flow):
        out.append(finding("FLW005", "ERROR", "start", f"no path from start reaches '{END}'"))
    texts = [(nid, n.get("text", "")) for nid, n in nodes.items()]
    texts += [(f"flag {fid}", txt) for fid, txt in flag_texts.items()]
    for where, txt in texts:
        for phrase in guard.find_phrases(txt):
            out.append(finding("FLW006", "ERROR", where, f"text contains the decision phrase '{phrase}'"))
    for nid, node in nodes.items():
        if node["type"] in ("yes_no", "choice") and not node.get("reason") and any(node.get("flags", {}).values()):
            out.append(finding("FLW007", "WARN", nid, "node raises flags but asks no reason (a flag answer needs a stated basis)"))
    return out

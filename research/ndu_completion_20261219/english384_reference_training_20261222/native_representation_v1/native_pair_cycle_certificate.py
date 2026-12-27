"""Exact necessary obstruction checks for the frozen additive native reader.

No flow, fitting, graph expansion, or model execution. This module has not been
executed or qualified in this task. Caller binds rows to the accepted original
graph/required-policy closure. A clean result is NOT a realizability proof.
"""

from collections import defaultdict


def _rows(raw_rows):
    rows = []
    for i, raw in enumerate(raw_rows):
        x = tuple(raw["x_q24"])
        legal = tuple(raw["legal"])
        target = raw["target"]
        if len(x) != 800 or any(type(v) is not int for v in x):
            raise ValueError("expected original 800 exact integer inputs")
        if len(legal) != 4 or any(type(v) is not bool for v in legal):
            raise ValueError("expected original four physical legal bits")
        if type(target) is not int or not 0 <= target <= 3 or not legal[target]:
            raise ValueError("target must be an original legal slot")
        rows.append({
            "index": i, "x": x, "legal": legal, "target": target,
            "left": x[:384], "right": x[384:768], "control": x[768:],
        })
    return rows


def _cycle(edges):
    """Return edge indices of a directed cycle, or None, without recursion."""
    outgoing = defaultdict(list)
    for eid, (start, end, _) in enumerate(edges):
        outgoing[start].append(eid)
        outgoing.setdefault(end, [])
    color, parent = {}, {}
    for start in outgoing:
        if color.get(start, 0):
            continue
        color[start] = 1
        stack = [(start, 0)]
        while stack:
            node, pos = stack[-1]
            if pos == len(outgoing[node]):
                color[node] = 2
                stack.pop()
                continue
            eid = outgoing[node][pos]
            stack[-1] = (node, pos + 1)
            child = edges[eid][1]
            mark = color.get(child, 0)
            if mark == 0:
                parent[child] = eid
                color[child] = 1
                stack.append((child, 0))
            elif mark == 1:
                path, cursor = [eid], node
                while cursor != child:
                    pe = parent[cursor]
                    path.append(pe)
                    cursor = edges[pe][0]
                return list(reversed(path))
    return None


def find_native_pair_obstruction(raw_rows):
    """Check all required rows; return one exact obstruction or an unknown result.

    Packet/control equality is equality of whole integer tuples. Audit ids,
    world ids, supplied names, and target labels never enter packet identities.
    Only pairs among slots 0/1/2 produce unconditional strict comparisons.
    Target 3's native tie disjunction is deliberately not strengthened.
    """
    raw_rows = tuple(raw_rows)
    rows = _rows(raw_rows)
    seen, unique = {}, []
    for row in rows:
        public = (row["x"], row["legal"])
        previous = seen.get(public)
        if previous is not None:
            if previous["target"] != row["target"]:
                return {
                    "status": "obstructed",
                    "certificate": {
                        "kind": "same_input_distinct_targets",
                        "rows": [previous["index"], row["index"]],
                    },
                    "native_feasible_claimed": False,
                }
            continue
        seen[public] = row
        unique.append(row)

    groups = defaultdict(list)
    for row in unique:
        t = row["target"]
        for a, b in ((0, 1), (0, 2), (1, 2)):
            if t not in (a, b) or not row["legal"][a] or not row["legal"][b]:
                continue
            key = (row["control"], row["legal"], a, b)
            left, right = (0, row["left"]), (1, row["right"])
            edge = (right, left, row["index"]) if t == a else (left, right, row["index"])
            groups[key].append(edge)

    checked, edge_count = 0, 0
    for (control, legal, a, b), edges in groups.items():
        checked += 1
        edge_count += len(edges)
        found = _cycle(edges)
        if found is not None:
            certificate = {
                "kind": "strict_pair_directed_cycle",
                "actions": [a, b],
                "rows": [edges[eid][2] for eid in found],
                "controls_q24": list(control),
                "legal": list(legal),
                "integer_gap_per_edge": 1,
            }
            verify_native_obstruction(raw_rows, certificate)
            return {
                "status": "obstructed", "certificate": certificate,
                "required_rows": len(rows), "unique_inputs": len(unique),
                "pair_groups_checked": checked, "edges_checked": edge_count,
                "native_feasible_claimed": False,
            }
    return {
        "status": "no_pair_cycle_found", "certificate": None,
        "required_rows": len(rows), "unique_inputs": len(unique),
        "pair_groups_checked": checked, "edges_checked": edge_count,
        "native_feasible_claimed": False,
        "qualification": "necessary-condition screen only; parameter, C, clipping, "
                         "shared multi-action constraints, and target-3 cases remain",
    }


def verify_native_obstruction(raw_rows, certificate):
    """Verify the small returned certificate directly, without graph search."""
    rows = _rows(raw_rows)
    ids = certificate["rows"]
    if not isinstance(ids, (list, tuple)) or any(
        type(i) is not int or not 0 <= i < len(rows) for i in ids
    ):
        raise ValueError("certificate row reference outside original required rows")
    selected = [rows[i] for i in ids]
    kind = certificate["kind"]
    if kind == "same_input_distinct_targets":
        if len(selected) != 2:
            raise ValueError("input alias certificate requires two rows")
        u, v = selected
        if not (u["x"] == v["x"] and u["legal"] == v["legal"]
                and u["target"] != v["target"]):
            raise ValueError("not an actual input-alias contradiction")
        return True
    if kind != "strict_pair_directed_cycle":
        raise ValueError("unsupported obstruction certificate")
    actions = certificate["actions"]
    if not isinstance(actions, (list, tuple)) or len(actions) != 2:
        raise ValueError("expected one non-abstain action pair")
    a, b = actions
    if not (type(a) is int and type(b) is int and 0 <= a < b <= 2):
        raise ValueError("target-3 disjunction cannot be replaced by a strict edge")
    if len(selected) < 2 or len(selected) % 2:
        raise ValueError("a bipartite closed walk has positive even length")
    control, legal = selected[0]["control"], selected[0]["legal"]
    if tuple(certificate["controls_q24"]) != control or tuple(certificate["legal"]) != legal:
        raise ValueError("certificate controls/mask differ from its original rows")
    if certificate.get("integer_gap_per_edge") != 1:
        raise ValueError("expected original integer strict ordering gap")
    edges = []
    for row in selected:
        if row["control"] != control or row["legal"] != legal:
            raise ValueError("cannot cancel a changing control response")
        if not legal[a] or not legal[b] or row["target"] not in (a, b):
            raise ValueError("edge is not forced by a unique non-abstain output")
        left, right = (0, row["left"]), (1, row["right"])
        edges.append((right, left) if row["target"] == a else (left, right))
    for i, (_, end) in enumerate(edges):
        if end != edges[(i + 1) % len(edges)][0]:
            raise ValueError("whole packet equalities do not close the claimed cycle")
    # Each verified edge forces Phi(end)-Phi(start) >= 1. Telescoping the
    # closed walk gives 0 >= len(edges) > 0, independently of parameter bounds.
    return True

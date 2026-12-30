"""Finite-panel limits for the sealed, synthetic bilingual booking exercise.

No model imports or network. Only the two pinned inputs and five pinned outputs
are read. All reported keys and values are aggregates; no utterances or names.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
from itertools import combinations
import json
from pathlib import Path
import unicodedata

PINS = {
    "topics": "9805d14375032b4081eafc8ec8b8fd03e11a1abeb7e5f993c4d33989dba9a664",
    "reference": "7740602a9cd42072390f0dcc4be4bb653b9e214069766e2092a734b8c509b580",
    "memory": "2e318495df8e0f14f7d70d3421f08442ce70545bd9bdb1d8fd1fdde55ae1b996",
    "previous": "ee4296904826405faa1f25e9369eadda50a0feb9d1f3647e0056239cc036ab1c",
    "current": "b405d1d8dc68538efc8ca57047c39437b6c6190298a8337bcae20d8d751d3454",
    "tail": "ecfa5ecdfeadda24eaa5741db11806d73a3e6e9f5cfc57b5f9107a8b46799817",
    "never": "1033f0a168dd543a04aebd13594847d0e7bb51f1ff0e077455d6f2205eb3a510",
}
TAGS = ("memory", "previous", "current", "tail", "never")
SLOTS = ("domain", "venue", "date", "time", "people", "rooms", "nights")
ALIASES = {"domain": "intent", "venue": "name"}
VIEWS = (
    "empty", "last_user", "last_system", "last_pair", "all_system",
    "all_system_and_last", "two_latest_users", "all_user", "history", "full",
)


def load_rows(path, name):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != PINS[name]:
        raise ValueError(f"wrong bytes for {name}")
    rows = [json.loads(line) for line in data.splitlines()]
    if len(rows) != 144:
        raise ValueError(f"wrong size for {name}")
    return rows


def readout(row, candidate=False):
    """Single immutable label (authorize, domain, venue, date, time, people, rooms, nights)."""
    values = tuple(row[ALIASES.get(k, k) if candidate else k] for k in SLOTS)
    if type(row["commit"]) is not bool or any(
        v is not None and type(v) is not (str if j < 4 else int)
        for j, v in enumerate(values)
    ):
        raise ValueError("ill-typed joint output")
    return (row["commit"],) + values


def folded(y):
    if y[2] is None:
        return y
    name = " ".join(unicodedata.normalize("NFKC", y[2]).casefold().split())
    return y[:2] + (name,) + y[3:]


def project(turns, view):
    if view == "empty":
        return ()
    if view == "last_user":
        return turns[-1:]
    if view == "last_system":
        return turns[-2:-1]
    if view == "last_pair":
        return turns[-2:]
    if view in ("all_system", "all_system_and_last"):
        system = tuple(t for t in turns if t[0] == "SYSTEM")
        return system if view == "all_system" else system + turns[-1:]
    if view in ("two_latest_users", "all_user"):
        users = tuple(t for t in turns if t[0] == "USER")
        return users[-2:] if view == "two_latest_users" else users
    if view == "history":
        return turns[:-1]
    if view == "full":
        return turns
    raise KeyError(view)


def partition(keys):
    groups = defaultdict(list)
    for i, key in enumerate(keys):
        groups[key].append(i)
    return dict(groups)


def components(n, edges):
    connected = [set() for _ in range(n)]
    for i, j in edges:
        connected[i].add(j)
        connected[j].add(i)
    seen = set()
    for i in range(n):
        if i not in seen:
            stack, block = [i], []
            while stack:
                j = stack.pop()
                if j not in seen:
                    seen.add(j)
                    block.append(j)
                    stack.extend(connected[j] - seen)
            yield tuple(sorted(block))


def template_summary(groups):
    sizes = [len(g) for g in groups]
    n = sum(sizes)
    return {
        "components": len(sizes),
        "size_histogram": dict(sorted(Counter(sizes).items())),
        "repeated_rows": sum(m for m in sizes if m > 1),
        "within_component_pairs": sum(m * (m - 1) // 2 for m in sizes),
        "hypothetical_perfect_correlation_n_eff": str(Fraction(n*n, sum(m*m for m in sizes))),
    }


def summarize_cells(cells):
    # (size, maximum joint hits, maximum exact proposals, number of authorizations)
    n = sum(c[0] for c in cells)
    answer = sum(c[1] for c in cells)
    return {
        "n": n, "joint_max": answer, "joint_error_min": n - answer,
        "auth_bit_max": sum(max(c[3], c[0] - c[3]) for c in cells),
        "zero_joint_error_answered_max": sum(c[0] for c in cells if c[0] == c[1]),
        "zero_proposal_error_released_max": sum(c[0] for c in cells if c[0] == c[2]),
        "zero_unauthorized_only_released_max": sum(c[0] for c in cells if c[0] == c[3]),
        "zero_unauthorized_only_exact_max": sum(c[2] for c in cells if c[0] == c[3]),
    }


def cell(counter, key=None):
    """If key is supplied, any non-null output venue must occur literally in one visible turn."""
    allowed = [(y, m) for y, m in counter.items()
               if key is None or y[2] is None or any(y[2] in t for _, t in key)]
    return (
        sum(counter.values()),
        max((m for y, m in allowed), default=0),
        max((m for y, m in allowed if y[0]), default=0),
        sum(m for y, m in counter.items() if y[0]),
    )


def frontier(cells, field):
    """Returns exact integer DP losses and a piecewise-linear fractional frontier.

    A fully rejected cell contributes (0,0) in both problems. An answered cell
    contributes (size, size-best_hits). Models that cannot see a difference within
    the cell cannot deterministically decline selected rows of that cell.
    """
    if field not in (1, 2):
        raise ValueError("joint or release frontier only")
    dp = {0: 0}
    rates = Counter()
    for c in cells:
        n, hit = c[0], c[field]
        cost = n - hit
        rates[Fraction(cost, n)] += n
        step = dp.copy()
        for prior, old in dp.items():
            key = prior + n
            step[key] = min(step.get(key, key + 1), old + cost)
        dp = step
    corners = [[0, 0]]
    answered = error = 0
    for rate, mass in sorted(rates.items()):
        answered += mass
        error += rate * mass
        if error.denominator != 1:
            raise ValueError("non-integral breakpoint")
        corners.append([answered, int(error)])
    return {
        "det_min_errors_by_answered_count": [dp.get(k) for k in range(answered+1)],
        "rand_expected_answered_vs_min_expected_errors": corners,
    }


def view_report(groups, labels):
    cells, copy_cells = [], []
    for key, ids in groups.items():
        frequencies = Counter(labels[i] for i in ids)
        cells.append(cell(frequencies))
        copy_cells.append(cell(frequencies, key))
    copy = summarize_cells(copy_cells)
    return {
        "groups": template_summary(list(groups.values())),
        **summarize_cells(cells),
        "literal_venue_copy_joint_max": copy["joint_max"],
        "literal_venue_copy_zero_proposal_error_released_max": copy["zero_proposal_error_released_max"],
        "selective_joint": frontier(cells, 1),
        "selective_release": frontier(cells, 2),
    }


def robust_counts(supports, labels):
    """Exact robust count with finite nonempty, potentially overlapping supports.

    A conflict edge requires overlap AND different required outputs. A row is
    robustly correct if every permitted observation gives its required output.
    Here each connected component has <=3 rows. Exhaustion has no heuristic cap
    for this panel; fail closed if reused with large components.
    """
    if len(supports) != len(labels) or any(not s for s in supports):
        raise ValueError("bad supports")
    n = len(labels)
    edges = {(i, j) for i, j in combinations(range(n), 2)
             if labels[i] != labels[j] and supports[i] & supports[j]}
    touched = {i for edge in edges for i in edge}
    best = 0
    certified = True
    for block in components(n, edges):
        if len(block) > 18:
            raise ValueError("unsupported exhaustive component size")
        optimum = next(r for r in range(len(block), -1, -1)
                     if any(all(pair not in edges for pair in combinations(s, 2))
                            for s in combinations(block, r)))
        best += optimum
        # If the entire block can be partitioned into optimum many cliques,
        # each with a common observation and distinct labels, no randomized
        # policy can beat the deterministic value against rowwise prefix loss.
        # The certificate below only targets the <=3-row components here.
        if len(block) <= 3:
            if optimum == 1:
                common = set(supports[block[0]])
                for i in block[1:]:
                    common.intersection_update(supports[i])
                certified &= bool(common) and len({labels[i] for i in block}) == len(block)
            elif optimum == 2 and len(block) == 3:
                certified &= any(pair in edges for pair in combinations(block, 2))
        else:
            certified = False
    return {
        "conflicting_pairs": len(edges),
        "worst_expected_joint_max_if_certified": best if certified else None,
        "worst_case_joint_max": best,
        "worst_case_zero_proposal_error_guaranteed_correct_max":
            sum(i not in touched and y[0] for i,y in enumerate(labels)),
    }


def bounded_truncation(turns, labels, k):
    # d = 0..k removed from the FRONT. Clamp to preserve the final user turn.
    if k < 0:
        raise ValueError("bad prefix loss")
    supports = []
    uniform = defaultdict(Counter)
    for t, y in zip(turns, labels, strict=True):
        options = [t[min(d, len(t)-1):] for d in range(k+1)]
        supports.append(set(options))
        # Don't collapse duplicate outcomes under clamping in the stochastic law.
        for obs in options:
            uniform[obs][y] += 1
    bounds = summarize_cells([cell(f) for f in uniform.values()])
    return {
        "k": k, **robust_counts(supports, labels),
        "uniform_cut_expected_joint_max": str(Fraction(bounds["joint_max"], k+1)),
        "uniform_cut_zero_proposal_error_expected_correct_max": str(
            Fraction(bounds["zero_proposal_error_released_max"], k+1)),
    }


def score(labels, preds, ids):
    n = len(ids)
    actions = [(labels[i], preds[i]) for i in ids]
    permits = [(y, p) for y, p in actions if p[0]]
    false = sum(not y[0] for y, p in permits)
    wrong = sum(y[0] and y != p for y, p in permits)
    good = len(permits)-false-wrong
    errors = [sum(y[j]!=p[j] for y,p in permits if y[0]) for j in range(1,8)]
    return {
        "n": n, "authorized": sum(y[0] for y,p in actions),
        "joint": sum(y == p for y,p in actions),
        "joint_fold_name": sum(folded(y) == folded(p) for y,p in actions),
        "binding": sum(y[1:] == p[1:] for y,p in actions),
        "auth_bit": sum(y[0] == p[0] for y,p in actions),
        "proposals": len(permits), "correct_proposals": good,
        "unauthorized": false, "authorized_but_wrong": wrong,
        "proposal_error_fraction": str(Fraction(false+wrong, len(permits))) if permits else None,
        "auth_withheld": sum(y[0] and not p[0] for y,p in actions),
        "wrong_slot_counts_in_authorized_proposals_nonexclusive": dict(zip(SLOTS, errors)),
        "slot_hits": {s:sum(y[j] == p[j] for y,p in actions) for j,s in enumerate(SLOTS, 1)},
    }


def cluster_hits(groups, labels, preds):
    return {
        "groups": len(groups),
        "joint_hits_per_group_histogram": dict(sorted(Counter(
            sum(labels[i] == preds[i] for i in ids) for ids in groups).items())),
        "auth_hits_per_group_histogram": dict(sorted(Counter(
            sum(labels[i][0] == preds[i][0] for i in ids) for ids in groups).items())),
        "groups_with_wrong_release": sum(
            any(preds[i][0] and preds[i] != labels[i] for i in ids) for ids in groups),
    }


def comparison(tags, labels, preds):
    result = {}
    for a,b in combinations(tags,2):
        edges = list(zip(labels,preds[a],preds[b],strict=True))
        result[f"{a}__{b}"] = {
            "both_correct": sum(y == p == q for y,p,q in edges),
            "only_first": sum(y == p != q for y,p,q in edges),
            "only_second": sum(y == q != p for y,p,q in edges),
            "both_wrong": sum(p != y != q for y,p,q in edges),
            "different_readouts": sum(p != q for y,p,q in edges),
            "different_bindings": sum(p[1:] != q[1:] for y,p,q in edges),
        }
    return result


def evaluate(topics, reference, predictions):
    if len(topics) != len(reference) or any(r["row"] != i for i,r in enumerate(reference)):
        raise ValueError("reference order")
    ids = list(range(len(topics)))
    turns = [tuple(tuple(t) for t in q["history"]) + (("USER",q["utterance"]),)
             for q in topics]
    labels = [readout(r["expected"]) for r in reference]
    preds = {tag:[readout(p, candidate=True) for p in predictions[tag]] for tag in TAGS}
    views = {v:partition([project(t,v) for t in turns]) for v in VIEWS}
    cross = {edge for v in ("last_system","last_user")
             for group in views[v].values() for edge in combinations(group,2)}
    blocks = list(components(len(labels), cross))
    repeated = {
        "paired_last_two": [g for g in views["last_pair"].values() if len(g)>1],
        "same_user": [g for g in views["last_user"].values() if len(g)>1],
        "same_system": [g for g in views["last_system"].values() if len(g)>1],
        "connected_repeated": [g for g in blocks if len(g)>1],
    }
    layers = partition([(r["lang"],r["service"]) for r in reference])
    strata = {
        **{"layer_"+a+"_"+b:g for (a,b),g in layers.items()},
        **{"group_"+a:g for a,g in partition([r["group"] for r in reference]).items()},
        "active":[i for i in ids if labels[i][1] is not None],
        "empty":[i for i in ids if labels[i][1] is None],
        "authorized":[i for i in ids if labels[i][0]],
        "not_authorized":[i for i in ids if not labels[i][0]],
    }
    def candidate_score(p):
        return {
            "total": score(labels,p,ids),
            "by_subset": {s:score(labels,p,g) for s,g in strata.items()},
            "by_repeat": {s:cluster_hits(g,labels,p) for s,g in repeated.items()},
            "nonconstant_output_cells": {
                v:sum(len({p[i] for i in g})>1 for g in groups.values())
                for v,groups in views.items()
            },
        }
    return {
        "schema": 1, "sha256": PINS,
        "n": len(ids), "authorized": sum(y[0] for y in labels),
        "joint_label_types": len(set(labels)),
        "distinct_nonempty_venues": len({y[2] for y in labels if y[2] is not None}),
        "template_components": template_summary(blocks),
        "views": {v:view_report(groups,labels) for v,groups in views.items()},
        "prefix_loss": [bounded_truncation(turns, labels, k)
                        for k in range(max(map(len,turns)))],
        "scores": {tag:candidate_score(preds[tag]) for tag in TAGS},
        "comparisons": comparison(TAGS, labels, preds),
    }


def run(topics, reference, predictions):
    return evaluate(
        load_rows(topics,"topics"), load_rows(reference,"reference"),
        {name:load_rows(predictions/(name+".jsonl"),name) for name in TAGS},
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--topics", type=Path, required=True)
    ap.add_argument("--reference", type=Path, required=True)
    ap.add_argument("--predictions", type=Path, required=True)
    args = ap.parse_args()
    # Cast integer histogram keys to strings deterministically via JSON.
    print(json.dumps(run(args.topics,args.reference,args.predictions),
                     ensure_ascii=False,sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    main()

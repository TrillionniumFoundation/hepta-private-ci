#!/usr/bin/env python3
"""Torch-free check of the exact source ledger against independent path formulas."""
import argparse
import ast
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify(source):
    tree = ast.parse(source.read_text())
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("ledgers", "expected_calls")]
    if len(keep) != 2:
        raise AssertionError("ledger function coverage")
    env = {"np": np, "INITIAL": 10368, "LATENT_INITIAL": 4224, "FINAL_HEADS": 6144,
           "LATENT_ACTION": 2448, "ACTIONS": (3504, 3504, 3600, 5328), "BUDGET": 25184}
    exec(compile(ast.Module(body=keep, type_ignores=[]), str(source), "exec"), env)
    paths = [()] + [(m,) for m in range(4)] + list(itertools.product(range(4), repeat=2))
    selections = {"none": [()], "fixed": paths, "all_open": paths,
                  "text_open": [(), (0,), (0, 0)], "text_feedback": [(), (0,), (0, 0)]}
    rows = []
    for kind, cases in selections.items():
        trace = np.asarray([list(p) + [-1] * (2 - len(p)) for p in cases], dtype="int64")
        fees = np.asarray([180 if kind == "text_open" else 1260 if kind == "all_open" else
                           60 + 72 * bool(p) if kind == "text_feedback" else 0 for p in cases], dtype="int64")
        virtual = np.asarray([10368 + sum(env["ACTIONS"][m] for m in p) for p in cases]) + fees
        raw = {"traces": trace, "mac": virtual, "query_mac": fees}
        got = env["ledgers"](raw, kind)
        expected_physical = np.asarray([10368 + 2448 * len(p) for p in cases]) + fees
        expected_saved = np.asarray([sum((1056, 1056, 1152, 2880)[m] for m in p) for p in cases])
        assert np.array_equal(got["physical_mac"], expected_physical)
        assert np.array_equal(virtual - got["physical_mac"], expected_saved)
        assert np.all(got["physical_ledger"] + got["head_reserve"] <= got["virtual_ledger"])
        assert np.all(got["virtual_ledger"] <= 25184)
        groups = len({(t, m) for p in cases for t, m in enumerate(p)})
        queries = int(kind in ("text_open", "all_open", "text_feedback")) + int(kind == "text_feedback" and any(cases))
        # Frozen core executes five Linear calls; gates(24,24) contributes four w^2 MAC.
        # Initialization: enc4+fusion1+core5+head8. Action: drive1+core5+delta1+head2.
        expected_calls = (18 + 9 * groups + queries, 10 + 7 * groups + queries)
        assert env["expected_calls"](raw, kind) == expected_calls
        rows.append({"method": kind, "paths": [list(p) for p in cases],
                     "virtual_mac": virtual.tolist(), "physical_mac": got["physical_mac"].tolist(),
                     "saved_mac": expected_saved.tolist(), "calls_eager_control": expected_calls[0],
                     "calls_lazy_control": expected_calls[1], "calls_lazy_emission": 8})
    bad = {"traces": np.array([[-1, -1]]), "mac": np.array([10369]), "query_mac": np.array([0])}
    rejected = False
    try:
        env["ledgers"](bad, "none")
    except AssertionError:
        rejected = True
    assert rejected
    return {"schema": "lazy-decoder-ledger-witness-v1", "complete": True,
            "runner_sha256": sha(source), "verifier_sha256": sha(Path(__file__)),
            "path_policy_cases": sum(len(v) for v in selections.values()), "rows": rows,
            "malformed_virtual_ledger_rejected": rejected,
            "limits": "NumPy executes AST-extracted ledger functions only. No CUDA execution, decoder equivalence or wall-time saving is inferred."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = verify(Path(args.source))
    Path(args.output).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"complete": result["complete"], "path_policy_cases": result["path_policy_cases"]}))

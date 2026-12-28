"""Compare a compiled native candidate against the arbitrary-precision oracle."""

import argparse
import hashlib
import json
import random
import subprocess
import time
from fractions import Fraction as Q
from pathlib import Path

from edit_admissibility import AdmissibleEdit, IncompatibleEdit, solve_edit, verify_result


def cases():
    fixed = [
        ("minnorm", 3, [], [[1, 1, 0]], [[2]]),
        ("full_guard_conflict", 2, [[1, 0], [0, 1]], [[2, 3]], [[1]]),
        ("dependent_conflict", 2, [], [[1, 2], [2, 4]], [[3, 5], [6, 11]]),
        ("dependent_consistent", 2, [], [[1, 2], [2, 4]], [[3, 5], [6, 10]]),
        ("zero_key_zero_target", 2, [], [[0, 0]], [[0]]),
        ("zero_key_conflict", 2, [], [[0, 0]], [[1]]),
        ("new_feature", 2, [[1, 0]], [[1, 1]], [[1]]),
        ("near_guard", 2, [[1, 0]], [[1, Q(1, 10**18)]], [[1]]),
        ("retained_nonlinear_panel", 3, [[1, -1, 1], [1, 1, 1]], [[1, 0, 0]], [[1]]),
    ]
    rng = random.Random(20261209)
    for d in range(1, 7):
        for attempt in range(24):
            guard_count = d // 3
            guards = [[int(i == j) for j in range(d)] for i in range(guard_count)]
            planted = [[0 if j < guard_count else rng.randint(-3, 3) for j in range(d)]
                       for _ in range(2)]
            keys = [[rng.randint(-3, 3) for _ in range(d)] for _ in range(1 + attempt % 5)]
            targets = [[sum(a*b for a, b in zip(row, delta)) for delta in planted] for row in keys]
            if attempt % 3 == 0:
                keys.append(keys[-1][:])
                targets.append([targets[-1][0] + 1, targets[-1][1]])
            fixed.append((f"planted_d{d}_{attempt:02}", d, guards, keys, targets))
    return fixed


def as_input(d, g, k, r):
    tokens = [str(d), str(len(g)), str(len(k)), str(len(r[0]))]
    for row in g+k+r:
        tokens.extend(f"{Q(x).numerator}/{Q(x).denominator}" for x in row)
    return " ".join(tokens) + "\n"


def parse_native(output):
    lines = output.strip().splitlines()
    header = lines[0].split()
    if header[0] == "admissible":
        return AdmissibleEdit(tuple(tuple(map(Q, row.split())) for row in lines[1:]),
                              int(header[1]), int(header[2]), int(header[3]), Q(header[4]))
    if header[0] == "incompatible":
        return IncompatibleEdit(tuple(map(Q, lines[1].split())), tuple(map(Q, lines[2].split())))
    raise RuntimeError(output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--out", type=Path, default=Path("native_controls.json"))
    args = parser.parse_args()
    started = time.perf_counter()
    results = []
    fixed = cases()
    freeze = "".join(name + "\n" + as_input(d, g, k, r) for name, d, g, k, r in fixed)
    for name, d, g, k, r in fixed:
        oracle = solve_edit(g, k, r, features=d)
        if not verify_result(g, k, r, oracle):
            raise RuntimeError(f"oracle direct equality failure: {name}")
        result = {"name": name, "oracle": type(oracle).__name__, "direct_equalities": True}
        if args.binary:
            run = subprocess.run([str(args.binary.resolve())], input=as_input(d, g, k, r),
                                 text=True, capture_output=True, check=True, timeout=10)
            native = parse_native(run.stdout)
            if not verify_result(g, k, r, native):
                raise RuntimeError(f"native equality failure: {name}")
            if isinstance(oracle, AdmissibleEdit) and native != oracle:
                raise RuntimeError(f"native minimum norm mismatch: {name}")
            if type(native) is not type(oracle):
                raise RuntimeError(f"native feasibility mismatch: {name}")
            result["native_matches"] = True
        results.append(result)
    report = {
        "scope": "finite exact algebra controls; no model training or speed comparison",
        "case_freeze_sha256": hashlib.sha256(freeze.encode()).hexdigest(),
        "cases": len(results), "model_calls": 0, "backward_calls": 0,
        "native_executed": args.binary is not None,
        "elapsed_wall_s": time.perf_counter() - started,
        "results": results,
    }
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, sort_keys=True))


if __name__ == "__main__":
    main()

"""Compare every held-out distill.py root, feasible Q table and choice to Rust.

Run beside distill.py with the compiled output_bellman_cli as the only argument.
Budget units encode the discrete allocation model, not measured hardware MACs.
"""

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

import distill
import numpy as np


SEEDS = (81231, 91321, 147131)
HELD_OUT = 1024
ABS_TOL = 2e-14
BITS = (1, 2, 4, 8)


def graph(prob, weight, required):
    # One information node per observed success mask. A failed attempt loops
    # to its source. Rust owns both countdowns, including the terminal reserve.
    budget = required.bit_count() + distill.DEPTH
    lines = [f"P 16 0 {budget} {distill.DEPTH} {required} {distill.GAMMA} 1"]
    for state in range(16):
        lines.append("N 19")
        # Reconstruct joint terminal scores independently of NumPy emit_table.
        # Deliberately include all 15 bundles, even inadmissible ones.
        gains = [a * (1.0 if state & bit else 0.27) for a, bit in zip(weight, BITS)]
        raw = [0.0] * 16
        for mask in range(1, 16):
            i = mask.bit_length() - 1
            raw[mask] = raw[mask ^ (1 << i)] + gains[i]
            size = mask.bit_count()
            bonus = 0.15 if (state & mask & 10) == 10 else 0.0
            lines.append(f"E {mask} {size} {raw[mask] + bonus - 0.025 * size!r}")
        for bit, p in zip(BITS, prob, strict=True):
            lines.append(f"R {bit} 1 {-distill.FEE!r} 2 {state} {100-p} {state | bit} {p}")
    return "\n".join(lines) + "\n"


def parse(lines):
    tag, v, op, mask, cost = next(lines).split()
    if tag != "V":
        raise ValueError("missing root decision")
    q = {}
    for line in lines:
        if line == "END":
            return float(v), (op, int(mask)), int(cost), q
        tag, op_q, mask_q, value = line.split()
        key = (op_q, int(mask_q))
        if tag != "Q" or key in q:
            raise ValueError("invalid action table")
        q[key] = float(value)
    raise ValueError("missing end of response")


def study(binary, seed, split, baseline):
    wide = split == "wider"
    sample_seed = seed + 2 + int(wide)
    inp = distill.instance(HELD_OUT, sample_seed, wide)
    probs, weights, needs = inp
    values, rows = distill.solve(inp)
    emits = distill.emit_table(weights, needs, distill.DEPTH)[:, 0, :]
    gains = rows[-1][1][:, 0, :]
    best_emit = emits.argmax(axis=1)
    # The teacher predicts four advantages over the best immediate emission.
    refines = gains + emits.max(axis=1)[:, None]
    choices = np.column_stack((np.zeros(HELD_OUT), gains)).argmax(axis=1)
    mean = round(float(values.mean()), 9)
    if baseline["n"] != HELD_OUT or baseline["teacher"] != mean:
        raise ValueError(f"held-out data drift at {seed=} {split=}")
    totals = Counter()
    counts = Counter()
    max_v = max_q = 0.0
    request_hash = hashlib.sha256()
    for start in range(0, HELD_OUT, 128):
        indices = range(start, min(HELD_OUT, start + 128))
        text = "".join(
            graph(probs[i].tolist(), weights[i].tolist(), int(needs[i])) for i in indices
        )
        request_hash.update(text.encode("ascii"))
        result = subprocess.run(
            [binary], input=text, text=True, capture_output=True, check=True
        )
        lines = iter(result.stdout.splitlines())
        for i in indices:
            value, action, cost, q = parse(lines)
            expected = {("E", m): u for m, u in enumerate(emits[i]) if math.isfinite(u)}
            expected.update({("R", bit): u for bit, u in zip(BITS, refines[i], strict=True)})
            k = int(choices[i])
            chosen = ("R", BITS[k - 1]) if k else ("E", int(best_emit[i]))
            charge = 1 if k else chosen[1].bit_count()
            where = f"{seed=} {split=} {i=}"
            if q.keys() != expected.keys():
                raise ValueError(f"feasible actions differ {where} {q.keys() ^ expected.keys()}")
            if (action, cost) != (chosen, charge) or value != q[action]:
                raise ValueError(f"decision mismatch {where} {action=} {chosen=} {cost=}")
            if not all(math.isfinite(x) for x in (*q.values(), *expected.values(), values[i])):
                raise ArithmeticError(f"nonfinite value {where}")
            dv = abs(value - float(values[i]))
            dq = max(abs(q[a] - float(u)) for a, u in expected.items())
            if max(dv, dq) > ABS_TOL:
                raise ArithmeticError(f"value mismatch {where} {dv=} {dq=}")
            max_v = max(max_v, dv)
            max_q = max(max_q, dq)
            counts[f"{action[0]}{action[1]}"] += 1
            totals.update(op for op, mask in q)
        if next(lines, None) is not None:
            raise ValueError("unexpected trailing output")
    return {
        "training_seed": seed, "split": split, "sample_seed": sample_seed,
        "roots": sum(counts.values()), "teacher_mean": mean,
        "emit_q": totals["E"], "refine_q": totals["R"],
        "root_choices": dict(sorted(counts.items())),
        "max_abs_value_error": max_v, "max_abs_q_error": max_q,
        "graph_stream_sha256": request_hash.hexdigest(),
    }


def verify(binary):
    source = Path(distill.__file__)
    record = json.loads((source.parent / "results" / "local.json").read_text())
    baseline = {item["seed"]: item for item in record["studies"]}
    records = [
        study(binary, seed, split, baseline[seed][split]["all"])
        for seed in SEEDS
        for split in ("iid", "wider")
    ]
    return {
        "distill_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "numpy": np.__version__,
        "gamma": distill.GAMMA, "fee": distill.FEE, "depth": distill.DEPTH,
        "absolute_tolerance": ABS_TOL,
        "matched_roots": sum(r["roots"] for r in records),
        "matched_feasible_q": sum(r["emit_q"] + r["refine_q"] for r in records),
        "max_abs_value_error": max(r["max_abs_value_error"] for r in records),
        "max_abs_q_error": max(r["max_abs_q_error"] for r in records),
        "studies": records,
    }


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]).resolve()), indent=2, allow_nan=False))

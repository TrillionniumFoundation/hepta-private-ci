"""Reproduce the frozen synthetic seven-coordinate asynchronous gain experiment."""

import argparse
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import random

from gain_bounds import GainBound, GainMode, check_trace


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def generate(seed, delay, schedule):
    n = 7
    matrices = []
    for diagonal, neighbor, offset in (("1/2", "1/4", 1), ("5/8", "1/8", -1)):
        rows = [[Fraction(0) for _ in range(n)] for _ in range(n)]
        for i in range(n):
            rows[i][i] = Fraction(diagonal)
            rows[i][(i + offset) % n] = Fraction(neighbor)
        matrices.append(rows)
    # noise <= 8 and 0 <= upward-rounding residual < 1, hence r <= 9.
    modes = [GainMode(matrix, [9] * n) for matrix in matrices]
    bound = GainBound([1] * n, modes, "3/4", max_delay=delay,
                      sweep_steps=1 if schedule == "synchronous" else n)
    initial = [[(i + 1) * (1 << 24) + past * 97 for i in range(n)]
               for past in range(delay + 1)]
    history = list(initial)
    rng = random.Random(20261229 + seed * 101 + delay * 1009
                        + (1 if schedule == "round_robin" else 0))
    events = []
    for time in range(420):
        mode = rng.randrange(2)
        active = list(range(n)) if schedule == "synchronous" else [(time + seed) % n]
        delays = [[rng.randrange(delay + 1) for _ in range(n)] for _ in range(n)]
        nxt = list(history[-1])
        for i in active:
            exact = sum(matrices[mode][i][j] * history[-1 - delays[i][j]][j]
                        for j in range(n))
            nxt[i] = -(-exact.numerator // exact.denominator) + rng.randrange(9)
        events.append([mode, active, delays, nxt])
        history.append(nxt)
        history = history[-delay - 1:]
    return bound, initial, events


def qualify(output):
    output.mkdir(parents=True, exist_ok=False)
    sources = {}
    for name in ("gain_bounds.py", "qualify.py", "test_gain_bounds.py", "build_hia.py"):
        data = Path(__file__).with_name(name).read_bytes()
        sources[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    (output / "SOURCE_MANIFEST.json").write_bytes(encode(sources))
    rows = []
    for seed in (0, 1, 17, 97):
        for delay in (0, 1, 3, 9):
            for schedule in ("synchronous", "round_robin"):
                bound, initial, events = generate(seed, delay, schedule)
                result = check_trace(bound, initial, events)
                payload = encode({"initial_history": initial, "events": events})
                name = f"trace_{seed}_{delay}_{schedule}.json.gz"
                packed = gzip.compress(payload, mtime=0)
                (output / name).write_bytes(packed)
                rows.append({"seed": seed, "max_delay": delay, "schedule": schedule,
                             "trace": name, "trace_bytes": len(payload),
                             "trace_sha256": hashlib.sha256(payload).hexdigest(),
                             "packed_sha256": hashlib.sha256(packed).hexdigest(),
                             "check": result})
    summary = {
        "schema": "hepta.cell.synthetic-asynchronous-gain-qualification.v1",
        "runs": len(rows), "transitions": sum(r["check"]["transitions"] for r in rows),
        "coordinate_updates": sum(r["check"]["coordinate_updates"] for r in rows),
        "common_contraction": "3/4", "normalized_disturbance_bound": "9",
        "steady_radius": "36", "all_checked": True, "results": rows,
        "scope": "synthetic scalar comparison graphs; not measured gains of deployed cells",
        "native_execution": False, "rsi_improvement_established": False,
    }
    (output / "RESULT.json").write_bytes(encode(summary))
    return {key: value for key, value in summary.items() if key != "results"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(qualify(args.output), indent=2))

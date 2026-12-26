"""Compare held-out gain matrices to tiles.py on the data host. Emit only aggregates."""
import json
import math
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tile_policy import (
    COST, QUOTA, SEEDS, batches, configure, estimate, inputs, np, read_pair,
    torch, train_tiles,
)

Q = 1 << 24
BUDGET = 16 * QUOTA


def encode(mode, required, row):
    return f"{mode} {BUDGET} {required} " + " ".join(map(str, row.ravel().tolist())) + "\n"


def baseline(matrix, required):
    # Match the actual text_required construction of tile_policy.py. The
    # native solver structurally excludes disallowed masks before optimization.
    if required:
        matrix = matrix.copy()
        matrix[:, ::2] = -(1 + 32 * np.abs(matrix).max())
    return batches(matrix)


def verify(binary, scores):
    if not np.isfinite(scores).all() or len(scores) % 16 or scores.shape[1] != 16:
        raise ValueError("invalid held-out score matrix")
    fixed = np.rint(scores * Q)
    # All sums including the finite Python comparison penalty must be exactly
    # representable as f64; Rust Q mode has no such restriction.
    if np.abs(fixed).max() >= 2**42:
        raise ValueError("unsafe reference integer magnitude")
    fixed = fixed.astype(np.int64)
    lines = "".join(
        encode(mode, required, row)
        for required in (0, 1)
        for mode, values in (("F", scores), ("Q", fixed))
        for row in values.reshape(-1, 16, 16)
    )
    r = subprocess.run([binary], input=lines, check=True, capture_output=True, text=True, timeout=60)
    results = iter(r.stdout.splitlines())
    groups = {}
    for required in (0, 1):
        policies = []
        spend = []
        for mode, values in (("F", scores), ("Q", fixed)):
            expected = baseline(values, required)
            masks, total = [], 0
            for row in values.reshape(-1, 16, 16):
                kind, value, used, *choice = next(results).split()
                m = np.array(choice, dtype=int)
                if kind != mode or len(m) != 16 or not np.all((m >= 0) & (m < 16)):
                    raise ValueError("malformed response")
                if not np.all((m & required) == required):
                    raise ValueError("mandatory output missing")
                if int(used) > BUDGET or int(used) != COST[m].sum():
                    raise ValueError("inconsistent budget")
                checked = 0
                for u in row[np.arange(16), m].tolist():
                    checked += u
                if (float(value) if mode == "F" else int(value)) != checked:
                    raise ValueError("inconsistent value")
                total += int(used)
                masks.extend(m)
            if not np.array_equal(masks, expected):
                raise ValueError("Python and Rust masks disagree")
            policies.append(np.array(masks))
            spend.append(total)
        real, quantized = policies
        advantage = scores[np.arange(len(real)), real] - scores[np.arange(len(real)), quantized]
        gaps = [math.fsum(group) for group in advantage.reshape(-1, 16)]
        if min(gaps) < -1e-12 or max(gaps) > 16 / Q + 1e-12:
            raise ArithmeticError("unexpected quantization gap")
        groups["text_required" if required else "free"] = dict(
            masks_checked=len(real), float_mismatches=0, q24_mismatches=0,
            changed_by_quantization=int(np.count_nonzero(real != quantized)),
            max_batch_float_gap=max(gaps), used_tiles_float=spend[0], used_tiles_q24=spend[1],
        )
    if next(results, None) is not None:
        raise ValueError("extra response")
    return groups


@torch.no_grad()
def run(root, prefix, binary):
    configure()
    reports = {}
    for seed in SEEDS:
        pair = read_pair(root, prefix, seed)
        reg, _ = train_tiles(root, prefix, pair)
        per_split = {}
        for split in ("evaluation", "external", "replica"):
            x, _, _, ids, h = inputs(root, prefix, split, pair)
            g = estimate(reg, h).numpy()
            if len(g) != len(ids) or len(g) * 2 != len(x[0]):
                raise ValueError("invalid purchase count")
            per_split[split] = dict(rows=len(x[0]), bought=len(ids), **verify(binary, g))
        reports[seed] = per_split
    return dict(tile_budget=BUDGET, seeds=reports)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("upstream packet checks require assertions")
    print(json.dumps(run(*map(Path, sys.argv[1:])), indent=2, allow_nan=False))

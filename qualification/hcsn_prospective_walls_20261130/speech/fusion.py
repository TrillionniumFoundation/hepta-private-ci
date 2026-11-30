"""Historical Arabic-digit score fusion. Inputs are immutable upstream Actions ZIPs."""
import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np


INPUTS = {
    71: (15336825589, "9ea2e4376a8cc936b9b6ea8162bfa213433fb859aafad4d244693a0afbe88661"),
    137: (15336044941, "7dc814c43903685203f0b106193fc90f4d1c68afe0c41d58560d3c792d5106b2"),
    263: (15336582306, "87cc99645fd3f46f84b9eaff9c8d80a785e790bedc78213d1f3cbf371ce02f35"),
}
ARMS = ("raw_alternate", "trained_projected_all", "trained_boundary_all",
        "trained_physical_all", "frozen_physical_all")


def scaled_integers(row):
    # A power of two scales all 20 IEEE binary64 scores to exact integers.
    ratios = [float(x).as_integer_ratio() for x in row]
    common = max(d for _, d in ratios)
    return [n * (common // d) for n, d in ratios]


def feasible_interval(raw, other, label):
    """Coefficients on the line segment whose exact argmax is the correct digit."""
    both = scaled_integers([*raw, *other])
    raw, other = both[:len(raw)], both[len(raw):]
    lo, hi = Fraction(0), Fraction(1)
    closed_lo = closed_hi = True
    for rival in range(len(raw)):
        if rival == label:
            continue
        a = raw[label] - raw[rival]
        b = other[label] - other[rival]
        closed = label < rival  # numpy breaks ties in favor of lowest index
        if a == b:
            if a < 0 or (a == 0 and not closed):
                return None
            continue
        crossing = Fraction(a, a - b)
        if b > a:
            if crossing > lo:
                lo, closed_lo = crossing, closed
            elif crossing == lo:
                closed_lo = closed_lo and closed
        else:
            if crossing < hi:
                hi, closed_hi = crossing, closed
            elif crossing == hi:
                closed_hi = closed_hi and closed
    if hi < lo or (lo == hi and not (closed_lo and closed_hi)):
        return None
    return lo, hi, closed_lo, closed_hi


def peak(intervals):
    changes = defaultdict(lambda: [0, 0, 0, 0])
    for lo, hi, incl_lo, incl_hi in intervals:
        changes[lo][0 if incl_lo else 1] += 1
        changes[hi][2 if incl_hi else 3] += 1
    remaining = highest = 0
    for _, (cs, os, ce, oe) in sorted(changes.items()):
        at = remaining + cs - oe
        remaining = at + os - ce
        highest = max(highest, at, remaining)
    assert remaining == 0
    return highest


def check():
    iv = feasible_interval([3,0,2], [0,3,2], 2)
    assert iv == (Fraction(1,3), Fraction(2,3), False, False)
    assert feasible_interval([1,1], [1,1], 1) is None
    assert peak([(0,.5,True,False),(.5,1,True,True)]) == 1
    assert peak([(0,.5,True,True),(.5,1,True,True)]) == 2
    assert peak([(.5,.5,True,True)]) == 1


def nll(score, y):
    return float(np.mean(np.logaddexp.reduce(score, axis=1) - score[np.arange(len(score)), y]))


def measure(raw, other, y):
    fused = .5 * (raw + other)
    first, aux, both = [v.argmax(1) == y for v in (raw, other, fused)]
    intervals = [iv for a,b,label in zip(raw, other, y)
                 if (iv := feasible_interval(a,b,int(label))) is not None]
    common = peak(intervals)
    endpoint = int((first | aux).sum())
    assert max(first.sum(), aux.sum(), both.sum()) <= common <= len(intervals)
    assert endpoint <= len(intervals)
    return dict(n=len(y), raw_correct=int(first.sum()), auxiliary_correct=int(aux.sum()),
                fixed_correct=int(both.sum()), corrected=int((~first & both).sum()),
                regressed=int((first & ~both).sum()), raw_nll=nll(raw,y), fixed_nll=nll(fused,y),
                best_common_correct_upper=common, endpoint_oracle_correct_upper=endpoint,
                per_utterance_convex_correct_upper=len(intervals))


def load_files(root):
    inputs = {}
    for seed, (_, digest) in INPUTS.items():
        source = root / f"stream{seed}.zip"
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Wrong archive at {source}")
        with zipfile.ZipFile(source) as z:
            entries = {}
            for arm in ("raw", *ARMS[1:]):
                data = np.load(io.BytesIO(z.read(f"stream-result/{arm}_held.npz")))
                scores, y = data["logits"], data["label"]
                assert scores.shape == (2200, 10) and np.isfinite(scores).all()
                assert np.array_equal(scores.argmax(1), data["predicted"])
                entries[arm] = scores, y
            inputs[seed] = entries
    return inputs


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("archives", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    check()
    inputs = load_files(args.archives)
    seeds = list(inputs)
    result = {}
    for i, seed in enumerate(seeds):
        raw, y = inputs[seed]["raw"]
        result[seed] = {}
        for arm in ARMS:
            if arm == "raw_alternate":
                other, other_y = inputs[seeds[(i+1) % len(seeds)]]["raw"]
            else:
                other, other_y = inputs[seed][arm]
            assert np.array_equal(y, other_y)
            result[seed][arm] = measure(raw, other, y)
    encoded = json.dumps(result, indent=2, sort_keys=True)
    args.output.write_text(encoded + "\n")
    print(encoded)


if __name__ == "__main__":
    main()

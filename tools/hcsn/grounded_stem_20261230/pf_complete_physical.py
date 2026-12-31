"""Optional original Stem validation of the offline binary-completion exercise.

CPU-only. No training, modifying archives or writing to the checkout.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


PINNED = {
    "tools/hcsn/clock_organ_20261230/model.py": "8b1412f6ad9de1c63eaf61ded07ab0e4e0d06fbb045865c326e036b47e9d49f6",
    "tools/hcsn/leased_stem_20261230/model.py": "9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b",
    "tools/parameter_field/completion_readout.py": "5530580cffb0a4f025a5d2b7190346b0a049aab5981cf9aeafc5008e96c989d6",
    "tools/parameter_field/metric_margin_readout.py": "f5163b02e8f935fdcca85b3753f8ad450b12c3a1b559b1be52017477ad3a9510",
    "tools/parameter_field/margin_readout.py": "42e9b47fcaca7b434ad9b788d0efa79c580b7608a1f79763c693d27738e59cf2",
    "tools/parameter_field/mergeable_readout.py": "f5c411891252fefcfd92bcfc1de9ace67123e0fb2e8ce8ad68ade0730091c7d9"
}
ARMS = ("joint", "teacher", "query")
EPS = 2.0 ** -40


def check(flag, message):
    if not flag:
        raise RuntimeError(message)


def pull(root, pft):
    for name, sha in PINNED.items():
        if "parameter_field" in name and not pft:
            continue
        check(hashlib.sha256((root / name).read_bytes()).hexdigest() == sha, name)
    sys.path.insert(0, str(root.resolve()))
    from tools.hcsn.clock_organ_20261230.model import load_cells, margin
    return load_cells(), margin


def signal(s):
    x = np.zeros(32, dtype=np.float64)
    x[0] = s
    return x


def materialize(parent, spec):
    row = np.asarray(spec, dtype=np.float64)
    check(row.shape == (11,) and np.isfinite(row).all(), "invalid row")
    check(np.array_equal(row, row.astype(np.float32)), "not F32")
    W = parent.readout.copy()
    for j in (8, 12, 20):
        W[j], W[j+1] = -row, row
    child = parent.replace_readout(W)
    check(parent.core_id == child.core_id and np.array_equal(child.readout, W), "field")
    check(child.parent == parent.identity, "wrong parent identity")
    return child


def generate(model, margin, seed, n):
    # No target prefix or features here. Use strict greedy sign for n steps.
    state, x, hidden, gaps, result = model.initial(), seed, [], [], []
    for _ in range(n):
        logits, state, h = model.step(signal(x), state)
        d = margin(logits)
        x = 1 if d > 0 else -1
        gaps.append(d)
        result.append(x)
        hidden.append(h)
    return result, np.array(gaps), np.array(hidden)


def original_track(model, margin, observations):
    state, hidden, logits, gaps = model.initial(), [], [], []
    for x in observations:
        y, state, h = model.step(signal(x), state)
        hidden.append(h)
        logits.append(y)
        gaps.append(margin(y))
    return np.array(hidden), np.array(logits), np.array(gaps)


def first_wrong(got, target):
    return next((k+1 for k, (x, y) in enumerate(zip(got, target)) if x != y), 0)


def pft_controls(base, H, doc):
    from tools.parameter_field.completion_readout import completion_margin_patch
    from tools.parameter_field.metric_margin_readout import (
        feature_only_summary, minimum_metric_margin_patch)
    w = base.readout[8:10].astype(np.float64)
    coordinate = base.core_id
    labels = [int(x > 0) for x in doc["targets"]]
    summary = feature_only_summary(H, tuple(range(len(H))), coordinate)
    _, _, metric = minimum_metric_margin_patch(summary, coordinate, w, H[0],
                                               labels[0], .25, 1.)
    # One binary pair vs three copies.
    energy = 3 * float(metric["materialized_metric_energy"])
    check(abs(energy - doc["cases"][0]["teacher"]["realEnergy"]) <= 1e-9, "teacher metric")
    results = []
    for case in doc["cases"]:
        n = case["n"]
        try:
            _, _, info = completion_margin_patch(
                w, H[:n], labels[:n], .25,
                query_ids=tuple(range(n)), coordinate_id=coordinate)
        except ValueError as error:
            check(n >= 8 and "full row rank" in str(error), str(error))
            results.append(dict(n=n, rejected=str(error)))
        else:
            request = float(info["requested_update_frobenius_norm"]) * (3. ** .5)
            exact = case["interpolationRealNorm"]
            check(n <= 7 and abs(request-exact) <= 1e-7 * max(1., exact), "interpolation")
            results.append(dict(n=n, totalNorm=request, oracle=exact))
    return dict(teacherEnergy1=energy, completion=results)


def replay(base, margin, doc, pft):
    check(base.identity == doc["identity"], "unpinned parent")
    old = base.readout.copy()
    seed, target = doc["input"], doc["targets"]
    check(seed == 1 and len(target) == len(doc["cases"]) == 11, "fixed trajectory")
    observed = [seed] + target + [0]
    H, Y, signed = original_track(base, margin, observed)
    archive = np.asarray(doc["archivedHidden"])
    peak = float(np.max(np.abs(archive - H)))
    check(peak <= EPS, "teacher features beyond guard")
    parent_out, _, _ = generate(base, margin, seed, len(target))
    check(parent_out == doc["base"]["output"], "parent replay")
    details = []
    for n, case in enumerate(doc["cases"], 1):
        check(n == case["n"], "sequence length")
        expected = target[:n]
        direct = materialize(base, case["addRow"])
        add, _, _ = generate(direct, margin, seed, n)
        mismatch = first_wrong(add, expected)
        check(mismatch == case["addFirstWrong"], "sum baseline")
        record = dict(n=n, addFirstWrong=mismatch)
        for arm in ARMS:
            ref = case[arm]
            naive = materialize(base, ref["nearestRow"])
            nearest, gaps, _ = generate(naive, margin, seed, n)
            naive_margin = float(np.min(gaps * expected))
            check(first_wrong(nearest, expected) == ref["nearestFirstWrong"], "nearest prefix")
            check(abs(naive_margin - ref["nearestSigned"]) < 1e-8, "nearest margin")
            model = materialize(base, ref["positiveRow"])
            result, gaps, hidden = generate(model, margin, seed, n)
            gap = float(np.min(gaps * expected))
            check(result == expected, "greedy closure")
            check(gap >= .25 and gap + 1e-14 >= ref["robustMargin"], "strict positive margin")
            check(float(np.max(np.abs(hidden - archive[:n]))) <= EPS, "greedy guard")
            check(np.array_equal(hidden, H[:n]), "backbone changed")
            h, y, g = original_track(model, margin, observed)
            check(np.array_equal(h, H), "old backbone")
            cost = float(np.linalg.norm(model.readout.astype(float) - old.astype(float)))
            drift = float(np.linalg.norm(y - Y))
            shift = float(g[-1] - signed[-1])
            check(abs(cost - ref["norm"]) < 1e-8, "cost")
            check((cost <= 12) == ref["storedWithin12"], "budget group")
            check(abs(drift - ref["driftNorm"]) < 1e-8, "old logits")
            check(abs(shift - ref["oldQueryShift"]) < 1e-8, "old query")
            if arm == "query":
                check(abs(shift) <= ref["oldQueryUpper"] <= 2e-6, "terminal guard")
            record[arm] = dict(identity=model.identity, margin=gap, nearestMargin=naive_margin,
                               norm=cost, oldDrift=drift, oldQueryShift=shift)
        details.append(record)
    check(np.array_equal(old, base.readout), "mutated parent")
    result = dict(parent=base.identity, oldHiddenPeak=peak, details=details)
    if pft:
        result["pft"] = pft_controls(base, H, doc)
    return result


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("json", type=Path)
    cli.add_argument("--pft", action="store_true")
    args = cli.parse_args()
    raw = args.json.read_bytes()
    doc = json.loads(raw)
    models, margin = pull(args.root, args.pft)
    results = {name: replay(models[name], margin, doc["profiles"][name], args.pft)
               for name in ("fast", "slow")}
    cases = [item for view in results.values() for item in view["details"]]
    selected = [r[arm] for r in cases for arm in ARMS]
    print(json.dumps(dict(
        sha256=hashlib.sha256(raw).hexdigest(), numpy=np.__version__, python=sys.version,
        pft=args.pft, variants=len(selected), steps=sum(r["n"] for r in cases)*len(ARMS),
        minMargin=min(x["margin"] for x in selected),
        budget12=sum(x["norm"] <= 12 for x in selected),
        nearestStrict=sum(x["nearestMargin"] >= .25 for x in selected),
        additiveGreedy=sum(r["addFirstWrong"] == 0 for r in cases),
        queryPeak=max(abs(r["query"]["oldQueryShift"]) for r in cases),
        results=results), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()

"""Freeze both sides. Only aggregate metrics and prediction hashes leave this run."""
import json
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np

from utter_cell import render, P as SYNTH
from utter_eval import frozen
from voice_eval import decode
from vowel_cell import PRIMARY, classify_edited, SOURCE, DEST
from vowel_source import verify, catalog, SET

HERE = Path(__file__).resolve().parent


def lock():
    original = frozen()
    manifest = HERE/"vowel_frozen.sha256"
    for line in manifest.read_text().splitlines():
        expected, name = line.split()
        if sha256((HERE/name).read_bytes()).hexdigest() != expected:
            raise ValueError("modified file: "+name)
    return dict(original, vowel=sha256(manifest.read_bytes()).hexdigest())


def summary(y, a, ref, edited):
    right, base = (a == y), (ref == y)
    changed = (a != ref)
    if np.any(changed & ~((ref == SOURCE) & (a == DEST))):
        raise ValueError("change outside the scoped substitution")
    mat = np.zeros((10, 11), dtype=int)
    np.add.at(mat, (y, a), 1)
    rowdelta = mat.diagonal()-np.bincount(y[base], minlength=10)
    inserted = np.bincount(y[changed], minlength=10)
    if (rowdelta[DEST] != inserted[DEST] or rowdelta[SOURCE] != -inserted[SOURCE]
            or np.any(np.delete(rowdelta, [SOURCE, DEST]))):
        raise ValueError("inconsistent per-class changes")
    return {
        "n": len(y), "correct": int(right.sum()), "accuracy": float(right.mean()),
        "balanced_accuracy": float(np.mean(mat.diagonal()/mat.sum(1))),
        "truth_by_pred_then_abstain": mat.tolist(),
        "changed_by_truth": inserted.tolist(), "recall_count_delta": rowdelta.tolist(),
        "predicted_two": int((a == DEST).sum()), "true_positive_two": int(mat[DEST, DEST]),
        "changed": int(changed.sum()), "both_wrong_changed": int((changed & ~base & ~right).sum()),
        "primary_only_right": int(((edited == y) & ~right).sum()),
        "comparator_only_right": int(((edited != y) & right).sum()),
        "primary_disagreements": int((edited != a).sum())}


def evaluate(y, decisions):
    return {k: dict(summary(y, a, decisions["plain_dp" if k.startswith("plain_dp") else "frozen"],
                            decisions[PRIMARY]),
                    reference="plain_dp" if k.startswith("plain_dp") else "frozen")
            for k, a in decisions.items()}


def run(root):
    pins = lock()
    rows = catalog(root)
    observations, receipts, synth_ids = [], sha256(), []
    def observe(x):
        v, receipt = classify_edited(x)
        observations.append(v)
        receipts.update(bytes.fromhex(receipt["input_sha256"]))
        receipts.update(np.asarray(receipt["values"], dtype="<i8").tobytes())
    for oid, *_, item in rows:
        observe(decode(verify((root/(oid+".wav")).read_bytes(), oid, item["size"])))
    for hz in SYNTH["base_hz"]:
        for speed in SYNTH["tempo"]:
            for digit in range(10):
                observe(render(digit, hz, speed))
                synth_ids.append(digit)
    pred = {k: np.array([r[k] for r in observations]) for k in sorted(observations[0])}
    seals = {k: sha256(a.astype("i1").tobytes()).hexdigest() for k, a in pred.items()}
    out = {"freeze": pins, "object_set_sha256": SET, "primary": PRIMARY,
           "hia_gate_calls": len(observations), "gate_input_output_sha256": receipts.hexdigest(),
           "int8_prediction_sha256": seals}
    # Labels and grouping metadata stay outside classify_edited.
    y = np.array([r[1] for r in rows] + synth_ids)
    old = np.array([r[4] for r in rows] + [False]*len(synth_ids))
    natural = np.arange(len(y)) < len(rows)
    for scope, which in (("evaluation_5_14", natural), ("history_screen", old),
                         ("known_utter", ~natural)):
        out[scope] = evaluate(y[which], {k: a[which] for k, a in pred.items()})
    old_synth = json.loads((HERE/"utter_results.json").read_text())
    ref = old_synth["direct"]["source"]["renewal_theta"]["truth_by_pred_then_reject"]
    if out["known_utter"]["frozen"]["truth_by_pred_then_abstain"] != ref:
        raise ValueError("existing synthesis replay changed")
    totals = []
    for g in range(6):
        selected = np.array([r[2] == g for r in rows])
        before, after = [pred[k][natural][selected] for k in ("frozen", PRIMARY)]
        totals.append(int((after == y[natural][selected]).sum()-(before == y[natural][selected]).sum()))
    out["anonymous_group_net_sorted"] = sorted(totals)
    return out


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))

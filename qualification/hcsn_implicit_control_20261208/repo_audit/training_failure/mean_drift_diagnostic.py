"""Isolate batch-common feature drift in the already specified first update.

The compensation below uses the known diagnostic batch mean. It is an oracle
counterfactual on temporary logits, not a training procedure or new candidate.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"fp32"))
from primal import REFERENCE
from diagnose import convert, load_reference, sha256


def ce(logits, labels):
    shifted = logits-logits.max(1, keepdims=True)
    return float(np.mean(np.log(np.exp(shifted).sum(1))-shifted[np.arange(len(labels)), labels]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--forensics", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference-root", type=Path, default=REFERENCE)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh diagnostic output file")
    original = json.loads(args.forensics.read_text())
    assert sha256(args.reference_root/"classifier.py") == original["source_sha256"]["classifier.py"]
    data_path = args.reference_root/"data/pendigits_u8.npz"
    assert sha256(data_path) == original["source_sha256"]["data"]
    with np.load(data_path, allow_pickle=False) as data:
        raw = data["train"].copy()
    module = load_reference(args.reference_root)
    rows = []
    for case in original["hcsn"]:
        path = args.results/f"{case['pricing']}_{case['seed']}_initial.npz"
        assert sha256(path) == case["checkpoint_sha256"]["initial"]
        with np.load(path, allow_pickle=False) as data:
            params = {k:data[k].copy() for k in data.files}
        inputs, labels = convert(raw[case["first_batch_original_train_indices"]])
        target = np.eye(10)[labels]
        net = module.Network(pricing=case["pricing"])
        initial = net.forward(params, inputs, target, gradient=True)
        keys = tuple(k for k in module.TRAINABLE if case["pricing"] != "frozen" or k != "initial_control")
        gradient = {k:initial["gradient"][k] for k in keys}
        norm = np.sqrt(sum(np.sum(g*g) for g in gradient.values()))
        factor = min(1., 5/norm)
        after_params = {k:v.copy() for k,v in params.items()}
        for key,g in gradient.items():
            after_params[key] -= .01*factor*g/(abs(factor*g)+1e-8)
        after = net.forward(after_params, inputs, target)
        drift = (after["features"]-initial["features"])/params["scale"]
        mean_drift = drift.mean(0)
        varying_drift = drift-mean_drift
        logit_shift = mean_drift@after_params["readout"]
        compensated = after["prediction"]-logit_shift
        rows.append(dict(
            pricing=case["pricing"], seed=case["seed"], original_ce=initial["loss"],
            full_step_ce=after["loss"],
            oracle_mean_compensated_step_ce=ce(compensated, labels),
            scaled_feature_drift_max=float(abs(drift).max()),
            scaled_common_drift_max=float(abs(mean_drift).max()),
            scaled_sample_varying_drift_max=float(abs(varying_drift).max()),
            common_fraction_of_squared_feature_drift=float(len(drift)*np.sum(mean_drift**2)/np.sum(drift**2)),
            class_logit_common_offset=logit_shift.tolist(),
            class_logit_common_offset_range=float(np.ptp(logit_shift)),
        ))
    report = dict(
        scope="Original first training batch only. Oracle subtracts its exact common feature-induced logit shift; no parameter write, fitting, validation selection, or test access.",
        cases=rows,
        source_sha256={"mean_drift_diagnostic.py":sha256(__file__),
                       "forensics":sha256(args.forensics),
                       "classifier.py":sha256(args.reference_root/"classifier.py"),
                       "data":sha256(data_path)},
    )
    args.output.write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()

"""Posthoc decomposition of saved joint-digits scores, without policy selection."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


ROUTES = ["STOP", "T", "TI", "I", "IT"]
ACTOR_MACS = np.array([1536, 3072, 3072, 3072, 3072], dtype=np.float64)
FEES = ACTOR_MACS * 0.05 / 10000


def main(root, output):
    records = []
    for split in ["validation", "test"]:
        for seed in [1103, 2207, 3301]:
            for arm in ["controller_only", "supervised_controller", "joint", "joint_frozen_encoder"]:
                path = root / f"run/scores/{split}/{seed}/{arm}/per_input_metrics.npz"
                with np.load(path, allow_pickle=False) as data:
                    values = np.array([data[f"static_{a}::utility"].mean() for a in ROUTES])
                    qualities = np.array([data[f"static_{a}::G"].mean() for a in ROUTES])
                    frequencies = np.array([
                        data[f"learned_expected::route_probability_{a}"].astype(np.float64).mean()
                        for a in ROUTES
                    ])
                    dynamic_value = float(data["learned_expected::utility"].mean())
                    dynamic_quality = float(data["learned_expected::G"].mean())
                    best = int(values.argmax())
                    selection = float(dynamic_quality - frequencies @ qualities)
                    mixture_loss = float(frequencies @ (values[best] - values))
                    actor_fee = float(frequencies @ FEES)
                    per_input_values = np.stack([data[f"static_{a}::utility"] for a in ROUTES], 1)
                    target_choice = per_input_values.argmax(1)
                    upper = per_input_values.max(1).mean()
                    charged_upper = (per_input_values - FEES).max(1).mean()
                    residual = dynamic_value - values[best] - (selection - mixture_loss - actor_fee)
                    if abs(residual) > 1e-6:
                        raise ArithmeticError(f"Decomposition mismatch: {split}/{seed}/{arm}/{residual}")
                    records.append({
                        "split": split, "seed": seed, "arm": arm,
                        "best_static_route_retrospective": ROUTES[best],
                        "static_V": dict(zip(ROUTES, values.tolist())),
                        "w": dict(zip(ROUTES, frequencies.tolist())),
                        "dynamic_J": dynamic_value,
                        "selection_S": selection,
                        "mixture_loss_M": mixture_loss,
                        "actor_fee": actor_fee,
                        "identity_residual": float(residual),
                        "dynamic_minus_best_static": float(dynamic_value - values[best]),
                        "target_informed_per_input_route_upper_no_control_cost": float(upper),
                        "target_informed_per_input_route_upper_registered_dynamic_cost": float(charged_upper),
                        "target_informed_route_counts": dict(zip(ROUTES, np.bincount(target_choice, minlength=5).tolist())),
                        "target_informed_initial_route_headroom": float(charged_upper - values[best]),
                        "dynamic_pixel_error": float(data["learned_expected::weighted_mse"].mean()),
                        "static_best_pixel_error": float(data[f"static_{ROUTES[best]}::weighted_mse"].mean()),
                        "mse_gain_TI_over_T": float((data["static_T::weighted_mse"] - data["static_TI::weighted_mse"]).mean()),
                        "quality_gain_TI_over_T": float((data["static_TI::G"] - data["static_T::G"]).mean()),
                        "control_cost_break_even_for_frozen_policy": float((selection - mixture_loss) / (frequencies @ ACTOR_MACS)),
                        "score_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    })
    result = {
        "schema": "hepta.joint-digits.posthoc-failure-decomposition.v1",
        "archive_sha256": "fcf44c688d7127e9b4605a51db3761663e6fc169346b2e89103823b06008c11b",
        "targets_read_via_saved_scores": True,
        "scope": (
            "Posthoc diagnostic on previously evaluated saved scores. No policy/checkpoint choice, "
            "new efficacy or independence claim. Target-informed per-input route upper is "
            "inadmissible at deployment and does not upper-bound all history-aware policies."
        ),
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "records": records,
    }
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print("SAVED", output)
    for record in records:
        if record["split"] == "test":
            keys = ["seed", "arm", "selection_S", "mixture_loss_M", "actor_fee",
                    "dynamic_minus_best_static", "target_informed_initial_route_headroom",
                    "target_informed_route_counts", "quality_gain_TI_over_T", "mse_gain_TI_over_T"]
            print(json.dumps({key: record[key] for key in keys}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.bundle, args.output)

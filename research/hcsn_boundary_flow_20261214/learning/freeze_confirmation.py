"""Freeze new system-identification cases and paired timing before execution."""
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    output = HERE / "prospective_confirmation_protocol_v1.json"
    if output.exists():
        raise FileExistsError(output)
    table_path = HERE.parent / "reference/liquidity_field_table_v1.json"
    table = json.loads(table_path.read_text())
    coefficients = np.asarray(table["chebyshev_coefficients"])
    configurations = [
        ("moderate_excitatory", [.24, .78, .00035], (2026121427, 2026121428), ((27., 37.), (21., 43.))),
        ("inhibitory_fast_adaptation", [-.18, 1.05, .00032], (2026121437, 2026121438), ((25., 33.), (19., 39.))),
    ]
    cases = []
    for name, teacher, seeds, periods in configurations:
        panels = {}
        for panel, seed, pair in zip(("train", "heldout"), seeds, periods, strict=True):
            rng = np.random.default_rng(seed)
            initial = np.empty((12, 2, 3))
            initial[..., 0] = rng.uniform(-.75, .22, (12, 2))
            initial[..., 1] = rng.uniform(.02, 1.5, (12, 2))
            initial[..., 2] = rng.uniform(-1.5, .5, (12, 2))
            node = .0003 * np.tanh(initial[..., 2]) / table["liquidity_half"]
            initial[..., 0] += np.polynomial.chebyshev.chebval(node, coefficients[:, 0])
            phase = rng.uniform(-np.pi, np.pi, (12, 2))
            offset = rng.uniform(-.01, .01, (12, 2))
            ticks = np.arange(64)[:, None, None]
            drive = (offset[None] + .018 * np.sin(2 * np.pi * ticks / pair[0] + phase)
                     + .012 * np.cos(2 * np.pi * ticks / pair[1] + phase / 2))
            assert np.max(np.abs(drive)) < .05
            panels[panel] = {"seed": seed, "physical_initial_state": initial.reshape(12, 6).tolist(),
                             "drive_by_step": drive.tolist(), "input_periods_in_steps": list(pair)}
        cases.append({"name": name, "teacher_theta": teacher, "panels": panels})
    orders = [
        {"case": cases[0]["name"], "replicate": 1, "order": ["adjoint_adam", "box_gn"]},
        {"case": cases[1]["name"], "replicate": 1, "order": ["box_gn", "adjoint_adam"]},
        {"case": cases[0]["name"], "replicate": 2, "order": ["box_gn", "adjoint_adam"]},
        {"case": cases[1]["name"], "replicate": 2, "order": ["adjoint_adam", "box_gn"]},
        {"case": cases[0]["name"], "replicate": 3, "order": ["adjoint_adam", "box_gn"]},
        {"case": cases[1]["name"], "replicate": 3, "order": ["box_gn", "adjoint_adam"]},
    ]
    protocol = {
        "schema": "hcsn-prospective-confirmation-protocol-v1",
        "frozen_before_confirmation_execution": True,
        "designed_after_exploratory_results": True,
        "exploratory_results": {"adam": "fa649e5a5bd1ea11cf0d77f0428fa27aa663ff171aed7d19353548fd418ce984",
                                "failed_lm": "46773319aee8ce3bc91d87a9dbd86952951b360d8da8650e40a6dbda593db092",
                                "box_gn": "49724912ac348bcf4d27a448b5779b8df0be4f9fc6c5d40ac33615e35090c9eb"},
        "source_sha256": {"generator": sha(Path(__file__)), "table": sha(table_path),
                           "independent_field": sha(HERE / "independent_review.py"),
                           "box_qp": sha(HERE / "box_qp.py"),
                           "unchanged_box_protocol": sha(HERE / "box_gn_identification_protocol_v1.json")},
        "graph": [[0., 1.], [1., 0.]], "student_initial_theta": [.12, .5, .0002],
        "dtype": "float64", "device": "cpu", "threads": 1,
        "dt": 1/128, "steps": 64, "observed_steps": [8, 16, 32, 64],
        "channel_scales": [1.3, 1.62, 2.6],
        "parameter_map": "theta=(.5*u0,.3+.9*u1,.00049*u2) for BOTH optimizers",
        "parameter_lower": [-1., 0., 0.], "parameter_upper": [1., 1., 1.],
        "student_backend": "Identical IndependentField and analytic actual SSPRK3 A/B for both methods. Adjoint Adam stores A/B and reverses them; box-GN propagates forward sensitivities through those same A/B.",
        "teacher_backend": "Same NumPy field and step for both methods; each timed run regenerates its own teacher and records output-byte hashes.",
        "gradient_contract": "Reverse sweep adds all4 observation state gradients and direct b_theta terms, then P0_x=-b_theta from fixed physical initial a; all initial physical z derivatives also include -b_z.",
        "common_train_gate": {"normalized_mse_max": .005**2, "fraction_of_initial_mse_max": .1},
        "heldout_gate": {"normalized_mse_max": .005**2, "fraction_of_initial_mse_max": .1},
        "heldout_policy": "Generate heldout teacher and evaluate initial/final student only after training stops; these quantities never control updates or stopping. A timing comparison is qualified only when both members of a pair pass heldout.",
        "adjoint_adam": {"maximum_updates": 128, "learning_rate": .06,
                         "learning_rate_after_update80": .02, "betas": [.9, .999], "epsilon": 1e-8,
                         "weight_decay": 0., "parameter_projection": "orthogonal clipping into the same physical-coordinate box"},
        "box_gn": {"protocol": "box_gn_identification_protocol_v1.json",
                   "numerical_rules_unchanged": True, "maximum_outer_iterations": 16,
                   "only_stopping_change": "Stop at first completed iteration meeting the common training gate."},
        "initial_gradient_check": {"forward_vs_adjoint_absolute_tolerance": 1e-10,
                                   "historical_torch_absolute_tolerance": 1e-10,
                                   "historical_initial_physical_coordinate": [0, 0]},
        "paired_orders": orders, "cases": cases,
        "whole_payload_budget_seconds": 480., "official_job_limit_seconds": 600,
        "per_run_budget_seconds": 120.,
        "timing_contract": "Every timed method run starts before fresh field/table preparation and train-teacher generation, includes baseline plus common forward/adjoint initial-gradient check, all accepted/rejected updates and derivative costs, and final heldout teacher/baseline/final evaluation. Report first train-gate time and total-to-heldout-validated result separately. Shared Python/NumPy imports, frozen input loading and historical Torch preflight are measured once and reported separately; external queue excluded. No source generation or model compilation charged asymmetrically.",
        "claim_policy": "Three timing repetitions per each of two fresh teacher/input cases; repetitions are timing observations, not six independent learning tasks. Report paired ratios only for common train+heldout success, keep failures/partial runs. No foundation-model or generic optimizer superiority claim."
    }
    output.write_text(json.dumps(protocol, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"protocol_sha256": sha(output), "bytes": output.stat().st_size,
                      "new_cases": len(cases), "paired_blocks": len(orders), "executed": False}))


if __name__ == "__main__":
    main()

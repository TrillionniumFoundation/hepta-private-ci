"""Freeze a synthetic identification protocol before any optimizer execution."""
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TABLE = HERE.parent / "reference/liquidity_field_table_v1.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    output = HERE / "system_identification_protocol_v1.json"
    if output.exists():
        raise FileExistsError(output)
    table = json.loads(TABLE.read_text())
    coefficients = np.asarray(table["chebyshev_coefficients"])
    panels = {}
    for name, seed, periods in (("train", 2026121407, (32., 19.)),
                                ("heldout", 2026121408, (23., 41.))):
        rng = np.random.default_rng(seed)
        batch, cells, steps = 12, 2, 64
        initial = np.empty((batch, cells, 3))
        initial[..., 0] = rng.uniform(-.75, .22, (batch, cells))
        initial[..., 1] = rng.uniform(.02, 1.5, (batch, cells))
        initial[..., 2] = rng.uniform(-1.5, .5, (batch, cells))
        ell = table["liquidity_mid"] + .0003 * np.tanh(initial[..., 2])
        node = (ell - table["liquidity_mid"]) / table["liquidity_half"]
        boundary = np.polynomial.chebyshev.chebval(node, coefficients[:, 0])
        initial[..., 0] += boundary
        phase = rng.uniform(-np.pi, np.pi, (batch, cells))
        offset = rng.uniform(-.01, .01, (batch, cells))
        ticks = np.arange(steps)[:, None, None]
        drive = (offset[None] + .018 * np.sin(2 * np.pi * ticks / periods[0] + phase)
                 + .012 * np.cos(2 * np.pi * ticks / periods[1] + phase / 2))
        assert np.max(np.abs(drive)) < .05
        panels[name] = {"seed": seed, "physical_initial_state": initial.reshape(batch, -1).tolist(),
                        "drive_by_step": drive.tolist(), "input_periods_in_steps": list(periods)}
    protocol = {
        "schema": "hcsn-system-identification-protocol-v1",
        "frozen_before_training": True,
        "source_sha256": {"generator": sha(Path(__file__)), "table": sha(TABLE),
                           "torch_flow": sha(HERE / "torch_crosscheck.py")},
        "model": "current confined x/h/z SSPRK3 network; two cells, three shared dynamical parameters",
        "graph": [[0., 1.], [1., 0.]],
        "teacher_theta": [.3, .9, .0004],
        "student_initial_theta": [.12, .5, .0002],
        "theta_order": ["coupling_weight", "adaptation_rate", "boundary_amplitude"],
        "theta_map": "w=.5*tanh(q0); eta=.3+.9*sigmoid(q1); amplitude=.00049*sigmoid(q2)",
        "coordinate_contract": "All fixed initial inputs are physical (a,h,z). For every student or teacher theta, initialize x=a-beta(ell0+amplitude*tanh(z)); observation a=x+beta uses the same current theta. Initial and terminal boundary derivatives remain in the graph.",
        "input_contract": "Each drive is held fixed during one complete SSPRK3 step; switching times do not depend on parameters.",
        "dtype": "float64", "device": "cpu", "num_threads": 1,
        "dt": 1/128, "steps": 64, "observed_steps": [8, 16, 32, 64],
        "observation": "full (a,h,z) at four fixed times; complete teacher state supervision",
        "channel_scales": [1.3, 1.62, 2.6],
        "loss": "mean squared error after dividing each (a,h,z) residual by channel_scales",
        "optimizer": {"name": "Adam", "updates": 128, "betas": [.9, .999], "epsilon": 1e-8,
                      "learning_rate": .06, "learning_rate_after_update80": .02,
                      "weight_decay": 0., "gradient_clipping": None,
                      "checkpoint_selection": "fixed final update128; no validation selection or early stopping"},
        "gradient_check": {"raw_parameter_step": 1e-4, "physical_initial_step": 1e-5,
                           "relative_tolerance": 2e-4, "absolute_tolerance": 2e-8,
                           "absolute_initial_flat_index": [0, 0]},
        "quality_gates": {"training_mse_ratio_max": .1, "heldout_mse_ratio_max": .1,
                          "training_normalized_rmse_max": .005,
                          "heldout_normalized_rmse_max": .005},
        "parameter_error_reporting": "absolute error and error divided by full parameter domain width; no parameter recovery gate",
        "heldout_policy": "different frozen initial states, phases, offsets and forcing frequencies; evaluated only before training and after fixed final update",
        "time_budget_seconds": 240.,
        "progress_every_updates": 16,
        "panels": panels,
        "scope": "Teacher-generated system identification of the same numerical model, with full state observations and no observation noise. This is actual BP optimization of three shared parameters, not natural-data learning, multilayer weight learning, foundation-model training or a comparison of learning algorithms.",
        "claim_policy": "Keep all failures and partial runs. The final quality gate is a finite protocol result, not a generic trainability or identifiability theorem. No training speedup is claimed. Timings include teacher generation, gradient checks, training and baseline/final evaluations; source generation and remote queue latency are separate."
    }
    output.write_text(json.dumps(protocol, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"protocol": str(output), "sha256": sha(output), "bytes": output.stat().st_size,
                      "training_executed": False}))


if __name__ == "__main__":
    main()

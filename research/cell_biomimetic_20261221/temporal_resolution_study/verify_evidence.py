"""Post-run audit: integrity, independent rational oracle and coordinate lemma.

This adds no training, data selection, new seeds or parameter updates.
"""

from fractions import Fraction
import hashlib
import json
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
EVIDENCE = BASE / "evidence_v1"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rational_step(record):
    delta, scale = Fraction(record["T"], 256), 2 ** 24
    expected = []
    for state, params in zip(record["state_in_q24"], record["parameters"]):
        lcode, ocode, ux, uy = params
        a, b = 1 + delta * Fraction(lcode, 256), delta * Fraction(ocode, 256)
        denominator = a * a + b * b
        rx = Fraction(state[0], scale) + delta * Fraction(ux, 4096)
        ry = Fraction(state[1], scale) + delta * Fraction(uy, 4096)
        rational = ((a * rx - b * ry) / denominator, (b * rx + a * ry) / denominator)
        rounded = []
        for value in rational:
            value = value * scale + Fraction(1, 2)
            rounded.append(value.numerator // value.denominator)
        expected.append(rounded)
    return expected


def main():
    cfg = json.loads((BASE / "PROTOCOL.json").read_text())
    freeze = json.loads((BASE / "SOURCE_FREEZE.json").read_text())
    manifest = json.loads((EVIDENCE / "ARTIFACT_MANIFEST.json").read_text())
    for name, value in freeze["sha256"].items():
        assert digest(BASE / name) == value, name
    for name, value in manifest["sha256"].items():
        assert digest(EVIDENCE / name) == value, name
    for patterns in cfg["grids"].values():
        assert all(sum(pattern) == cfg["event_interval_ticks"] for pattern in patterns)
        assert all(0 < tick <= 512 for pattern in patterns for tick in pattern)
    probe = json.loads((EVIDENCE / "native_probe_inputs_and_integer_oracle.json").read_text())
    rational_steps = 0
    for arm in probe["arms"].values():
        previous = [[0, 0] for _ in range(4)]
        for record in arm["steps"]:
            assert record["state_in_q24"] == previous
            assert rational_step(record) == record["expected_state_out_q24"]
            assert all(sum(c * c for c in state) <= (8 * 2 ** 24) ** 2 for state in record["expected_state_out_q24"])
            previous = record["expected_state_out_q24"]
            rational_steps += 1
    operators = np.load(EVIDENCE / "linear_input_response_operators.npz")
    max_coordinate_residual = 0.0
    for grid in ("coarse", "fine"):
        delta = cfg["grids"][grid][0][0] / 256
        transform = np.zeros((8, 8))
        for block, (lcode, ocode) in enumerate(zip(cfg["lambda_q8"], cfg["omega_q8"])):
            a, b = 1 + delta * lcode / 256, delta * ocode / 256
            ix = slice(2 * block, 2 * block + 2)
            transform[ix, ix] = a * np.array([[a, -b], [b, a]]) / (a * a + b * b)
        for horizon in cfg["test_horizons"]:
            for left, right in (("rot_be", "rot_shared_input"), ("diag_q_rot_input", "diag_q_shared_input")):
                kleft = operators[f"h{horizon}_{grid}_{left}"]
                kright = operators[f"h{horizon}_{grid}_{right}"]
                residual = float(np.max(np.abs(kleft - transform @ kright)))
                max_coordinate_residual = max(max_coordinate_residual, residual)
                assert residual < 3e-14
    result = {
        "status": "pass",
        "classification": "post-run integrity and algebra audit; no new scientific trials",
        "frozen_source_files_verified": len(freeze["sha256"]),
        "evidence_files_verified_before_audit": len(manifest["sha256"]),
        "exact_fraction_probe_steps": rational_steps,
        "exact_fraction_block_updates": rational_steps * 4,
        "native_execution": False,
        "constant_grid_G_coordinate_identity_max_error": max_coordinate_residual,
        "script_sha256": digest(Path(__file__)),
        "limitations": "finite floating identity checks support but do not replace the analytic lemma; no theorem about unseen tasks",
    }
    (EVIDENCE / "POSTRUN_CHECKS.json").write_text(json.dumps(result, indent=2) + "\n")
    manifest = {p.name: digest(p) for p in sorted(EVIDENCE.iterdir()) if p.is_file() and p.name != "ARTIFACT_MANIFEST.json"}
    (EVIDENCE / "ARTIFACT_MANIFEST.json").write_text(json.dumps({"sha256": manifest}, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()

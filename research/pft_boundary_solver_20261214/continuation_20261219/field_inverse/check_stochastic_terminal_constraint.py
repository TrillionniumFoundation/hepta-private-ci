"""Prespecified scalar LQ closed-form evaluation; no simulation or model run."""

import hashlib
import json
import math
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
NOTE = BASE / "STOCHASTIC_TERMINAL_CONSTRAINT_ZH.md"
OUTPUT = BASE / "STOCHASTIC_TERMINAL_CONSTRAINT_VALUES.json"
A, T, SIGMA = 1.0, 1.0, 1.0
KAPPAS = (1, 4, 16, 256, 4096, 65536)
RELATIVE_IDENTITY_TOLERANCE = 5e-14


def main():
    started, cpu_started = time.perf_counter(), time.process_time()
    rows = []
    for kappa in KAPPAS:
        d = 1.0 + kappa * T
        bias = -A / d
        variance = SIGMA**2 * T / d
        mse = bias**2 + variance
        mean_energy = 0.5 * A**2 * kappa**2 * T / d**2
        noise_energy = 0.5 * SIGMA**2 * (math.log1p(kappa * T) - kappa * T / d)
        energy = mean_energy + noise_energy
        penalty = 0.5 * kappa * mse
        value = 0.5 * A**2 * kappa / d + 0.5 * SIGMA**2 * math.log1p(kappa * T)
        identity_error = abs(math.fsum([energy, penalty, -value]))
        tolerance = RELATIVE_IDENTITY_TOLERANCE * max(1.0, abs(value))
        assert identity_error <= tolerance
        rows.append({
            "kappa": kappa, "terminal_bias": bias, "terminal_variance": variance,
            "terminal_mse": mse, "mean_control_energy": mean_energy,
            "noise_control_energy": noise_energy, "total_control_energy": energy,
            "expected_terminal_penalty": penalty, "value_at_zero": value,
            "costate_terminal_mean": kappa * bias,
            "costate_terminal_variance": kappa**2 * variance,
            "energy_plus_penalty_identity_abs_error": identity_error,
            "identity_tolerance": tolerance, "identity_passed": True,
        })
    result = {
        "schema": "pft.scalar_stochastic_terminal.closed_form.v1",
        "status": "SIX_PRESPECIFIED_CLOSED_FORM_IDENTITIES_PASSED",
        "calculation_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "note_sha256": hashlib.sha256(NOTE.read_bytes()).hexdigest(),
        "parameters": {"a": A, "T": T, "sigma": SIGMA, "kappas": list(KAPPAS)},
        "method": "Python standard-library binary64 closed-form evaluation using log1p and fsum",
        "identity_tolerance_rule": "5e-14 * max(1, abs(value_at_zero))",
        "rows": rows,
        "maximum_identity_abs_error": max(row["energy_plus_penalty_identity_abs_error"] for row in rows),
        "terminal_mse_strictly_decreases_on_prespecified_grid": all(
            left["terminal_mse"] > right["terminal_mse"] for left, right in zip(rows, rows[1:])
        ),
        "total_cost_strictly_increases_on_prespecified_grid": all(
            left["value_at_zero"] < right["value_at_zero"] for left, right in zip(rows, rows[1:])
        ),
        "mean_constraint_minimum_energy": A**2 / (2 * T),
        "constant_mean_control_terminal_variance": SIGMA**2 * T,
        "hard_constraint_forced_tail_square_energy_lower_bound": 2 * SIGMA**2,
        "scope": {"simulated_paths": 0, "model_calls": 0, "remote_jobs": 0,
                  "proof_by_numeric_grid_claimed": False, "new_general_PFT_theorem_claimed": False},
        "runtime": {"python": sys.version.split()[0],
                    "calculation_wall_seconds": time.perf_counter() - started,
                    "calculation_cpu_seconds": time.process_time() - cpu_started},
    }
    data = (json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    with OUTPUT.open("xb") as stream:
        stream.write(data)
    print(json.dumps({"status": result["status"], "bytes": len(data),
                      "sha256": hashlib.sha256(data).hexdigest(),
                      "maximum_identity_abs_error": result["maximum_identity_abs_error"]}))


if __name__ == "__main__":
    main()

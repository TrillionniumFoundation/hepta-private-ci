"""Frozen finite-time check of the causal one-state boundary receiver.

The state solution is evaluated analytically on each prescribed noise interval.
No sampled finite differences, numerical ODE trajectory, or period wrapping
supplies the receiver output. Numerical norms use independent fixed quadratures.
"""

from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import time

import numpy as np

from boundary_channel_bounds import prove


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def main():
    started = time.perf_counter()
    protocol_path = HERE / "causal_decode_protocol.json"
    protocol = json.loads(protocol_path.read_text())
    bound = prove()
    lower = bound["profiles"][1]["normalized_boundary_derivative_lower"]
    exact_lower = Fraction(int(lower["numerator"]), int(lower["denominator"]))
    slope_lower = float(np.nextafter(float(exact_lower), -np.inf))
    spec = importlib.util.spec_from_file_location(
        "causal_decoder_frozen_field", ROOT / "reference/liquidity_field.py"
    )
    field = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(field)
    static = field.prepare_numpy(
        ROOT / "reference/liquidity_field_table_v1.json", protocol["table_sha256"]
    )
    eta, amplitude = protocol["eta"], protocol["amplitude"]
    low, high = protocol["z_interval"]
    period, intervals = protocol["period"], protocol["intervals"]
    width = period / intervals
    initial_z = protocol["initial_adaptation"]
    initial_w = protocol["initial_receiver_state"]
    x0 = protocol["margin"]["constant"]
    frequencies = 2 * np.pi * np.array([1.0, 3.0]) / period
    x_modes = np.array(
        [-1j * protocol["margin"]["sin_harmonic_1"],
         protocol["margin"]["cos_harmonic_3"]], dtype=np.complex128
    )
    z_modes = 2 * eta * x_modes / (eta + 1j * frequencies)
    z_periodic_initial = 2 * x0 + z_modes.real.sum()
    z_transient = initial_z - z_periodic_initial
    margin_derivative_rms = float(
        np.sqrt(np.sum(np.abs(1j * frequencies * x_modes) ** 2) / 2)
    )
    random_steps = np.random.default_rng(protocol["noise_seed"]).uniform(
        -1.0, 1.0, intervals
    )

    def message(z):
        liquidity = static["mid"] + amplitude * np.tanh(z)
        return field.condition_numpy(static, liquidity)["b"] / protocol["message_scale"]

    endpoints = message(np.array([low, high], dtype=np.float64))

    def inverse(received):
        projected = np.clip(received, endpoints[0], endpoints[1])
        left = np.full_like(projected, low)
        right = np.full_like(projected, high)
        for _ in range(protocol["inverse_iterations"]):
            middle = (left + right) / 2
            move_left = message(middle) < projected
            left = np.where(move_left, middle, left)
            right = np.where(move_left, right, middle)
        return (left + right) / 2, int(np.count_nonzero(projected != received))

    records = []
    for rate in protocol["receiver_rates"]:
        a = rate / (2 * eta)
        b = (1 - rate / eta) / 2
        q_initial = a * initial_z + b * initial_w
        initial_error = q_initial - (
            x0 + x_modes.real.sum()
        )
        memory_noise_gain = max(1.0, rate / eta) / 2
        initial_rms_bound = abs(initial_error) * np.sqrt(
            -np.expm1(-2 * rate * period) / (2 * rate * period)
        )
        derivative_rms_bound = margin_derivative_rms / rate
        for case in protocol["cases"]:
            quadratures = []
            for order in protocol["quadrature_orders"]:
                nodes, weights = np.polynomial.legendre.leggauss(order)
                tau = width * (nodes + 1) / 2
                times = np.arange(intervals)[:, None] * width + tau[None, :]
                flattened = times.ravel()
                waves = np.exp(1j * flattened[:, None] * frequencies[None, :])
                x = x0 + (waves * x_modes).real.sum(axis=1)
                z = (
                    2 * x0 + (waves * z_modes).real.sum(axis=1)
                    + z_transient * np.exp(-eta * flattened)
                )
                if not np.all((z >= low) & (z <= high)):
                    raise ValueError("true adaptation left the declared slope interval")
                w_modes = rate * z_modes / (rate + 1j * frequencies)
                w_periodic_initial = 2 * x0 + w_modes.real.sum()
                clean_w = (
                    2 * x0 + (waves * w_modes).real.sum(axis=1)
                    + (initial_w - w_periodic_initial) * np.exp(-rate * flattened)
                )
                if rate == eta:
                    clean_w += rate * z_transient * flattened * np.exp(-rate * flattened)
                else:
                    clean_w += (
                        rate * z_transient / (rate - eta)
                        * (np.exp(-eta * flattened) - np.exp(-rate * flattened))
                    )
                clean_output = a * z + b * clean_w
                q_modes = rate * x_modes / (rate + 1j * frequencies)
                q_periodic_initial = x0 + q_modes.real.sum()
                direct_margin_filter = (
                    x0 + (waves * q_modes).real.sum(axis=1)
                    + (q_initial - q_periodic_initial) * np.exp(-rate * flattened)
                )
                clean_identity_error = float(
                    np.max(np.abs(clean_output - direct_margin_filter))
                )
                clean_y = message(z)
                if "inverse_coordinate_step_amplitude" in case:
                    steps = case["inverse_coordinate_step_amplitude"] * random_steps
                    desired_inverse = z + np.repeat(steps, order)
                    if not np.all((desired_inverse >= low) & (desired_inverse <= high)):
                        raise ValueError("prescribed inverse-coordinate steps left the slope interval")
                    received = message(desired_inverse)
                    state_at_start = np.zeros(intervals, dtype=np.float64)
                    decay = np.exp(-rate * width)
                    for index in range(1, intervals):
                        state_at_start[index] = (
                            decay * state_at_start[index - 1]
                            - np.expm1(-rate * width) * steps[index - 1]
                        )
                    local_decay = np.exp(-rate * tau)[None, :]
                    noise_w = (
                        local_decay * state_at_start[:, None]
                        - np.expm1(-rate * tau)[None, :] * steps[:, None]
                    ).ravel()
                    receiver_w = clean_w + noise_w
                else:
                    received = np.full_like(
                        z, endpoints[0] - case["message_below_lower_endpoint"]
                    )
                    desired_inverse = np.full_like(z, low)
                    receiver_w = (
                        low + (initial_w - low) * np.exp(-rate * flattened)
                    )
                recovered_z, projection_count = inverse(received)
                inverse_error = float(np.max(np.abs(recovered_z - desired_inverse)))
                recovered_x = a * recovered_z + b * receiver_w

                def rms(values):
                    return float(
                        np.sqrt(
                            (values.reshape(intervals, order) ** 2 * weights[None, :]).sum()
                            / (2 * intervals)
                        )
                    )

                message_noise = rms(received - clean_y)
                inverse_noise = rms(recovered_z - z)
                output_noise = rms(recovered_x - clean_output)
                total_error = rms(recovered_x - x)
                clean_bias = rms(clean_output - x)
                noise_budget = memory_noise_gain * message_noise / slope_lower
                total_budget = initial_rms_bound + derivative_rms_bound + noise_budget
                slack = protocol["budgets"]["inequality_comparison_slack"]
                comparisons = {
                    "inverse_lipschitz": inverse_noise <= message_noise / slope_lower + slack,
                    "zero_state_noise_gain": output_noise <= noise_budget + slack,
                    "finite_time_clean_bias": clean_bias <= initial_rms_bound + derivative_rms_bound + slack,
                    "finite_time_total_error": total_error <= total_budget + slack,
                }
                quadratures.append({
                    "order": order,
                    "message_noise_rms": message_noise,
                    "inverse_noise_rms": inverse_noise,
                    "output_noise_rms": output_noise,
                    "margin_rms_error": total_error,
                    "clean_bias_rms": clean_bias,
                    "initial_transient_budget": float(initial_rms_bound),
                    "derivative_budget": derivative_rms_bound,
                    "message_noise_budget": float(noise_budget),
                    "total_budget_binary64_before_slack": float(total_budget),
                    "inverse_max_error": inverse_error,
                    "clean_filter_identity_max_error": clean_identity_error,
                    "projection_count": projection_count,
                    "sample_count": int(flattened.size),
                    "comparisons": {key: bool(value) for key, value in comparisons.items()},
                })
            refinement_keys = [
                "message_noise_rms", "inverse_noise_rms", "output_noise_rms",
                "margin_rms_error", "clean_bias_rms",
            ]
            refinement_difference = max(
                abs(quadratures[0][key] - quadratures[1][key]) for key in refinement_keys
            )
            checks = {
                "all_energy_inequalities": all(all(q["comparisons"].values()) for q in quadratures),
                "inverse_numerical_budget": max(q["inverse_max_error"] for q in quadratures)
                    <= protocol["budgets"]["inverse_max_error"],
                "clean_filter_identity": max(q["clean_filter_identity_max_error"] for q in quadratures)
                    <= protocol["budgets"]["clean_filter_identity_max_error"],
                "quadrature_refinement": refinement_difference
                    <= protocol["budgets"]["quadrature_refinement_max_difference"],
                "saturation_control": case["name"] != "lower_saturation" or all(
                    q["projection_count"] == q["sample_count"] for q in quadratures
                ),
            }
            records.append({
                "receiver_rate": rate,
                "case": case["name"],
                "initial_clean_output": float(q_initial),
                "initial_clean_error": float(initial_error),
                "inverse_coordinate_noise_gain_upper": float(memory_noise_gain),
                "quadratures": quadratures,
                "quadrature_refinement_max_difference": float(refinement_difference),
                "checks": {key: bool(value) for key, value in checks.items()},
                "pass": bool(all(checks.values())),
            })
    result = {
        "schema": "hepta-hcsn-causal-boundary-decoder-result-v1",
        "protocol": protocol,
        "protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "proof_sources": bound["sources"],
        "rational_bound_pass": bound["status"] == "pass",
        "uniform_slope_lower_rounded_down": slope_lower,
        "true_margin_derivative_rms": margin_derivative_rms,
        "initial_adaptation_minus_steady_value": float(z_transient),
        "records": records,
        "pass": bool(bound["status"] == "pass" and all(row["pass"] for row in records)),
        "elapsed_seconds": time.perf_counter() - started,
        "device": "CPU",
        "scope": protocol["scope"],
    }
    output = HERE / "causal_decode_v1.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({
        "pass": result["pass"],
        "elapsed_seconds": result["elapsed_seconds"],
        "records": [{
            "rate": row["receiver_rate"], "case": row["case"], "pass": row["pass"],
            "error": row["quadratures"][-1]["margin_rms_error"],
            "budget": row["quadratures"][-1]["total_budget_binary64_before_slack"],
            "message_noise": row["quadratures"][-1]["message_noise_rms"],
            "refinement": row["quadrature_refinement_max_difference"],
        } for row in records],
    }, indent=2))
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

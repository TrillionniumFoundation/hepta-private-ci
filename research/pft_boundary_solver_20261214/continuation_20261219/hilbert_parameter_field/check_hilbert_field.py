"""One frozen local analytic check; this does not run a model or a remote owner."""

import argparse
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time


HERE = Path(__file__).resolve().parent
SOURCE_NAMES = {
    "check_hilbert_field.py", "PROTOCOL.json", "DERIVATION_ZH.md", "README.md"
}
np = None
INTEGRATION_WORK = {"calls": 0, "node_visits": 0}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_sources(expected_manifest_sha256):
    manifest_path = HERE / "SOURCE_FREEZE.json"
    require(not manifest_path.is_symlink(), "manifest must not be a symlink")
    require(sha256(manifest_path) == expected_manifest_sha256, "manifest SHA mismatch")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    require(manifest["schema"] == "pft.hilbert-parameter-field.source-freeze.v1",
            "unrecognized source-freeze schema")
    require(set(manifest["files"]) == SOURCE_NAMES, "source set mismatch")
    for name, expected in manifest["files"].items():
        path = HERE / name
        require(not path.is_symlink(), "frozen source must not be a symlink")
        require(sha256(path) == expected, "frozen source SHA mismatch: " + name)
    return manifest


def kernel_interval(left, right):
    logarithm = math.log1p(right) - math.log1p(left)
    length = right - left
    cross = length - logarithm
    second = (right * right - left * left) / 2 - length + logarithm
    return np.array([[logarithm, cross], [cross, second]], dtype=np.float64)


@lru_cache(maxsize=None)
def legendre_base(order):
    return np.polynomial.legendre.leggauss(order)


def gauss_grid(order, left=0.0, right=1.0):
    nodes, weights = legendre_base(order)
    INTEGRATION_WORK["calls"] += 1
    INTEGRATION_WORK["node_visits"] += order
    scale = (right - left) / 2
    return (left + right) / 2 + scale * nodes, scale * weights


def analytic_values(nu, coefficients):
    logarithm = math.log(2.0)
    a, b = float(nu[1]), float(nu[0] - nu[1])
    linear = np.array([a + b * logarithm, a / 2 + b * (1 - logarithm)])
    squares = np.array([
        a * a + 2 * a * b * logarithm + b * b / 2,
        a * a / 2 + 2 * a * b * (1 - logarithm) + b * b * (logarithm - 0.5)
    ])
    return {
        "a": a, "b": b, "linear": linear, "squares": squares,
        "F": linear + coefficients * squares,
        "Q_norm_squared": 1.5 * a * a + 2 * a * b + b * b * logarithm
    }


def quadrature_values(nu, coefficients, order, left=0.0, right=1.0):
    nodes, weights = gauss_grid(order, left, right)
    kernels = np.stack([np.ones_like(nodes), nodes])
    field = (nu[0] + nu[1] * nodes) / (1 + nodes)
    gram = (kernels * (weights / (1 + nodes))) @ kernels.T
    linear = kernels @ (weights * field)
    squares = kernels @ (weights * field * field)
    return {
        "K": gram, "linear": linear, "squares": squares,
        "F": linear + coefficients * squares,
        "Q_norm_squared": float(np.dot(weights, (1 + nodes) * field * field))
    }


def polynomial_integral(coefficients, moment=0):
    return sum((Fraction(int(c), i + moment + 1)
                for i, c in enumerate(coefficients)), Fraction(0))


def run_checks(protocol, groups):
    atol = protocol["numerical_comparison"]["absolute_tolerance"]
    rtol = protocol["numerical_comparison"]["relative_tolerance"]

    def close(actual, expected):
        np.testing.assert_allclose(actual, expected, atol=atol, rtol=rtol)

    target = np.array(protocol["target"], dtype=np.float64)
    coefficients = np.array(protocol["nonlinear_quadratic_coefficients"])
    orders = protocol["quadrature_orders"]
    gram = kernel_interval(0.0, 1.0)
    spectrum = np.linalg.eigvalsh(gram)
    determinant = float(np.linalg.det(gram))
    close(determinant, 1.5 * math.log(2) - 1)
    require(spectrum[0] > 0, "finite-output derivative must be onto")
    sigma = math.sqrt(float(spectrum[0]))
    hessian_norms = np.array(protocol["white_hessian_component_operator_norms"])
    close(hessian_norms, [2 * coefficients[0], coefficients[1]])
    lipschitz = float(np.linalg.norm(hessian_norms))
    epsilon = protocol["jacobian_error_epsilon"]
    require(epsilon == 0, "this example uses its exact derivative at zero")
    e0 = epsilon / sigma
    rho = 2 * float(np.linalg.norm(target)) / (1 - e0)
    contraction = e0 + lipschitz * rho / (sigma * sigma)
    radius = protocol["white_radius_R"]
    require(contraction < 1 and rho / sigma <= radius, "contraction admission failed")
    logarithm_lower = 2 * sum((Fraction(1, (2*j + 1) * 3**(2*j + 1))
                               for j in range(3)), Fraction(0))
    logarithm_upper = logarithm_lower + Fraction(2, 7 * 3**7) / (1 - Fraction(1, 9))
    require(Fraction(693, 1000) < logarithm_lower < logarithm_upper < Fraction(694, 1000),
            "rational logarithm enclosure failed")
    spectral_lower = (Fraction(3, 2) * Fraction(693, 1000) - 1) / (
        2 * Fraction(694, 1000) - Fraction(1, 2))
    require(spectral_lower > Fraction(44, 1000), "coarse spectral lower bound failed")
    require(Fraction(2, 1000) < Fraction(45, 1000)**2, "coarse rho bound failed")
    require(Fraction(1, 10)**2 + Fraction(1, 40)**2 < Fraction(104, 1000)**2,
            "coarse Lipschitz bound failed")
    require(Fraction(104, 1000) * Fraction(45, 1000) / Fraction(44, 1000)
            < Fraction(107, 1000), "coarse contraction bound failed")
    require(Fraction(45, 1000)**2 / Fraction(44, 1000) < Fraction(215, 1000)**2,
            "coarse radius bound failed")
    ball_image_bound = (1 + contraction) * rho / 2
    groups.append({
        "name": protocol["check_groups"][0], "passed": True,
        "K": gram.tolist(), "determinant": determinant, "eigenvalues": spectrum.tolist(),
        "sigma": sigma, "global_L": lipschitz, "e0": e0, "rho": rho,
        "contraction_q": contraction, "section_white_radius_bound": rho / sigma,
        "ball_image_norm_bound": ball_image_bound, "R": radius,
        "rational_log2_lower": str(logarithm_lower),
        "rational_log2_upper": str(logarithm_upper),
        "rational_sigma_squared_lower": str(spectral_lower),
        "coarse_exact_q_upper": "107/1000", "coarse_exact_white_radius_upper": "215/1000"
    })

    nu_linear = np.linalg.solve(gram, target)
    linear_values = analytic_values(nu_linear, coefficients)
    close(linear_values["linear"], target)
    close(linear_values["Q_norm_squared"], nu_linear @ gram @ nu_linear)
    minimum_energy = linear_values["Q_norm_squared"] / 2
    null_coefficients = protocol["nullspace_polynomial_ascending_coefficients"]
    square_coefficients = np.convolve(null_coefficients, null_coefficients).tolist()
    weighted_coefficients = np.convolve(square_coefficients, [1, 1]).tolist()
    exact_null_moments = [polynomial_integral(null_coefficients, j) for j in [0, 1]]
    exact_null_norm = polynomial_integral(weighted_coefficients)
    require(exact_null_moments == [0, 0] and exact_null_norm == Fraction(3, 10),
            "exact nullspace polynomial identities failed")
    linear_quadrature = []
    for order in orders:
        numerical = quadrature_values(nu_linear, coefficients, order)
        close(numerical["K"], gram)
        for key in ["linear", "squares", "F", "Q_norm_squared"]:
            close(numerical[key], linear_values[key])
        nodes, weights = gauss_grid(order)
        field = (nu_linear[0] + nu_linear[1] * nodes) / (1 + nodes)
        null = np.polynomial.polynomial.polyval(nodes, null_coefficients)
        cross = float(np.dot(weights, (1 + nodes) * field * null))
        close(cross, 0)
        shifts = []
        for amplitude in protocol["nullspace_amplitudes"]:
            shifted = field + amplitude * null
            moments = np.array([np.dot(weights, shifted), np.dot(weights, nodes * shifted)])
            energy = float(np.dot(weights, (1 + nodes) * shifted * shifted)) / 2
            expected_energy = minimum_energy + 0.15 * amplitude * amplitude
            close(moments, target)
            close(energy, expected_energy)
            shifts.append({"amplitude": amplitude, "energy": energy,
                           "energy_difference": energy - minimum_energy,
                           "expected_difference": 0.15 * amplitude * amplitude})
        linear_quadrature.append({"order": order, "K_max_abs_error": float(
            np.max(np.abs(numerical["K"] - gram))), "Q_cross_with_null": cross,
            "linear_residual_norm": float(np.linalg.norm(numerical["linear"] - target)),
            "shifted_feasible_energies": shifts})
    groups.append({"name": protocol["check_groups"][1], "passed": True,
                   "multiplier": nu_linear.tolist(), "minimum_energy": minimum_energy,
                   "exact_null_moments": [str(v) for v in exact_null_moments],
                   "exact_null_Q_norm_squared": str(exact_null_norm),
                   "quadrature": linear_quadrature})

    cuts = protocol["owner_cuts"]
    require(cuts[0] == 0 and cuts[-1] == 1 and all(a < b for a, b in zip(cuts, cuts[1:])),
            "parameter owner intervals must partition the domain")
    owner_records = []
    owner_grams = [kernel_interval(a, b) for a, b in zip(cuts, cuts[1:])]
    close(sum(owner_grams), gram)
    for (left, right), owner_gram in zip(zip(cuts, cuts[1:]), owner_grams):
        local_linear = owner_gram @ nu_linear
        local_energy = float(nu_linear @ owner_gram @ nu_linear) / 2
        errors = []
        for order in orders:
            numerical = quadrature_values(nu_linear, coefficients, order, left, right)
            close(numerical["K"], owner_gram)
            close(numerical["linear"], local_linear)
            close(numerical["Q_norm_squared"] / 2, local_energy)
            errors.append({"order": order, "K_max_abs_error": float(np.max(
                np.abs(numerical["K"] - owner_gram)))})
        owner_records.append({"interval": [left, right], "K": owner_gram.tolist(),
                              "linear_contribution": local_linear.tolist(),
                              "minimum_field_energy_contribution": local_energy,
                              "quadrature": errors})
    close(sum((item @ nu_linear for item in owner_grams)), target)
    close(sum(item["minimum_field_energy_contribution"] for item in owner_records),
          minimum_energy)
    groups.append({"name": protocol["check_groups"][2], "passed": True,
                   "owners": owner_records, "physical_owner_execution": False,
                   "scope": "Additive integrals on a fixed measurable parameter partition."})

    z = np.array(protocol["initial_section_coordinate"], dtype=np.float64)
    require(np.array_equal(z, np.zeros(2)), "registered initial section point changed")
    states = []
    final_nu = None
    for update in range(protocol["maximum_map_updates"] + 1):
        nu = np.linalg.solve(gram, z)
        values = analytic_values(nu, coefficients)
        residual = values["F"] - target
        residual_norm = float(np.linalg.norm(residual))
        white_norm = math.sqrt(max(0.0, float(nu @ gram @ nu)))
        require(float(np.linalg.norm(z)) <= rho + atol and white_norm <= radius + atol,
                "iterate left the admitted section ball")
        states.append({"update": update, "z": z.tolist(), "nu": nu.tolist(),
                       "a": values["a"], "b": values["b"], "F": values["F"].tolist(),
                       "residual_norm": residual_norm, "white_norm": white_norm,
                       "posterior_Q_norm_bound_float": residual_norm / (sigma * (1 - contraction))})
        if residual_norm <= protocol["residual_stopping_tolerance"]:
            final_nu = nu
            break
        if update == protocol["maximum_map_updates"]:
            break
        next_z = target - (values["F"] - z)
        require(float(np.linalg.norm(next_z)) <= ball_image_bound + atol,
                "computed map image exceeded analytic ball bound")
        if update >= 1:
            previous_step = np.linalg.norm(z - np.array(states[-2]["z"]))
            require(np.linalg.norm(next_z - z) <= contraction * previous_step + atol,
                    "successive numerical map steps exceeded the admitted contraction")
        z = next_z
    require(final_nu is not None, "registered section iteration failed to converge")
    final_bound = states[-1]["posterior_Q_norm_bound_float"]
    for state in states:
        difference = np.array(state["nu"]) - final_nu
        measured_distance = math.sqrt(max(0.0, float(difference @ gram @ difference)))
        two_bounds = state["posterior_Q_norm_bound_float"] + final_bound
        require(measured_distance <= two_bounds + atol,
                "distance between approximate points exceeded sum of posterior bounds")
        state["Q_distance_to_final_approximation"] = measured_distance
        state["sum_of_two_posterior_bounds_float"] = two_bounds
    nonlinear_quadrature = []
    for order in orders:
        maximum_errors = {key: 0.0 for key in ["K", "linear", "squares", "F", "Q_norm_squared"]}
        for state in states:
            nu = np.array(state["nu"])
            values = analytic_values(nu, coefficients)
            numerical = quadrature_values(nu, coefficients, order)
            for key in maximum_errors:
                expected = gram if key == "K" else values[key]
                close(numerical[key], expected)
                maximum_errors[key] = max(maximum_errors[key], float(np.max(
                    np.abs(np.asarray(numerical[key]) - np.asarray(expected)))))
        nonlinear_quadrature.append({"order": order, "max_abs_errors_over_all_states": maximum_errors,
                                     "final_independent_residual_norm": float(np.linalg.norm(
                                         numerical["F"] - target))})
    groups.append({"name": protocol["check_groups"][3], "passed": True,
                   "map_updates": states[-1]["update"], "analytic_F_evaluations": len(states),
                   "states": states, "quadrature": nonlinear_quadrature,
                   "scope": "Selected section; posterior numbers use F64 without rounding enclosure."})

    data_jacobian = np.array([[1.0], [1.0]])
    data_target = np.array([1.0, 1.0])
    true_data_gram = data_jacobian @ data_jacobian.T
    correct_delta = float((data_jacobian.T @ np.array([0.5, 0.5]))[0])
    wrong_gram = np.diag(np.diag(true_data_gram))
    wrong_delta = float((data_jacobian.T @ np.linalg.solve(wrong_gram, data_target))[0])
    close(correct_delta, 1)
    close(wrong_delta, 2)
    wrong_residual = float(np.linalg.norm(data_jacobian[:, 0] * wrong_delta - data_target))
    close(wrong_residual, math.sqrt(2))
    groups.append({"name": protocol["check_groups"][4], "passed": True,
                   "J": data_jacobian.tolist(), "true_K": true_data_gram.tolist(),
                   "incorrect_cross_terms_removed_K": wrong_gram.tolist(),
                   "correct_delta": correct_delta, "wrong_delta": wrong_delta,
                   "wrong_residual_norm": wrong_residual})

    sequence = []
    for n in protocol["noncoercive_sequence_n"]:
        nodes, weights = gauss_grid(orders[0], 0, 1 / n)
        field = np.full_like(nodes, n, dtype=np.float64)
        mass = float(np.dot(weights, field))
        norm_squared = float(np.dot(weights, field * field))
        energy = float(np.dot(weights, nodes * nodes * field * field)) / 2
        exact_energy = Fraction(1, 6 * n)
        close(mass, 1)
        close(norm_squared, n)
        close(energy, float(exact_energy))
        sequence.append({"n": n, "mass": mass, "L2_norm_squared": norm_squared,
                         "energy": energy, "exact_energy": str(exact_energy)})
    require(all(a["energy"] > b["energy"] for a, b in zip(sequence, sequence[1:])),
            "registered noncoercive sequence is not decreasing")
    groups.append({"name": protocol["check_groups"][5], "passed": True,
                   "sequence": sequence,
                   "scope": "Finite measurements check formulas; analytic proof establishes nonattainment."})
    require([group["name"] for group in groups] == protocol["check_groups"], "check set incomplete")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output
    if not output.is_absolute() or output.exists() or not output.parent.is_dir():
        parser.error("output must be an absolute, new file in an existing directory")
    if output.name in SOURCE_NAMES or output.name == "SOURCE_FREEZE.json":
        parser.error("output cannot be a frozen source filename")
    wall_started, cpu_started = time.perf_counter(), time.process_time()
    record = {"schema": "pft.hilbert-parameter-field.result.v1", "complete": False,
              "check_groups": [], "source_freeze_sha256": args.source_freeze_sha256,
              "execution": "local analytic F64 and exact-rational checks only",
              "real_model_calls": 0, "remote_calls": 0, "physical_owner_jobs": 0}
    stage = "source_admission"
    try:
        manifest = verify_sources(args.source_freeze_sha256)
        protocol = json.loads((HERE / "PROTOCOL.json").read_text(encoding="utf-8"))
        require(protocol["id"] == "pft-hilbert-parameter-field-20261219-v1", "protocol ID mismatch")
        require(not any(protocol["claims"].values()), "unsupported claim enabled")
        record["source_files"] = manifest["files"]
        record["protocol_id"] = protocol["id"]
        record["claims"] = protocol["claims"]
        stage = "numpy_import"
        global np
        import numpy as np
        record["environment"] = {"python": platform.python_version(), "numpy": np.__version__,
                                 "platform": sys.platform}
        stage = "registered_checks"
        run_checks(protocol, record["check_groups"])
        stage = "source_readback"
        require(verify_sources(args.source_freeze_sha256) == manifest, "source manifest changed")
        record["complete"] = True
        stage = "complete"
    except Exception as error:
        record["error"] = {"stage": stage, "type": type(error).__name__, "message": str(error)}
    record["timing"] = {"wall_seconds": time.perf_counter() - wall_started,
                        "process_cpu_seconds": time.process_time() - cpu_started,
                        "scope": "Source admission, dependency import, all checks and readback; excludes final JSON serialization."}
    record["quadrature_work"] = dict(INTEGRATION_WORK)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"complete": record["complete"], "completed_groups": len(record["check_groups"]),
                      "result_sha256": sha256(output), "result_bytes": output.stat().st_size,
                      "wall_seconds": record["timing"]["wall_seconds"]}, sort_keys=True))
    return 0 if record["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())

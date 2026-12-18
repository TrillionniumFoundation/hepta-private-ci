"""Small independent high-precision review after the official receiver probe.

Uses mpmath Chebyshev functions and bisection of the ideal inverse, plus its
implicit derivative. Reconstructs complete local Jacobians with the earlier
independent neural field. Does not rerun the full official domain/trajectory
experiment, optimize a model, or claim floating errors equal Newton bounds.
"""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import sys
import time

import mpmath as mp
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from independent_review import IndependentField
from smooth_receiver import SmoothNoisyFlow, project_c1


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def number(value):
    value = F(value)
    return mp.mpf(value.numerator) / value.denominator


def rational(value):
    return F(int(value["numerator"]), int(value["denominator"]))


def max_error(left, right):
    left, right = np.asarray(left, dtype=float), np.asarray(right, dtype=float)
    if left.shape != right.shape or not np.isfinite(left).all() or not np.isfinite(right).all():
        raise ValueError("finite matching comparison shapes")
    return float(np.max(np.abs(left - right)))


class HighPrecisionReceiver:
    def __init__(self, table):
        self.coefficients = [number(row[0]) for row in table["chebyshev_coefficients"]]
        self.half = number(table["liquidity_half"])
        self.normalization, self.fraction = number(.001), number(.001)
        self.inverse_cache = {}

    def boundary(self, z, amplitude):
        argument = amplitude * mp.tanh(z) / self.half
        return sum(coefficient * mp.chebyt(index, argument)
                   for index, coefficient in enumerate(self.coefficients)) / self.normalization

    def endpoints(self, amplitude):
        return self.boundary(number(-2.), amplitude), self.boundary(number(.6), amplitude)

    def project(self, value, lower, upper):
        width = self.fraction * (upper - lower)
        if value <= lower:
            return lower + width / 2
        if value < lower + width:
            return lower + width / 2 + (value - lower)**2 / (2 * width)
        if value <= upper - width:
            return value
        if value < upper:
            return upper - width / 2 - (upper - value)**2 / (2 * width)
        return upper - width / 2

    def inverse(self, target, amplitude):
        key = (mp.nstr(target, 90), mp.nstr(amplitude, 90))
        if key not in self.inverse_cache:
            lower, upper = number(-2.), number(.6)
            if not self.boundary(lower, amplitude) < target < self.boundary(upper, amplitude):
                raise ValueError("strict high-precision inverse bracket")
            for _ in range(200):
                middle = (lower + upper) / 2
                if self.boundary(middle, amplitude) < target:
                    lower = middle
                else:
                    upper = middle
            self.inverse_cache[key] = (lower + upper) / 2
        return self.inverse_cache[key]

    def response(self, z, amplitude, noise):
        lower, upper = self.endpoints(amplitude)
        emitted = self.boundary(z, amplitude)
        noisy = emitted + noise
        target = self.project(noisy, lower, upper)
        received = self.inverse(target, amplitude)
        projection_y = mp.diff(lambda y: self.project(y, lower, upper), noisy)
        receiver_z = mp.diff(lambda q: self.boundary(q, amplitude), received)
        sender_z = mp.diff(lambda q: self.boundary(q, amplitude), z)
        receiver_e = mp.diff(lambda e: self.boundary(received, e), amplitude)
        total_projected_e = mp.diff(lambda e: self.project(
            self.boundary(z, e) + noise, *self.endpoints(e)), amplitude)
        return {"received": received, "received_z": projection_y * sender_z / receiver_z,
                "received_noise": projection_y / receiver_z,
                "received_e": (total_projected_e - receiver_e) / receiver_z}


def scalar_review(record, oracle, protocol):
    amplitude = number(record["amplitude"])
    lower, upper = record["lower"], record["upper"]
    width = record["width"]
    inputs = [lower-width, lower, lower+width/2, lower+width, (lower+upper)/2,
              upper-width, upper-width/2, upper, upper+width, -1e300, 1e300]
    high_lower, high_upper = oracle.endpoints(amplitude)
    projection, inverse, endpoint_derivatives, slopes = [], [], [], []
    lower_e = mp.diff(lambda e: oracle.endpoints(e)[0], amplitude)
    upper_e = mp.diff(lambda e: oracle.endpoints(e)[1], amplitude)
    candidate, slope, endpoint = project_c1(np.asarray(inputs), lower, upper, float(lower_e), float(upper_e))
    # Use the actual recorded input/endpoints for projection arithmetic; the
    # high-precision boundary polynomial is independently checked separately.
    frozen_lower, frozen_upper = number(lower), number(upper)
    for value, projected in zip(inputs, record["projected_values"], strict=True):
        y = number(value)
        projection.append(float(oracle.project(y, frozen_lower, frozen_upper)))
        slopes.append(float(mp.diff(lambda v: oracle.project(v, frozen_lower, frozen_upper), y)))
        # Keep the noisy value fixed; perturb both endpoints and width.
        endpoint_derivatives.append(float(mp.diff(lambda parameter: oracle.project(
            y, frozen_lower + parameter * lower_e, frozen_upper + parameter * upper_e), mp.mpf(0))))
        inverse.append(float(oracle.inverse(number(projected), amplitude)))
    metrics = {"boundary_endpoints_max_error": max_error([lower, upper], [high_lower, high_upper]),
               "projection_value_max_error": max_error(candidate, projection),
               "recorded_projection_max_error": max_error(candidate, record["projected_values"]),
               "projection_input_derivative_max_error": max_error(slope, slopes),
               "projection_endpoint_chain_scaled_error": max_error(endpoint, endpoint_derivatives) * .00049,
               "recorded_inverse_high_precision_max_error": max_error(record["received"], inverse)}
    checks = {key: value <= (protocol["budgets"]["inverse_error"] if "inverse" in key or "boundary" in key
                             else protocol["budgets"]["local_derivative"]) for key, value in metrics.items()}
    return {"amplitude": record["amplitude"], "metrics": metrics, "checks": checks, "pass": all(checks.values())}


def assembled_local(state, theta, noise, graph, drive, oracle, field):
    cells = len(graph)
    indices = np.arange(4 * cells).reshape(cells, 4)[:, :3].ravel()
    neural, nj, npart = field.evaluate(state[indices], theta[:3], drive)
    output, jacobian, parameters = np.zeros(4*cells), np.zeros((4*cells, 4*cells)), np.zeros((4*cells, 4))
    output[indices] = neural
    jacobian[np.ix_(indices, indices)] = nj
    parameters[indices, :3] = npart
    responses = [oracle.response(number(z), number(theta[2]), number(n)) for z, n in zip(state[2::4], noise, strict=True)]
    values = {name: np.array([float(response[name]) for response in responses])
              for name in ("received", "received_z", "received_e", "received_noise")}
    gain, eta, _, ratio = theta
    received, dz, de, dn = [values[name] for name in ("received", "received_z", "received_e", "received_noise")]
    difference = received - state[3::4]
    decoded = (ratio * received + (1-ratio) * state[3::4]) / 2
    output[0::4] += gain * (graph @ decoded)
    output[3::4] = eta * ratio * difference
    noise_jacobian = np.zeros((4*cells, cells))
    for target in range(cells):
        ix, iw = 4*target, 4*target+3
        for sender in range(cells):
            jz, jw = 4*sender+2, 4*sender+3
            jacobian[ix, jz] += gain * ratio * graph[target, sender] * dz[sender] / 2
            jacobian[ix, jw] += gain * (1-ratio) * graph[target, sender] / 2
            noise_jacobian[ix, sender] = gain * ratio * graph[target, sender] * dn[sender] / 2
        parameters[ix, 0] += graph[target] @ decoded
        parameters[ix, 2] += gain * ratio * (graph[target] @ de) / 2
        parameters[ix, 3] += gain * (graph[target] @ difference) / 2
        jacobian[iw, ix+2] = eta * ratio * dz[target]
        jacobian[iw, iw] = -eta * ratio
        parameters[iw, 1] = ratio * difference[target]
        parameters[iw, 2] = eta * ratio * de[target]
        parameters[iw, 3] = eta * difference[target]
        noise_jacobian[iw, target] = eta * ratio * dn[target]
    return output, jacobian, parameters, noise_jacobian, values


def local_review(record, oracle, protocol, table):
    state, theta = np.asarray(protocol["gradient_initial_state"]).ravel(), np.asarray(protocol["gradient_theta"])
    graph, drive = np.asarray(protocol["graphs"][1]["matrix"]), np.asarray(protocol["drive"])
    noise = np.asarray(record["fixed_additive_noise"])
    candidate = SmoothNoisyFlow(graph, noise)
    field = IndependentField(table, np.zeros_like(graph), 4.)
    expected, jy, jp, jn, response = assembled_local(state, theta, noise, graph, drive, oracle, field)
    actual, actual_jy, actual_jp = candidate.local_derivatives(state, theta, drive)
    actual_jn = candidate.noise_derivative(state, theta)
    detail = candidate.wire_details(state, theta)
    metrics = {"rhs_max_error": max_error(actual, expected), "state_jacobian_max_error": max_error(actual_jy, jy),
               "parameter_scaled_jacobian_max_error": max_error(actual_jp * protocol["parameter_scales"], jp * protocol["parameter_scales"]),
               "noise_jacobian_max_error": max_error(actual_jn, jn),
               "receiver_value_max_error": max_error(detail["received"], response["received"]),
               "receiver_state_derivative_max_error": max_error(detail["received_z"], response["received_z"]),
               "receiver_amplitude_derivative_scaled_error": max_error(detail["received_e"], response["received_e"]) * .00049,
               "receiver_noise_derivative_max_error": max_error(detail["received_noise"], response["received_noise"])}
    checks = {key: value <= (protocol["budgets"]["inverse_error"] if key in ("rhs_max_error", "receiver_value_max_error")
                             else protocol["budgets"]["local_derivative"]) for key, value in metrics.items()}
    return {"branches": record["branches"], "fixed_additive_noise": noise.tolist(), "metrics": metrics,
            "checks": checks, "pass": all(checks.values()), "noise_recomputed_during_parameter_check": False}


def exact_bound_review(record):
    bounds = {key: rational(value) for key, value in record["bounds"].items()}
    corners = [ratio*z/2 + (1-ratio)*w/2 for ratio, z, w in itertools.product(
        [F(.5), F(3.)], [F(-2.), F(.6)], [F(-2.), F(.6)])]
    errors = [F(1, 100)]
    for _ in range(6):
        errors.append(errors[-1]**2 / 100)
    maximum_iterate = F(98, 100)
    value_error = errors[-1] / (1-maximum_iterate**2)
    t_derivative_error = errors[-2] / 20
    z_derivative_error = (t_derivative_error + 2*maximum_iterate*errors[-1]) / (1-maximum_iterate**2)
    checks = {"decoded_multilinear_corner_min": bounds["decoded_output_lower"] == min(corners),
              "decoded_multilinear_corner_max": bounds["decoded_output_upper"] == max(corners),
              "bounded_noise_input_budget": bounds["connected_input_absolute_upper"] == F(.05)+F(.5)*max(map(abs, corners)),
              "six_stage_t_error_recurrence": bounds["six_stage_t_error_envelope"] == errors[-1],
              "six_stage_z_value_conversion": bounds["six_stage_z_error_envelope"] == value_error,
              "six_stage_t_derivative_recurrence": bounds["six_stage_t_root_derivative_error_envelope"] == t_derivative_error,
              "six_stage_z_derivative_conversion": bounds["six_stage_z_root_derivative_error_envelope"] == z_derivative_error,
              "derivative_induction_constant": F(101, 5000)*(1+F(1,100))+F(1,50) < F(1,20),
              "final_error_below_endpoint_gap": errors[-1] < bounds["projection_inverse_t_endpoint_gap_lower"],
              "core_contains_all_finite_inverse_equilibria": bounds["finite_newton_static_margin_lower"] > F(-.12)
                    and bounds["finite_newton_static_margin_upper"] < F(.2),
              "finite_inverse_contraction_strict": 0 < bounds["finite_newton_core_contraction"] < 1,
              "nonzero_static_displacement_bound": bounds["finite_newton_static_margin_displacement_upper"] > 0}
    return {"checks": checks, "pass": all(checks.values()),
            "scope": "Independent exact corner enumeration and Newton/derivative recurrence identities. Static existence/uniqueness additionally relies on the separately reviewed H monotonicity and core self-map argument. These are exact-real truncation statements, not IEEE roundoff bounds."}


def main():
    parser = argparse.ArgumentParser()
    for name in ("result", "bounds", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    started = time.perf_counter()
    protocol_path = ROOT / "theory/smooth_receiver_protocol_v1.json"
    protocol = json.loads(protocol_path.read_text())
    result, theory = json.loads(args.result.read_text()), json.loads(args.bounds.read_text())
    if result.get("protocol_sha256") != sha(protocol_path):
        raise ValueError("official probe protocol identity mismatch")
    for path, digest in protocol["source_sha256"].items():
        if sha(ROOT/path) != digest:
            raise ValueError("frozen source mismatch: "+path)
    assert theory["sources"]["proof_sha256"] == protocol["source_sha256"]["theory/smooth_receiver_bounds.py"]
    mp.mp.dps = 90
    table_path = ROOT / "reference/liquidity_field_table_v1.json"
    oracle = HighPrecisionReceiver(json.loads(table_path.read_text()))
    scalars = []
    for record in result["scalar"]:
        scalars.append(scalar_review(record, oracle, protocol))
        print(json.dumps({"stage": "high_precision_scalar", "amplitude": record["amplitude"], "pass": scalars[-1]["pass"]}), flush=True)
    locals_reviewed = []
    for record in result["local_derivatives"]:
        locals_reviewed.append(local_review(record, oracle, protocol, table_path))
        print(json.dumps({"stage": "high_precision_local_derivative", "branches": record["branches"], "pass": locals_reviewed[-1]["pass"]}), flush=True)
    bound_review = exact_bound_review(theory)
    checks = {"all_high_precision_scalars": all(row["pass"] for row in scalars),
              "all_high_precision_local_derivatives": all(row["pass"] for row in locals_reviewed),
              "exact_bound_identities": bound_review["pass"]}
    report = {"schema": "hcsn-smooth-receiver-independent-review-v1", "audit_pass": all(checks.values()),
              "checks": checks, "official_scientific_outcome": result["status"],
              "official_theory_status": theory["status"], "mpmath_precision_digits": mp.mp.dps,
              "high_precision_scalar_review": scalars, "high_precision_local_review": locals_reviewed,
              "exact_bound_review": bound_review,
              "source_sha256": {"official_probe": sha(args.result), "official_bounds": sha(args.bounds),
                                 "protocol": sha(protocol_path), "review_script": sha(__file__),
                                 "independent_neural_field": sha(HERE / "independent_review.py")},
              "seconds_for_this_small_review": time.perf_counter()-started,
              "full_official_experiment_rerun": False, "training_executed": False,
              "scope": "High-precision ideal inverse and implicit derivatives compared with actual finite-six-stage values/derivatives; all parameter derivatives hold additive noise fixed. Exact-real tiny bounds do not establish floating-point accuracy at those tiny scales."}
    with args.output.open("x") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({key: report[key] for key in ("audit_pass", "checks", "official_scientific_outcome", "seconds_for_this_small_review")}))
    if not report["audit_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

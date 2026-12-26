"""Independent first-Euler-stage review of archived operator identification.

The estimator never imports the official three-stage fitting assembly.
Financial channels use direct Chebyshev recurrences and power Horner sums;
the receiver uses an independent piecewise projection and bisection.
Teacher weights are read only after each independent estimate is complete.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import mpmath as mp
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = Path(__file__).with_name("stage_operator_euler_review_protocol_v1.json")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def convert(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: convert(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [convert(item) for item in value]
    return value


class IndependentOracle:
    def __init__(self, table_path, bisection_steps):
        data = json.loads(Path(table_path).read_text())
        self.coefficients = np.array(data["chebyshev_coefficients"], dtype=np.float64)
        self.half, self.scale = data["liquidity_half"], data["state_scale"]
        self.bisection_steps = bisection_steps
        self.receiver_values = 0
        self.maximum_inverse_residual = 0.

    def condition(self, z, amplitude):
        tangent = np.tanh(z)
        argument = amplitude*tangent/self.half
        values = [np.ones_like(argument), argument]
        derivatives = [np.zeros_like(argument), np.ones_like(argument)]
        for index in range(2, len(self.coefficients)):
            values.append(2*argument*values[-1]-values[-2])
            derivatives.append(2*values[-2]+2*argument*derivatives[-1]-derivatives[-2])
        conditioned = np.einsum("...k,kj->...j", np.stack(values, axis=-1), self.coefficients)
        beta_ell = np.einsum("...k,k->...", np.stack(derivatives, axis=-1), self.coefficients[:, 0])/self.half
        return conditioned, beta_ell*amplitude*(1-tangent*tangent)

    def message(self, z, amplitude):
        argument = amplitude*np.tanh(z)/self.half
        before, current = np.ones_like(argument), argument
        result = self.coefficients[0, 0]+self.coefficients[1, 0]*current
        for index in range(2, len(self.coefficients)):
            following = 2*argument*current-before
            result = result+self.coefficients[index, 0]*following
            before, current = current, following
        return result/.001

    def receive(self, z, amplitude, noise):
        lower = self.message(np.asarray(-2.), amplitude)
        upper = self.message(np.asarray(.6), amplitude)
        width = .001*(upper-lower)
        noisy = self.message(z, amplitude)+noise
        projected = noisy.copy()
        below, above = noisy <= lower, noisy >= upper
        left = (noisy > lower) & (noisy < lower+width)
        right = (noisy < upper) & (noisy > upper-width)
        projected[below], projected[above] = lower+width/2, upper-width/2
        projected[left] = lower+width/2+(noisy[left]-lower)**2/(2*width)
        projected[right] = upper-width/2-(upper-noisy[right])**2/(2*width)
        if not np.all((projected > lower) & (projected < upper)):
            raise ValueError("independent projection did not shrink inside endpoints")
        low, high = np.full_like(z, -2.), np.full_like(z, .6)
        for _ in range(self.bisection_steps):
            middle = low+(high-low)/2
            smaller = self.message(middle, amplitude) < projected
            low = np.where(smaller, middle, low)
            high = np.where(smaller, high, middle)
        received = low+(high-low)/2
        self.receiver_values += int(received.size)
        self.maximum_inverse_residual = max(
            self.maximum_inverse_residual,
            float(np.max(np.abs(self.message(received, amplitude)-projected))))
        return received

    @staticmethod
    def polynomial(coefficients, argument):
        value = np.zeros_like(argument)
        for index in range(coefficients.shape[-1]-1, -1, -1):
            value = value*argument+coefficients[..., index]
        return value

    @staticmethod
    def restoring_force(x):
        left = np.clip((-.12-x)/(-.12-(-1.)), 0., 1.)
        right = np.clip((x-.2)/(.3-.2), 0., 1.)
        return 4*(left*left*(3-2*left)-right*right*(3-2*right))

    def uncoupled(self, state, eta, amplitude, drives):
        x, h, z = state[:, 0::4], state[:, 1::4], state[:, 2::4]
        c, bz = self.condition(z, amplitude)
        positive = np.maximum(x, 0.)
        call = positive**2*self.polynomial(c[..., 2:33], positive/self.scale)
        risk_positive = 1-c[..., 1]*(1+x)+x*x*self.polynomial(c[..., 33:64], positive/self.scale)
        risk = np.where(x > 0, risk_positive, 1-c[..., 1]*np.exp(x))
        k = 1+.25*call/(1+call)
        dz = eta*(2*x-z)
        dx = -k*(x-.05)-1.62*risk+h+drives-bz*dz+self.restoring_force(x)
        dh = .03*(1.62*risk-h)
        return dx, dh, dz

    def rhs(self, state, eta, ratio, weights, amplitude, noise, drives):
        dx, dh, dz = self.uncoupled(state, eta, amplitude, drives)
        r = self.receive(state[:, 2::4], amplitude, noise)
        decoded = (ratio*r+(1-ratio)*state[:, 3::4])/2
        result = np.empty_like(state)
        result[:, 0::4] = dx+decoded@weights.T
        result[:, 1::4] = dh
        result[:, 2::4] = dz
        result[:, 3::4] = eta*ratio*(r-state[:, 3::4])
        return result


def estimate_first_stage(stages, drives, amplitude, noise, dt, oracle):
    first, euler = stages[:, 0], stages[:, 1]
    observed_derivative = (euler-first)/dt
    qz = 2*first[:, 0::4]-first[:, 2::4]
    qw = oracle.receive(first[:, 2::4], amplitude, noise)-first[:, 3::4]
    eta = float(np.vdot(qz, observed_derivative[:, 2::4])/np.vdot(qz, qz))
    alpha = float(np.vdot(qw, observed_derivative[:, 3::4])/np.vdot(qw, qw))
    ratio = alpha/eta
    received = qw+first[:, 3::4]
    design = (ratio*received+(1-ratio)*first[:, 3::4])/2
    uncoupled, dh, _ = oracle.uncoupled(first, eta, amplitude, drives)
    target = observed_derivative[:, 0::4]-uncoupled
    coefficients, _, rank, singular = np.linalg.lstsq(design, target, rcond=None)
    weights = coefficients.T
    return {"eta": eta, "alpha": alpha, "ratio": ratio, "weights": weights,
            "design_rank": int(rank), "design_singular_values": singular,
            "design_condition_2": float(singular[0]/singular[-1]),
            "coupling_residual_max": float(np.max(np.abs(design@coefficients-target))),
            "z_residual_max": float(np.max(np.abs(eta*qz-observed_derivative[:, 2::4]))),
            "w_residual_max": float(np.max(np.abs(alpha*qw-observed_derivative[:, 3::4]))),
            "h_equation_residual_max": float(np.max(np.abs(dh-observed_derivative[:, 1::4]))),
            "block_design_rank_for_all_weights": int(rank*design.shape[1]),
            "uses_first_euler_increment_only": True, "uses_three_stage_weighted_fit": False}


def independent_replay(stages, following, drives, amplitude, noise, dt, estimate, oracle):
    state = stages[:, 0]
    args = (estimate["eta"], estimate["ratio"], estimate["weights"], amplitude, noise, drives)
    first = state+dt*oracle.rhs(state, *args)
    # Independent algebraic spelling of the actual SSPRK3 convex combinations.
    second = .75*state+.25*(first+dt*oracle.rhs(first, *args))
    result = state/3+(2/3)*(second+dt*oracle.rhs(second, *args))
    return {"first_rhs_state_error": float(np.max(np.abs(first-stages[:, 1]))),
            "third_rhs_state_error": float(np.max(np.abs(second-stages[:, 2]))),
            "following_state_error": float(np.max(np.abs(result-following)))}


def high_precision_receiver(z, amplitude, noise, oracle, precision):
    def exact(value):
        numerator, denominator = float(value).as_integer_ratio()
        return mp.mpf(numerator)/denominator
    with mp.workdps(precision):
        coefficients = [exact(value) for value in oracle.coefficients[:, 0]]
        e, half, scale = exact(amplitude), exact(oracle.half), exact(.001)
        def boundary(value):
            argument = e*mp.tanh(value)/half
            previous, current = mp.mpf(1), argument
            total = coefficients[0]+coefficients[1]*current
            for index in range(2, len(coefficients)):
                following = 2*argument*current-previous
                total += coefficients[index]*following
                previous, current = current, following
            return total/scale
        low, high = exact(-2.), exact(.6)
        lower, upper = boundary(low), boundary(high)
        width = scale*(upper-lower)
        value = boundary(exact(z))+exact(noise)
        if value <= lower:
            projected = lower+width/2
        elif value < lower+width:
            projected = lower+width/2+(value-lower)**2/(2*width)
        elif value <= upper-width:
            projected = value
        elif value < upper:
            projected = upper-width/2-(upper-value)**2/(2*width)
        else:
            projected = upper-width/2
        for _ in range(180):
            middle = (low+high)/2
            if boundary(middle) < projected:
                low = middle
            else:
                high = middle
        return float((low+high)/2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh independent review output required")
    began = time.perf_counter()
    protocol = json.loads(PROTOCOL.read_text())
    for name, expected in protocol["review_sources"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("frozen review source changed: "+name)
    completed = json.loads((args.input_dir/"payload_completed.json").read_text())
    manifest = json.loads((args.input_dir/"payload_manifest.json").read_text())
    for name, expected in manifest["files_sha256"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("payload source identity mismatch: "+name)
    verified = {}
    for name, identity in completed["outputs"].items():
        local_name = name.removeprefix("results/")
        path = args.input_dir/local_name
        if not path.is_file():
            if local_name.endswith(".zip"):
                continue
            raise FileNotFoundError(path)
        actual = sha(path)
        if actual != identity["sha256"] or path.stat().st_size != identity["bytes"]:
            raise ValueError("payload result identity mismatch: "+name)
        verified[local_name] = actual
    summary = json.loads((args.input_dir/"summary.json").read_text())
    if summary["protocol_sha256"] != protocol["official_protocol_sha256"]:
        raise ValueError("official protocol identity mismatch")
    for name, expected in summary["outputs_sha256"].items():
        if sha(args.input_dir/name) != expected:
            raise ValueError("summary output identity mismatch: "+name)
    official_protocol = json.loads((ROOT/"learning/stage_operator_protocol_v1.json").read_text())
    sys.path.insert(0, str(ROOT))
    from smooth_receiver import SmoothNoisyFlow
    results, full_matrices = [], []
    for case in official_protocol["cases"]:
        case_result = json.loads((args.input_dir/(case["id"]+".json")).read_text())
        artifact = args.input_dir/case_result["artifact"]["path"]
        if sha(artifact) != case_result["artifact"]["sha256"]:
            raise ValueError("case artifact hash mismatch")
        with np.load(artifact, allow_pickle=False) as saved:
            stages, following, drives, noise = [saved[key] for key in ("stages", "following", "drives", "noise")]
            if not all(np.isfinite(value).all() for value in (stages, following, drives, noise)):
                raise ValueError("nonfinite original observation")
            oracle = IndependentOracle(ROOT/"reference/liquidity_field_table_v1.json", protocol["bisection_steps"])
            estimated = estimate_first_stage(stages, drives, case["amplitude"], noise, official_protocol["dt"], oracle)
            # Teacher matrix is first accessed here, after independent fitting.
            teacher_weights = saved["teacher_weights"]
            official_weights = saved["identified_weights"]
            matrix_error = float(np.max(np.abs(estimated["weights"]-teacher_weights)))
            replay = independent_replay(stages, following, drives, case["amplitude"], noise,
                                        official_protocol["dt"], estimated, oracle)
            actual = SmoothNoisyFlow(2*estimated["weights"], noise)
            theta = np.array([.5, estimated["eta"], case["amplitude"], estimated["ratio"]])
            predicted, _, _, actual_stages = actual.step(stages[:, 0], theta, official_protocol["dt"], drive=drives)
            actual_replay_error = max(float(np.max(np.abs(predicted-following))),
                                      float(np.max(np.abs(np.stack([actual_stages[j] for j in (0, 1, 3)], axis=1)-stages))))
            independent_r = oracle.receive(stages[:, 0, 2::4], case["amplitude"], noise)
            actual_r = actual.wire_details(stages[:, 0], theta)["received"]
            high_precision = []
            for row, cell in [(0, 0), (0, case["cells"]-1), (len(stages)-1, 0), (len(stages)-1, case["cells"]-1)]:
                answer = high_precision_receiver(stages[row, 0, 4*cell+2], case["amplitude"],
                                                 noise[cell], oracle, protocol["mpmath_digits"])
                high_precision.append({"row": row, "cell": cell, "reference": answer,
                                       "bisection_absolute_error": abs(float(independent_r[row, cell])-answer),
                                       "actual_N6_absolute_error": abs(float(actual_r[row, cell])-answer)})
            target = saved["heldout_target_checkpoints"]
            predicted_saved = saved["heldout_identified_checkpoints"]
            baseline = saved["heldout_baseline_checkpoints"]
            observed_metrics = {
                "maximum_weight_absolute_error": float(np.max(np.abs(official_weights-teacher_weights))),
                "weight_relative_frobenius_error": float(np.linalg.norm(official_weights-teacher_weights)/np.linalg.norm(teacher_weights)),
                "heldout_checkpoint_maximum_error": float(np.max(np.abs(predicted_saved-target))),
                "heldout_checkpoint_rmse": float(np.sqrt(np.mean((predicted_saved-target)**2))),
                "baseline_heldout_checkpoint_rmse": float(np.sqrt(np.mean((baseline-target)**2)))}
            metric_disagreement = max(abs(value-case_result["metrics"][name]) for name, value in observed_metrics.items())
            matrix_details = {
                "shape": list(teacher_weights.shape), "nonzero_entries": int(np.count_nonzero(teacher_weights)),
                "distinct_entries": int(np.unique(teacher_weights).size), "matrix_rank": int(np.linalg.matrix_rank(teacher_weights)),
                "positive_entries": int(np.sum(teacher_weights > 0)), "negative_entries": int(np.sum(teacher_weights < 0)),
                "maximum_row_absolute_sum": float(np.max(np.sum(np.abs(teacher_weights), axis=1))),
                "minimum_invariant_budget_slack": float(np.min(.5-np.sum(np.abs(teacher_weights), axis=1))),
                "unconstrained_linear_coefficient_count": int(case["cells"]**2),
                "full_vectorized_design_rank": estimated["block_design_rank_for_all_weights"]}
            if case["cells"] == 16:
                full_matrices.append(teacher_weights.copy())
        metrics = {
            "first_stage_eta_absolute_error": abs(estimated["eta"]-case["eta"]),
            "first_stage_ratio_absolute_error": abs(estimated["ratio"]-case["ratio"]),
            "first_stage_weight_maximum_error": matrix_error,
            "independent_all_stage_replay_error": max(replay.values()),
            "actual_N6_all_stage_replay_error": actual_replay_error,
            "independent_bisection_vs_actual_N6_error": float(np.max(np.abs(independent_r-actual_r))),
            "high_precision_receiver_error": max(max(row["bisection_absolute_error"], row["actual_N6_absolute_error"]) for row in high_precision),
            "stored_metric_recomputation_error": metric_disagreement,
            "official_stage_replay_error": case_result["fitted"]["diagnostics"]["all_stage_replay_maximum_error"]}
        checks = {name: value <= protocol["maximum_errors"][name] for name, value in metrics.items()}
        checks["full_design_rank"] = estimated["design_rank"] == case["cells"]
        checks["all_matrix_coefficients_identified"] = estimated["block_design_rank_for_all_weights"] == case["cells"]**2
        checks["all_teacher_coefficients_nonzero_and_distinct"] = matrix_details["nonzero_entries"] == matrix_details["distinct_entries"] == case["cells"]**2
        checks["matrix_inside_budget_interior"] = matrix_details["minimum_invariant_budget_slack"] > 0
        checks["saved_json_weights_match_saved_array"] = np.array_equal(
            official_weights, np.array(case_result["fitted"]["physical_weights"]))
        checks["official_case_pass"] = case_result["status"] == "pass" and all(case_result["gates"].values())
        results.append({"case": case["id"], "estimate": estimated, "metrics": metrics, "checks": checks,
                        "independent_replay": replay, "high_precision_receivers": high_precision,
                        "matrix_details": matrix_details, "saved_metrics_recomputed": observed_metrics,
                        "independent_inverse_values": oracle.receiver_values,
                        "maximum_independent_inverse_residual": oracle.maximum_inverse_residual,
                        "observation_shape": list(stages.shape), "teacher_weight_read_after_fit": True})
    between = None
    if len(full_matrices) == 2:
        left, right = full_matrices
        scale = float(np.vdot(left, right)/np.vdot(left, left))
        between = {"entries_changed": int(np.count_nonzero(left != right)),
                   "best_scalar_multiple": scale,
                   "relative_distance_from_scalar_multiple": float(np.linalg.norm(right-scale*left)/np.linalg.norm(right)),
                   "two_distinct_full_matrices": bool(np.count_nonzero(left != right) == 256)}
    passed = bool(summary["all_pass"] and all(all(row["checks"].values()) for row in results)
                  and between is not None and between["two_distinct_full_matrices"])
    result = {"schema": "hcsn-stage-operator-independent-first-euler-review-v1",
              "protocol_sha256": sha(PROTOCOL), "review_source_sha256": sha(__file__),
              "verified_original_artifacts": verified, "cases": results,
              "between_16_cell_matrices": between, "all_pass": passed,
              "wallclock_seconds": time.perf_counter()-began,
              "teacher_training_repeated": False, "heldout_trajectory_reintegrated": False,
              "scope": "Independent first-Euler-stage parameter recovery from privileged full internal observations; independent financial polynomial evaluation and C1 projection/bisection; one-step replay only. No task-training or speed-comparison claim."}
    with args.output.open("x") as handle:
        json.dump(convert(result), handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(convert({"all_pass": passed, "cases": [{"case": row["case"], "metrics": row["metrics"],
                                                           "matrix": row["matrix_details"]} for row in results],
                             "between_16_cell_matrices": between, "wallclock_seconds": result["wallclock_seconds"]}), indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

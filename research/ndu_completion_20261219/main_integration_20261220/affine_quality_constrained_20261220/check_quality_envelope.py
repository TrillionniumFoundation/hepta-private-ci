"""One exact moving-quality-constraint example; no model, network or native work."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import time

SOURCE_FILES = (
    "../AFFINE_QUALITY_CONSTRAINED_TRAINING_ZH.md",
    "PLAN.json",
    "check_quality_envelope.py",
    "REVIEWED_SOURCES.json",
)


def need(condition, message):
    if not condition:
        raise AssertionError(message)


def primitive_values(theta, model):
    need(F(0) < theta < F(1), "fixed Bernoulli parameter domain")
    qa = theta * F(1) + (1 - theta) * F(0)
    qb = F(1)
    return qa, qb, qa - F(model["action_a"]["begin_fee"]), qb - F(model["action_b"]["begin_fee"])


def at_weight(theta, weight_a, model):
    qa, qb, ja, jb = primitive_values(theta, model)
    return {
        "weight_a": weight_a,
        "quality": weight_a * qa + (1 - weight_a) * qb,
        "value": weight_a * ja + (1 - weight_a) * jb,
    }


def vertex_oracle(theta, model):
    """Enumerate endpoints/intersection of the original feasible interval."""
    qa, qb, _, _ = primitive_values(theta, model)
    floor = F(model["external_expected_quality_floor"])
    candidates = {F(0), F(1)}
    if qa != qb:
        candidates.add((floor - qb) / (qa - qb))
    vertices = []
    for weight in sorted(candidates):
        item = at_weight(theta, weight, model)
        if 0 <= weight <= 1 and item["quality"] >= floor:
            vertices.append(item)
    need(bool(vertices), "nonempty feasible interval")
    value = max(item["value"] for item in vertices)
    return {
        "theta": theta,
        "vertices": vertices,
        "value": value,
        "optimal_weights_a": [item["weight_a"] for item in vertices if item["value"] == value],
    }


def solve2(matrix, rhs):
    (a, b), (c, d) = matrix
    determinant = a * d - b * c
    need(determinant != 0, "nonsingular basis")
    return ((d * rhs[0] - b * rhs[1]) / determinant,
            (-c * rhs[0] + a * rhs[1]) / determinant)


def regular_basis(theta, model):
    """Solve primal, dual and differentiated basis equations independently."""
    qa, qb, ja, jb = primitive_values(theta, model)
    floor = F(model["external_expected_quality_floor"])
    matrix = ((F(1), F(1)), (qa, qb))
    weights = solve2(matrix, (F(1), floor))
    nu, y_quality = solve2(((F(1), qa), (F(1), qb)), (ja, jb))
    multiplier = -y_quality
    slack_reduced_cost = y_quality
    need(all(w > 0 for w in weights), "strictly positive basic variables")
    need(slack_reduced_cost < 0 and multiplier > 0, "strict reduced-cost condition")
    need(weights[0] + weights[1] == 1, "simplex equality")
    need(qa * weights[0] + qb * weights[1] == floor, "active quality equality")
    primal = ja * weights[0] + jb * weights[1]
    dual = nu - multiplier * floor
    need(primal == dual, "exact zero primal-dual gap")

    # A' w = (0,w_A); begin fees and the external floor are fixed.
    dweights = solve2(matrix, (F(0), -weights[0]))
    need(sum(dweights) == 0, "differentiated simplex equality")
    need(weights[0] + qa * dweights[0] + qb * dweights[1] == 0,
         "differentiated active quality equality")
    derivative = weights[0] + ja * dweights[0] + jb * dweights[1]
    direct = weights[0]
    correction = multiplier * weights[0]
    need(derivative == direct + correction, "moving-constraint envelope term")
    oracle = vertex_oracle(theta, model)
    need(oracle["value"] == primal and oracle["optimal_weights_a"] == [weights[0]],
         "basis matches independent vertex optimum")
    return {
        "theta": theta, "weight_a": weights[0], "weight_b": weights[1],
        "quality": floor, "value": primal, "dual_value": dual,
        "lambda": multiplier, "nu": nu, "slack_reduced_cost": slack_reduced_cost,
        "weight_a_derivative": dweights[0],
        "basis_derivative": derivative, "frozen_mix_derivative": direct,
        "constraint_correction": correction, "oracle": oracle,
    }


def check(plan):
    model, config = plan["model"], plan["checks"]
    need(model["horizon_decisions"] == 1 and F(model["time_discount"]) == 0,
         "this checker covers one undiscounted terminal decision")
    need(F(model["action_a"]["begin_fee"]) == 0
         and F(model["action_b"]["begin_fee"]) == F(3, 4),
         "fixed nonnegative beginning fees")
    need(F(model["external_expected_quality_floor"]) == F(3, 4),
         "fixed external quality rule")
    need(F(model["completion_fee"]) == 0 and F(model["completion_duration"]) == 0,
         "explicit synthetic completion assumption")
    need(F(model["hard_fee_budget"]) >= F(3, 4), "both synthetic actions remain feasible")
    regular = [regular_basis(F(point), model) for point in config["regular_theta_points"]]
    need(len(regular) == 3, "all three preregistered regular points")
    for item in regular:
        theta = item["theta"]
        need(item["value"] == F(3, 16) / (1 - theta), "proved regular value formula")
        need(item["basis_derivative"] == F(3, 16) / (1 - theta) ** 2,
             "proved regular derivative formula")

    center_theta, epsilon = F(config["center"]), F(config["epsilon"])
    need(epsilon > 0, "positive fixed secant spacing")
    center = next(item for item in regular if item["theta"] == center_theta)
    expected = config["expected_center"]
    for key in ("weight_a", "value", "lambda", "basis_derivative",
                "frozen_mix_derivative", "constraint_correction"):
        need(center[key] == F(expected[key]), "center " + key)
    need(center["basis_derivative"] != center["frozen_mix_derivative"],
         "freezing only the objective misses a nonzero correction")
    left = vertex_oracle(center_theta - epsilon, model)
    right = vertex_oracle(center_theta + epsilon, model)
    left_secant = (center["value"] - left["value"]) / epsilon
    right_secant = (right["value"] - center["value"]) / epsilon
    need(left_secant == F(expected["left_secant"]), "center exact left secant")
    need(right_secant == F(expected["right_secant"]), "center exact right secant")
    need(left_secant == F(3, 16) / ((1 - center_theta) * (1 - center_theta + epsilon)),
         "left finite difference identity")
    need(right_secant == F(3, 16) / ((1 - center_theta - epsilon) * (1 - center_theta)),
         "right finite difference identity")
    frozen_left = at_weight(center_theta - epsilon, center["weight_a"], model)
    need(frozen_left["quality"] == F(expected["frozen_mix_quality_after_left_step"]),
         "exact quality after retaining the old mixture")
    need(frozen_left["value"] == F(expected["frozen_mix_value_after_left_step"]),
         "exact infeasible frozen-branch value")
    need(frozen_left["quality"] < F(model["external_expected_quality_floor"]),
         "old mixture violates the moving quality constraint")
    need(frozen_left["value"] > left["value"],
         "infeasible old branch cannot be used as a lower envelope bound")

    kink_theta, expected_kink = F(config["kink"]), config["expected_kink"]
    kink = vertex_oracle(kink_theta, model)
    need(kink["optimal_weights_a"] == [F(expected_kink["weight_a"])],
         "unique primal optimum at the kink")
    need(kink["value"] == F(expected_kink["value"]), "kink value")
    kink_left = vertex_oracle(kink_theta - epsilon, model)
    kink_right = vertex_oracle(kink_theta + epsilon, model)
    need(kink_left["value"] == F(expected_kink["left_neighbor_value"]), "kink left value")
    need(kink_right["value"] == F(expected_kink["right_neighbor_value"]), "kink right value")
    kink_left_secant = (kink["value"] - kink_left["value"]) / epsilon
    kink_right_secant = (kink_right["value"] - kink["value"]) / epsilon
    need(kink_left_secant == F(expected_kink["left_secant"]), "kink exact left secant")
    need(kink_right_secant == F(expected_kink["right_secant"]), "kink exact right secant")
    need(kink_left_secant * (1 + 4 * epsilon) == 3, "left branch secant identity")
    analytic_left = F(3, 16) / (1 - kink_theta) ** 2
    analytic_right = F(1)
    need(analytic_left == F(expected_kink["analytic_left_derivative"])
         and analytic_right == F(expected_kink["analytic_right_derivative"])
         and analytic_left != analytic_right, "distinct proved analytic one-sided derivatives")
    qa, qb, ja, jb = primitive_values(kink_theta, model)
    dual_samples = []
    for raw in config["kink_dual_certificate_samples"]:
        multiplier = F(raw)
        nu = F(3, 4) * (1 + multiplier)
        need(multiplier >= 0 and nu >= ja + multiplier * qa
             and nu >= jb + multiplier * qb, "feasible sampled kink dual certificate")
        dual_value = nu - multiplier * F(model["external_expected_quality_floor"])
        need(dual_value == kink["value"], "sampled kink dual reaches exact optimum")
        dual_samples.append({"lambda": multiplier, "nu": nu, "value": dual_value,
                             "lagrangian_parameter_partial": 1 + multiplier})
    need([item["lagrangian_parameter_partial"] for item in dual_samples]
         == [F(value) for value in expected_kink["candidate_lagrangian_partials"]],
         "different exact duals yield different partials, not one ordinary gradient")
    return {
        "status": "PASS", "arithmetic": "fractions.Fraction exact rational",
        "regular_points": regular,
        "center": {"theta": center_theta, "basis_derivative": center["basis_derivative"],
                   "frozen_mix_derivative": center["frozen_mix_derivative"],
                   "constraint_correction": center["constraint_correction"],
                   "epsilon": epsilon, "left_secant": left_secant, "right_secant": right_secant,
                   "frozen_mix_left": frozen_left, "true_left": left},
        "kink": {"oracle": kink, "left": kink_left, "right": kink_right,
                 "epsilon": epsilon, "left_secant": kink_left_secant,
                 "right_secant": kink_right_secant,
                 "proved_branch_left_derivative": analytic_left,
                 "proved_branch_right_derivative": analytic_right,
                 "dual_certificate_samples": dual_samples,
                 "ordinary_derivative_exists": False},
        "derivative_scope": "exact differentiation of the proved branch/basis formula; secants are finite exact identities",
        "no_model_calls_or_network_operations_by_checker": True,
        "no_native_commands_or_scientific_dataset_access": True,
        "limits": plan["limits"],
    }


def identity(path, label):
    raw = path.read_bytes()
    return {"path": label, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def serializable(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    need(not args.output.exists(), "refuse to overwrite an earlier execution result")
    need(args.output.parent.is_dir(), "output directory must already exist")
    base = Path(__file__).resolve().parent
    started = datetime.now(timezone.utc).isoformat()
    wall, cpu = time.perf_counter(), time.process_time()
    before = [identity(base / name, name) for name in SOURCE_FILES]
    plan = json.loads((base / "PLAN.json").read_text(encoding="utf-8"))
    need(plan["execution"]["source_files"] == list(SOURCE_FILES), "exact input-source set")
    result = check(plan)
    after = [identity(base / name, name) for name in SOURCE_FILES]
    need(before == after, "frozen input-source identities unchanged")
    result.update({
        "execution_started_utc": started,
        "execution_finished_utc": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": time.perf_counter() - wall,
        "cpu_seconds": time.process_time() - cpu,
        "timing_scope": "source identities, plan decode, exact arithmetic and final identity checks; excludes startup and result write",
        "source_files": before,
        "review_base_commit": plan["review_base_commit"],
        "review_base_is_not_execution_source_commit": True,
        "source_files_changed": [],
    })
    raw = (json.dumps(serializable(result), indent=2, sort_keys=True) + "\n").encode("utf-8")
    with args.output.open("xb") as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    print(json.dumps({
        "status": result["status"],
        "result": identity(args.output, args.output.name),
        "wall_seconds": result["wall_seconds"],
        "cpu_seconds": result["cpu_seconds"],
    }, sort_keys=True))


if __name__ == "__main__":
    main()

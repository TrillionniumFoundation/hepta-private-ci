"""One predeclared complete mathematical qualification, without neural execution."""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np

from certified_intervals import Interval, exp_scalar, log_interval
from fixtures import (
    binary,
    chance_order,
    deterministic_policies,
    enumerate_paths,
    fixed_cases,
    four_state,
)
from history_model import FiniteModel, require
from kernel_bounds import KernelBounds, square_root_bounds
from solve_history_law import backward_bound, certify, propose


SCHEMA = "hepta.general-history-law.qualification.v1"


def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, value):
    with path.open("x") as handle:
        handle.write(
            json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n"
        )


def inventory(root, exclude=()):
    result = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "Unexpected evidence link")
        if path.is_file() and path.relative_to(root).as_posix() not in exclude:
            result[path.relative_to(root).as_posix()] = pin(path)
    return result


def no_torch():
    require(
        not any(name == "torch" or name.startswith("torch.") for name in sys.modules),
        "Torch is outside the pure mathematical qualification",
    )


def source_gate(expected):
    root = Path(__file__).resolve().parent
    manifest_path = root / "SOURCE_MANIFEST.json"
    require(pin(manifest_path)["sha256"] == expected, "Frozen source manifest changed")
    declaration = json.loads(manifest_path.read_bytes())
    actual = inventory(root, ("SOURCE_MANIFEST.json",))
    require(
        declaration["schema"] == SCHEMA + ".source" and declaration["files"] == actual,
        "Frozen complete source inventory changed",
    )
    return actual


def interval(value):
    return Interval(F(value["lower"]), F(value["upper"]))


def independent_path_review(model, table):
    policy = model.decode_integer_policy(table)
    terminal, cost, occupancy, _ = model.exact_flow(policy)
    direct_terminal, direct_cost, paths = enumerate_paths(model, policy)
    require(
        (terminal, cost) == (direct_terminal, direct_cost),
        "Independent complete path expansion differs",
    )
    require(sum(row["probability"] for row in paths) == 1, "Full path mass is not one")
    return {
        "all_potential_paths": len(paths),
        "zero_mass_paths": sum(row["probability"] == 0 for row in paths),
        "maximum_path_cost": str(max(row["cost"] for row in paths)),
        "all_nodes": len(model.nodes),
        "zero_occupancy_node_keys": [
            key for key, mass in occupancy.items() if not mass
        ],
        "exact_terminal_weights": [str(value) for value in terminal],
        "exact_expected_cost": str(cost),
        "paths": [
            {
                "events": row["events"],
                "terminal": row["terminal"],
                "probability": str(row["probability"]),
                "cost": str(row["cost"]),
            }
            for row in paths
        ],
    }


def independent_oracle_review(model, kernel, certificate):
    features = [[F(v) for v in row] for row in kernel.contract["vectors"]]
    weights = [F(value) for value in certificate["exact_terminal_weights"]]
    difference = [
        sum(w * row[j] for w, row in zip(weights, features[:-1])) - features[-1][j]
        for j in range(len(features[0]))
    ]
    terminal_reward = [
        2 * sum(a * b for a, b in zip(difference, row)) for row in features[:-1]
    ]
    rows = []
    for index, policy in enumerate(deterministic_policies(model)):
        weights, cost, _ = enumerate_paths(model, policy)
        value = (
            sum(a * b for a, b in zip(weights, terminal_reward))
            + model.cost_coefficient * cost
        )
        rows.append(
            {
                "index": index,
                "choices": [policy[node.key].index(F(1)) for node in model.nodes],
                "terminal_weights": [str(v) for v in weights],
                "cost": str(cost),
                "linear_value": str(value),
            }
        )
    best = min(F(row["linear_value"]) for row in rows)
    require(
        interval(certificate["unregularized_linear_oracle"]).contains(best),
        "Interval linear DP misses the complete deterministic policy minimum",
    )
    return {
        "complete_deterministic_policy_count": len(rows),
        "exact_minimum": str(best),
        "minimizers": [row["index"] for row in rows if F(row["linear_value"]) == best],
        "rows": rows,
    }


def anchor(name, model_value, gram_value, table, coefficient, output):
    root = output / "anchors" / name
    root.mkdir(parents=True)
    model, kernel = FiniteModel(model_value), KernelBounds(gram_value)
    result = certify(model, kernel, table, coefficient)
    write(root / "MODEL.json", model_value)
    write(root / "GRAM.json", gram_value)
    write(root / "POLICY.json", table)
    write(root / "COEFFICIENTS.json", [str(value) for value in coefficient])
    write(root / "CERTIFICATE.json", result)
    return model, kernel, result, root


def run_anchors(output, candidates):
    rows = []
    model_value, gram_value = binary()
    model = FiniteModel(model_value)
    table = model.quantize({"root": (0.5, 0.5)})
    _, _, result, root = anchor(
        "zero_residual_not_optimal",
        model_value,
        gram_value,
        table,
        (F(-1, 4), F(1, 4), F(0)),
        output,
    )
    require(
        interval(result["squared_feature_residual"]).hi == 0
        and F(result["regularized_global_gap_upper"]) > F(1, 100),
        "The fixed nonoptimal zero-residual counterexample disappeared",
    )
    check = {
        "feature_residual_exactly_zero": True,
        "regularized_gap_strictly_above_1_100": True,
    }
    write(root / "EXPECTATION_CHECK.json", check)
    rows.append({"name": root.name, **check})

    model_value, gram_value = chance_order()
    model = FiniteModel(model_value)
    table = model.quantize(
        {
            node.key: tuple(float(a.reference) for a in node.actions)
            for node in model.nodes
        }
    )
    _, _, result, root = anchor(
        "chance_expectation_before_action_softmin",
        model_value,
        gram_value,
        table,
        (F(0), F(1), F(0), F(0)),
        output,
    )
    correct, _ = backward_bound(
        model, [Interval(0), Interval(2), Interval(1)], soft=True
    )
    wrong = -model.temperature * log_interval(
        F(1, 2) * exp_scalar(-1 / model.temperature)
        + F(1, 4) * exp_scalar(F(0))
        + F(1, 4) * exp_scalar(-2 / model.temperature)
    )
    require(
        correct.contains(1) and wrong.hi < F(1, 2),
        "Chance/action ordering witness failed",
    )
    check = {
        "correct_inner_value": correct.record(),
        "incorrect_flattened_value": wrong.record(),
        "true_exact_value": "1",
        "incorrect_flattened_upper_below_1_2": True,
    }
    write(root / "EXPECTATION_CHECK.json", check)
    rows.append({"name": root.name, "chance_order_separated": True})

    model_value, gram_value = four_state(feedback_target=True)
    model = FiniteModel(model_value)
    proposal = {
        node.key: tuple(float(action.name == "stop") for action in node.actions)
        for node in model.nodes
    }
    proposal[model.root] = (0.0, 0.0, 0.0, 1.0)
    proposal["t1-state0"] = (float(F(17, 45)), 0.0, 0.0, float(F(28, 45)))
    table = model.quantize(proposal)
    terminal, _, _, _ = model.exact_flow(model.decode_integer_policy(table))
    coefficient = tuple(terminal) + (F(-1),)
    _, _, result, root = anchor(
        "deployed_feedback_quantization",
        model_value,
        gram_value,
        table,
        coefficient,
        output,
    )
    value = interval(result["unregularized_objective"])
    gap = F(result["unregularized_global_gap_upper"])
    require(
        value.lo >= F(53, 450) - F(1, 10**12)
        and value.hi <= F(53, 450) + F(1, 10**12)
        and gap <= F(1, 10**10),
        "Deployed feedback approximation missed the fixed exact benchmark",
    )
    check = {
        "ideal_rational_policy_optimum": "53/450",
        "actual_integer_policy_value": value.record(),
        "actual_integer_policy_original_gap_upper": str(gap),
        "ideal_rational_probability_not_claimed_exactly_deployed": True,
    }
    write(root / "EXPECTATION_CHECK.json", check)
    rows.append({"name": root.name, "actual_integer_gap_upper": str(gap)})

    model_value, gram_value = binary(uncertainty=F(1, 1000))
    table, coefficient = candidates["binary_tau_1_8"]
    _, _, result, root = anchor(
        "wide_kernel_bounds_prevent_false_precision",
        model_value,
        gram_value,
        table,
        coefficient,
        output,
    )
    require(
        F(result["regularized_global_gap_upper"]) > F(1, 10**6),
        "Wide kernel uncertainty was silently removed from the certificate",
    )
    check = {
        "unchanged_exact_binary_proposal_used": True,
        "regularized_gap_upper_above_1e_6": True,
        "kernel_interval_uncertainty": "1/1000 before exact feature-bound intersection",
    }
    write(root / "EXPECTATION_CHECK.json", check)
    rows.append({"name": root.name, **check})

    model_value, gram_value = binary(target=(F(1, 2), F(1, 2)))
    model = FiniteModel(model_value)
    table = model.quantize({"root": (0.5, 0.5)})
    _, _, result, root = anchor(
        "target_constant_cancellation_and_radius",
        model_value,
        gram_value,
        table,
        (F(0), F(0), F(0)),
        output,
    )
    require(
        F(result["unregularized_global_gap_upper"]) == 0,
        "Approximate-target optimum is not exact",
    )
    target_error = square_root_bounds(Interval(F(1, 8)))
    radius = interval(result["candidate_terminal_radius"])
    regret_bound = 2 * target_error * radius
    require(
        regret_bound.lo <= F(1, 2) <= regret_bound.hi and F(1, 8) <= regret_bound.hi,
        "Candidate-radius target perturbation witness failed",
    )
    check = {
        "objective": "F0 on both true and approximate targets; no entropy-term removal is implicit",
        "approximate_target": ["1/2", "1/2"],
        "true_target": ["3/4", "1/4"],
        "approximate_target_gap_exact": "0",
        "true_original_regret_exact": "1/8",
        "target_error_squared_exact": "1/8",
        "candidate_radius_squared_exact": "1/2",
        "target_perturbation_bound": regret_bound.record(),
        "continuous_binary_simplex_optima_by_completing_square": True,
    }
    write(root / "EXPECTATION_CHECK.json", check)
    rows.append({"name": root.name, "target_constant_cancellation_checked": True})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    require(
        args.output.is_absolute()
        and args.output.resolve() != source
        and source not in args.output.resolve().parents,
        "Output must be outside the frozen source",
    )
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    completed, candidates = [], {}
    try:
        no_torch()
        before = source_gate(args.source_manifest_sha256)
        plan = json.loads((source / "PLAN.json").read_bytes())
        require(plan["schema"] == SCHEMA + ".plan", "Qualification plan changed")
        write(
            args.output / "INVOCATION.json",
            {
                "source_manifest_sha256": args.source_manifest_sha256,
                "output": str(args.output),
                "source": str(source),
            },
        )
        write(args.output / "SOURCE.json", before)
        write(args.output / "PLAN.json", plan)
        write(
            args.output / "ENVIRONMENT.json",
            {
                "python": sys.version,
                "platform": platform.platform(),
                "numpy": str(np.__version__),
                "torch_imported": False,
            },
        )
        cases = fixed_cases()
        require(
            [name for name, _, _ in cases] == plan["case_names"],
            "Fixed six-case population changed",
        )
        for name, model_value, gram_value in cases:
            root = args.output / "cases" / name
            root.mkdir(parents=True)
            model, kernel = FiniteModel(model_value), KernelBounds(gram_value)
            write(root / "MODEL.json", model_value)
            write(root / "GRAM.json", gram_value)
            table, coefficient, proposal = propose(
                model,
                kernel,
                plan["maximum_updates_per_case"],
                float(plan["proposal_residual_l1_stop"]),
            )
            write(root / "PROPOSAL.json", proposal)
            write(root / "POLICY.json", table)
            result = certify(model, kernel, table, coefficient)
            write(root / "CERTIFICATE.json", result)
            path_review = independent_path_review(model, table)
            write(root / "PATH_ENUMERATION.json", path_review)
            if name != "full_history_1111_tau_1_8":
                oracle = independent_oracle_review(model, kernel, result)
                require(
                    oracle["complete_deterministic_policy_count"]
                    == plan["deterministic_policy_counts"][name],
                    "Complete deterministic policy count changed",
                )
                write(root / "DETERMINISTIC_ORACLE.json", oracle)
            else:
                require(
                    len(model.nodes) == 1111
                    and sum(len(n.actions) > 1 for n in model.nodes) == 111
                    and path_review["all_potential_paths"] == 1111
                    and F(path_review["maximum_path_cost"]) == 185,
                    "Complete Hepta-shaped synthetic history or budget differs",
                )
            if name == "zero_chance_tau_1_8":
                require(
                    "impossible" in path_review["zero_occupancy_node_keys"],
                    "Zero chance branch was deleted",
                )
            require(
                F(result["regularized_global_gap_upper"])
                <= F(plan["regularized_gap_maximum"]),
                "Actual integer policy certificate has not met its frozen convergence gate",
            )
            candidates[name] = table, coefficient
            completed.append(
                {
                    "name": name,
                    "updates": proposal["updates"],
                    "regularized_gap_upper": result["regularized_global_gap_upper"],
                    "original_gap_upper": result["unregularized_global_gap_upper"],
                    "nodes": len(model.nodes),
                }
            )
        anchors = run_anchors(args.output, candidates)
        require(
            [row["name"] for row in anchors] == plan["anchor_names"],
            "Fixed anchor population changed",
        )
        no_torch()
        require(
            source_gate(args.source_manifest_sha256) == before,
            "Source changed during qualification",
        )
        expected = set(plan["successful_output_files"]) - {
            "RESULT.json",
            "ALL_FILES.json",
        }
        current = inventory(args.output)
        require(
            set(current) == expected
            and sum(row["bytes"] for row in current.values())
            <= plan["output_bytes_cap"],
            "Full retained output population or cap differs",
        )
        write(
            args.output / "RESULT.json",
            {
                "schema": SCHEMA + ".result",
                "status": "passed",
                "source_manifest_sha256": args.source_manifest_sha256,
                "case_results": completed,
                "anchor_results": anchors,
                "case_count": len(completed),
                "certificate_count": len(completed) + len(anchors),
                "all_source_bytes_unchanged": True,
                "dual_proposal_updates_actual": sum(
                    row["updates"] for row in completed
                ),
                "new_neural_calls": 0,
                "new_autograd_calls": 0,
                "new_model_optimizer_steps": 0,
                "new_media_calls": 0,
                "random_draws": 0,
                "scope": plan["scope"],
                "actual_neural_dynamics_or_benefit_claimed": False,
                "wall_seconds_before_receipt": time.monotonic() - started,
            },
        )
        payload = inventory(args.output)
        require(
            set(payload) == set(plan["successful_output_files"]) - {"ALL_FILES.json"},
            "Final output population changed",
        )
        write(
            args.output / "ALL_FILES.json",
            {"schema": SCHEMA + ".inventory", "files": payload},
        )
        final = inventory(args.output)
        require(
            set(final) == set(plan["successful_output_files"])
            and sum(row["bytes"] for row in final.values()) <= plan["output_bytes_cap"],
            "Whole final retained output population or cap differs",
        )
        print(str(args.output / "RESULT.json"))
    except BaseException as error:
        write(
            args.output / "FAILED.json",
            {
                "schema": SCHEMA + ".failure",
                "completed_cases": completed,
                "type": type(error).__name__,
                "message": str(error),
                "traceback": traceback.format_exc(),
                "new_neural_calls": 0,
            },
        )
        raise


if __name__ == "__main__":
    main()

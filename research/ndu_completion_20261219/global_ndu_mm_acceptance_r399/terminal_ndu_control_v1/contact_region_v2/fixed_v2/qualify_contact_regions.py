"""Small fixed comparisons for contact regions; no old solver or model is called."""
from fractions import Fraction as F
from finite_terminal_control import Terminal, Action, Branch, Problem
from contact_region_control import solve_contact_regions, CellWorkLimit
import finite_terminal_reference as ref

IDS = ("CONTACT_TWO_STAGE", "CROSS_ZERO_MEAN", "ONE_COORDINATE", "SINGLETON",
       "BETA_ZERO_CONTACT", "INTERRUPTED_SPLIT", "R_TOO_SMALL")


def check(report, name, passed):
    report["checks"].append({"id": name, "passed": type(passed) is bool and passed})
    if not report["checks"][-1]["passed"]:
        raise AssertionError(name)


def build_problem(raw):
    nodes = []
    for node in raw["nodes"]:
        if node["kind"] == "terminal":
            nodes.append(Terminal(ref.rational(node["payoff"])))
        else:
            actions = tuple(Action(a["name"], tuple((ref.rational(e["probability"]), e["child"])
                            for e in a["transitions"])) for a in node["actions"])
            nodes.append(Branch(actions))
    return Problem(tuple(nodes), *(ref.rational(raw[k]) for k in
                   ("beta", "delta", "lower", "upper", "lambda_upper")),
                   raw["policy_scope"], raw["payoff_scope"])


def sync_counts(report):
    journals = [row["journal"] for row in report["calls"]]
    for name in ("moment_calls_returned", "cell_attempts", "cell_calls_started",
                 "cell_calls_returned", "old_solve_calls"):
        report[name] = sum(j.get(name, 0) for j in journals)
    report["root_returns"] = sum("returned_isqrt" in root for j in journals for cell in j["cells"]
                                 for root in cell["arithmetic"].get("root_calls", ()))
    report["committed_splits"] = sum(s["status"] == "COMMITTED" for j in journals for s in j["splits"])



def distribution(atoms):
    mass = {}
    for probability, payoff in atoms:
        mass[payoff] = mass.get(payoff, F(0)) + probability
    return tuple(sorted(mass.items()))


def inspect_case(report, row, spec, problem):
    journal, expected = row["journal"], spec["expected"]
    label = spec["id"]
    reference = {"policies": [], "cells": []}
    row["independent_reference"] = reference
    for law in spec["policy_laws"]:
        saved = {"name": law["name"]}
        reference["policies"].append(saved)
        atoms = tuple((ref.rational(a["probability"]), ref.rational(a["payoff"])) for a in law["atoms"])
        ref.moments(atoms, saved)
    candidates = reference["policies"]
    actual_moments = {name: journal["moments"][name]["value"] for name in
                      ("mean_min", "mean_max", "second_max")}
    reference["extrema"] = {"mean_min": min(p["mean"] for p in candidates),
                            "mean_max": max(p["mean"] for p in candidates),
                            "second_max": max(p["second"] for p in candidates)}
    check(report, label + ".three_moments", actual_moments == reference["extrema"])
    for name, raw in expected["moments"].items():
        observed = actual_moments[name] if name in actual_moments else journal["domain"][name]
        check(report, label + ".moment." + name, observed == ref.rational(raw))
    check(report, label + ".original_support",
          journal["domain"]["original_support"] == (problem.lower, problem.upper))
    check(report, label + ".cell_count",
          journal["cell_calls_returned"] == expected["cells"] and
          journal["cell_attempts"] == expected["attempts"])
    check(report, label + ".committed",
          sum(s["status"] == "COMMITTED" for s in journal["splits"]) == expected["committed_splits"])
    for cell in journal["cells"]:
        if cell["status"] != "COMPLETE":
            continue
        saved = {"cell_id": cell["id"], "policies": []}
        reference["cells"].append(saved)
        center = cell["center"]
        for law in candidates:
            value_row = {"name": law["name"]}
            saved["policies"].append(value_row)
            ref.surrogate(law["mean"], law["second"], problem.beta, problem.delta,
                          center["eta"], center["lambda"], value_row)
        best = saved["policies"][0]
        for candidate in saved["policies"][1:]:
            if candidate["G"] > best["G"]:
                best = candidate
        saved["selected_policy"] = best["name"]
        check(report, label + ".cell." + str(cell["id"]) + ".M", cell["M"] == best["G"])
        if "decision_node" in expected:
            node = expected["decision_node"]
            action = problem.nodes[node].actions[cell["bellman"]["choices"][node]].name
            check(report, label + ".cell." + str(cell["id"]) + ".action", action == best["name"])
        lo, hi, rlo, rhi = cell["box"]
        h, k = (hi - lo) / 2, (rhi - rlo) / 2
        error = problem.beta * (h * h + problem.delta * k * k) / (2 * center["lambda"])
        saved["error"] = error
        raw_upper = best["G"] + error
        inherited = cell["inherited_upper"]
        saved["upper"] = raw_upper if inherited is None else min(inherited, raw_upper)
        check(report, label + ".cell." + str(cell["id"]) + ".bound",
              cell["bounds"]["error"] == error and cell["upper"] == saved["upper"])
        policy = next(p for p in candidates if p["name"] == best["name"])
        atoms, mean, second, variance = cell["law_return"]
        check(report, label + ".cell." + str(cell["id"]) + ".moments",
              (mean, second, variance) == tuple(policy[k] for k in ("mean", "second", "variance")))
        check(report, label + ".cell." + str(cell["id"]) + ".law",
              distribution((p, y) for _index, p, y in atoms) == distribution(policy["atoms"]))
        roots = cell["arithmetic"]["root_calls"]
        check(report, label + ".cell." + str(cell["id"]) + ".root_count", len(roots) == 1)
        root = roots[0]
        target = 1 + variance / problem.delta
        numerator, denominator, z = target.numerator << 128, target.denominator, root["returned_isqrt"]
        saved["root_witness"] = {"target": target, "N": numerator, "D": denominator, "k": z}
        check(report, label + ".cell." + str(cell["id"]) + ".root",
              root["radicand"] == target and root["scaled_numerator"] == numerator and
              root["denominator"] == denominator and root["integer_quotient"] == numerator // denominator and
              z * z * denominator <= numerator < (z + 1) * (z + 1) * denominator)
        root_lo = F(z, 1 << 64)
        root_hi = root_lo if z * z * denominator == numerator else F(z + 1, 1 << 64)
        saved["J_band"] = (mean + problem.beta * problem.delta * (1 - root_hi),
                           mean + problem.beta * problem.delta * (1 - root_lo))
        check(report, label + ".cell." + str(cell["id"]) + ".objective",
              cell["objective_return"] == (saved["J_band"], (root_lo, root_hi)) and
              (root["lower"], root["upper"]) == (root_lo, root_hi) and
              root["lower_square_times_denominator"] == z * z * denominator and
              root["next_square_times_denominator"] == (z + 1) * (z + 1) * denominator)
    for earlier, later in zip(journal["bound_history"], journal["bound_history"][1:]):
        check(report, label + ".monotone_bounds",
              later["upper"] <= earlier["upper"] and later["lower"] >= earlier["lower"])
    for split in journal["splits"]:
        if "split_axis" in expected:
            check(report, label + ".split_axis", split["axis"] == expected["split_axis"])
        if split["status"] == "COMMITTED":
            parent = journal["cells"][split["parent_id"]]["box"]
            left, right = (journal["cells"][index]["box"] for index in split["children"])
            if split["axis"] == "eta":
                covering = (left[0] == parent[0] and left[1] == right[0] and right[1] == parent[1] and
                            left[2:] == right[2:] == parent[2:])
            else:
                covering = (left[:2] == right[:2] == parent[:2] and left[2] == parent[2] and
                            left[3] == right[2] and right[3] == parent[3])
            check(report, label + ".complete_partition", covering)
    if expected["kind"] == "RETURN":
        result = row["result"]
        check(report, label + ".return_status",
              journal["status"] == "COMPLETE" and result["tolerance_reached"] is True and
              result["selected_global_gap_upper"] <= ref.rational(spec["tolerance"]))
        check(report, label + ".fixed_M", journal["cells"][0]["M"] == ref.rational(expected["root_M"]))
        check(report, label + ".fixed_error",
              journal["cells"][0]["bounds"]["error"] == ref.rational(expected["root_error"]))
        check(report, label + ".fixed_upper", result["global_upper"] == ref.rational(expected["global_upper"]))
        if "global_lower" in expected:
            check(report, label + ".fixed_lower", result["global_lower"] == ref.rational(expected["global_lower"]))
        if "selected_action" in expected:
            node = expected["decision_node"]
            chosen = problem.nodes[node].actions[result["selected_policy"]["choices"][node]].name
            check(report, label + ".fixed_action", chosen == expected["selected_action"])
        if spec["id"] == "CONTACT_TWO_STAGE":
            check(report, label + ".strict_one_cell_target",
                  result["selected_global_gap_upper"] < F(1, 4096))
    else:
        check(report, label + ".failed_status", journal["status"] == "FAILED" and
              journal["tolerance_reached"] is False and "returned_result" not in journal)
        check(report, label + ".retained_cover",
              tuple(journal["active_cover"]) == tuple(expected["active_cover"]))
        if spec["id"] == "INTERRUPTED_SPLIT":
            split = journal["pending_split"]
            check(report, label + ".pending_children",
                  split["children"] == expected["pending_children"] and split["status"] == "ENTERED")
            check(report, label + ".child_states",
                  journal["cells"][1]["status"] == "COMPLETE" and
                  journal["cells"][2]["status"] == "NOT_STARTED_WORK_LIMIT")
            check(report, label + ".old_parent_upper",
                  journal["last_valid_bounds"]["upper"] == ref.rational(expected["global_upper"]))
            check(report, label + ".conditional_child_upper",
                  journal["cells"][1]["upper"] == ref.rational(expected["child_upper"]) and
                  journal["cells"][1]["policy_lower"] > journal["cells"][1]["upper"])
            check(report, label + ".partial_still_wide",
                  journal["partial_bound_available"] is True and
                  journal["last_valid_bounds"]["gap"] > ref.rational(spec["tolerance"]))
        else:
            check(report, label + ".domain_refusal_prefix",
                  journal["moment_calls_returned"] == 3 and not journal["cells"] and
                  journal["last_valid_bounds"] is None and
                  journal["domain"]["requested_upper_square"] == 1 and
                  journal["domain"]["root_square_target"] == F(29, 25))


def qualify_contact_regions(inputs, report):
    if type(report) is not dict or report:
        raise ValueError("fresh contact comparison report required")
    report.update({"schema": "hepta.contact-region.fixed-report.v2", "status": "ENTERED",
                   "input": inputs, "calls": [], "checks": [], "calls_started": 0, "calls_returned": 0,
                   "expected_refusals": 0, "current_case": None, "first_error": None,
                   "secondary_errors": [], "model_calls": 0, "provider_calls": 0,
                   "h_calls": 0, "old_qualification_replays": 0})
    try:
        check(report, "input.identity", inputs["schema"] == "hepta.contact-region.fixed-comparison.v2" and
              tuple(spec["id"] for spec in inputs["cases"]) == IDS and
              inputs["objective_family"] == "global_terminal_precommitment")
        for spec in inputs["cases"]:
            row = {"id": spec["id"], "input": spec, "journal": {}, "status": "PREPARING"}
            report["calls"].append(row)
            report["current_case"] = spec["id"]
            problem = build_problem(spec["problem"])
            row["prepared_problem"] = problem
            report["calls_started"] += 1
            try:
                result = solve_contact_regions(problem,
                          contact_lambda_upper=ref.rational(spec["contact_lambda_upper"]),
                          tolerance=ref.rational(spec["tolerance"]),
                          max_cell_calls=spec["max_cell_calls"], journal=row["journal"])
            except BaseException as error:
                row["exception"] = {"type": type(error).__name__, "message": str(error)}
                row["status"] = "RAISED"
                expected = spec["expected"]
                error_type = CellWorkLimit if expected.get("type") == "CellWorkLimit" else ValueError
                if not (expected["kind"] == "REFUSAL" and type(error) is error_type and
                        str(error) == expected["message"]):
                    report["first_error"] = row["exception"]
                    raise
                row["status"] = "EXPECTED_REFUSAL"
                report["expected_refusals"] += 1
            else:
                row["result"] = result
                row["status"] = "RETURNED"
                report["calls_returned"] += 1
                check(report, spec["id"] + ".expected_return", spec["expected"]["kind"] == "RETURN")
            inspect_case(report, row, spec, problem)
            sync_counts(report)
        for name, expected in inputs["expected_counts"].items():
            check(report, "counts." + name, report[name] == expected)
    except BaseException as error:
        saved = {"type": type(error).__name__, "message": str(error)}
        if report["first_error"] is None:
            report["first_error"] = saved
        elif report["first_error"] != saved:
            report["secondary_errors"].append(saved)
        report["status"] = "FAILED"
        try:
            sync_counts(report)
        except BaseException as secondary:
            report["secondary_errors"].append({"type": type(secondary).__name__, "message": str(secondary)})
        raise
    report["current_case"] = None
    report["status"] = "PASS"
    report["checks_attempted"] = len(report["checks"])
    report["checks_passed"] = sum(int(row["passed"]) for row in report["checks"])
    return {key: report[key] for key in ("status", "calls_started", "calls_returned",
            "expected_refusals", "moment_calls_returned", "cell_calls_returned", "root_returns")}

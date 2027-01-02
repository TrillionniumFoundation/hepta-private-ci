"""Fixed seven solves with independent finite-law arithmetic; no model calls."""
from fractions import Fraction as F
from finite_terminal_control import Terminal, Action, Branch, Problem, solve
import finite_terminal_reference as ref

IDS = ("G_COARSE", "G_REFINED", "A_CONDITIONAL", "RANDOM_FEE",
       "BETA_ZERO", "EXPECTED_BUDGET", "LATE_GRID_BITS")


def check(report, label, condition):
    row = {"id": label, "passed": type(condition) is bool and condition}
    report["checks"].append(row)
    if len(report["checks"]) > 16000:
        raise ValueError("fixed check-record bound")
    if not row["passed"]:
        raise AssertionError(label)


def build_problem(raw):
    nodes = []
    for item in raw["nodes"]:
        if item["kind"] == "terminal":
            nodes.append(Terminal(ref.rational(item["payoff"])))
        elif item["kind"] == "branch":
            actions = []
            for action in item["actions"]:
                edges = tuple((ref.rational(e["probability"]), e["child"])
                              for e in action["transitions"])
                actions.append(Action(action["name"], edges))
            nodes.append(Branch(tuple(actions)))
        else:
            raise ValueError("fixed input node kind")
    return Problem(tuple(nodes), ref.rational(raw["beta"]),
                   ref.rational(raw["delta"]), ref.rational(raw["lower"]),
                   ref.rational(raw["upper"]), ref.rational(raw["lambda_upper"]),
                   raw["policy_scope"], raw["payoff_scope"])


def law_distribution(atoms):
    combined = {}
    for p, y in atoms:
        combined[y] = combined.get(y, F(0)) + p
    return tuple(sorted(combined.items()))


def refresh(report):
    completed = entered = roots = 0
    radicands = []
    for row in report["calls"]:
        journal = row["journal"]
        count = len(journal.get("grid_points", ()))
        completed += count
        active = journal.get("active_point")
        entered += count + int(type(active) is dict and active.get("lambda_index") is not None)
        for root in journal.get("root_calls", ()):
            if "returned_isqrt" in root:
                roots += 1
                radicands.append(root["radicand"])
    for row in report.get("independent_roots", ()):
        if "returned_isqrt" in row:
            radicands.append(row["radicand"])
    report.update({"completed_grid": completed, "entered_grid": entered,
                   "solver_isqrt_returned": roots,
                   "reference_isqrt_returned": report["reference_isqrt"]["returned"],
                   "total_isqrt_returned": roots + report["reference_isqrt"]["returned"],
                   "unique_radicands": tuple(sorted(set(radicands)))})


def inspect_root(report, label, row, expected):
    n = expected.numerator * (1 << 128)
    d = expected.denominator
    k = row["returned_isqrt"]
    check(report, label + ".input", row["radicand"] == expected)
    check(report, label + ".scaled", row["scaled_numerator"] == n and row["denominator"] == d)
    check(report, label + ".quotient", row["integer_quotient"] == n // d)
    check(report, label + ".floor", k * k * d <= n < (k + 1) * (k + 1) * d)
    check(report, label + ".saved_squares",
          row["lower_square_times_denominator"] == k * k * d and
          row["next_square_times_denominator"] == (k + 1) * (k + 1) * d)
    lo = F(k, 1 << 64)
    hi = lo if k * k * d == n else F(k + 1, 1 << 64)
    check(report, label + ".band", (row["lower"], row["upper"]) == (lo, hi))
    return lo, hi


def inspect_success(report, row, problem, spec):
    result, journal = row["result"], row["journal"]
    prefix = spec["id"]
    expected = spec["expected"]
    check(report, prefix + ".status",
          journal["status"] == "COMPLETE" and result["status"] == "COMPLETE_FOR_DECLARED_FINITE_TREE")
    check(report, prefix + ".retained_return", journal["returned_result"] is result)
    check(report, prefix + ".grid_count", len(result["grid_points"]) == expected["grid_points"])
    check(report, prefix + ".no_active_point", journal["active_point"] is None)
    check(report, prefix + ".scope",
          result["physical_law_admitted"] is False and result["statistical_error_admitted"] is False)
    check(report, prefix + ".arithmetic",
          0 < result["arithmetic_operations"] <= 66948 and result["maximum_fraction_bits"] <= 256)
    reference = {"moments": [], "grid": []}
    row["independent_reference"] = reference
    moment_rows = []
    laws = {}
    for law in spec["policy_laws"]:
        atoms = tuple((ref.rational(a["probability"]), ref.rational(a["payoff"]))
                      for a in law["atoms"])
        saved = {"name": law["name"], "status": "ENTERED"}
        reference["moments"].append(saved)
        ref.moments(atoms, saved)
        laws[law["name"]] = atoms
        moment_rows.append((law["name"], saved))
    best = None
    ec = spec["eta_intervals"] + 1 if problem.lower != problem.upper else 1
    lc = spec["lambda_intervals"] + 1 if problem.lambda_upper != 1 else 1
    for ordinal, point in enumerate(result["grid_points"]):
        i, j = divmod(ordinal, lc)
        eta = problem.lower + F(i, spec["eta_intervals"]) * (problem.upper - problem.lower)
        scale = 1 + F(j, spec["lambda_intervals"]) * (problem.lambda_upper - 1)
        saved = {"ordinal": ordinal, "status": "ENTERED"}
        reference["grid"].append(saved)
        reference["current_grid"] = ordinal
        name, g = ref.grid_reference(moment_rows, problem.beta, problem.delta, eta, scale, saved)
        check(report, prefix + ".grid." + str(ordinal) + ".identity",
              i < ec and (point["eta_index"], point["lambda_index"], point["eta"], point["lambda"]) ==
              (i, j, eta, scale))
        check(report, prefix + ".grid." + str(ordinal) + ".value",
              point["G"] == g and point["root_G"] == g)
        chosen = problem.nodes[spec["decision_node"]].actions[point["choices"][spec["decision_node"]]].name
        check(report, prefix + ".grid." + str(ordinal) + ".choice", chosen == name)
        constant = saved["policies"][0]["constant"]
        check(report, prefix + ".grid." + str(ordinal) + ".root_node",
              point["constant"] == constant and point["node_values"][0] + constant == g)
        check(report, prefix + ".grid." + str(ordinal) + ".completion",
              point["status"] == "COMPLETE" and point["current_node"] is None and
              point["current_action"] is None)
        if best is None or g > best["G"]:
            best = saved
    reference["current_grid"] = None
    reference["selected"] = best
    check(report, prefix + ".selected_grid",
          result["selected"] is result["grid_points"][best["ordinal"]])
    check(report, prefix + ".selected_policy", best["selected_policy"] == expected["policy"])
    selected_atoms = tuple((p, y) for _, p, y in result["selected_atoms"])
    check(report, prefix + ".selected_law",
          law_distribution(selected_atoms) == law_distribution(laws[best["selected_policy"]]))
    selected_moments = dict(moment_rows)[best["selected_policy"]]
    check(report, prefix + ".moments",
          (result["mean"], result["second"], result["variance"]) ==
          tuple(selected_moments[k] for k in ("mean", "second", "variance")))
    target = 1 + selected_moments["variance"] / problem.delta
    check(report, prefix + ".one_root", len(journal["root_calls"]) == 1)
    band = inspect_root(report, prefix + ".root", journal["root_calls"][0], target)
    objective_row = {}
    reference["objective"] = objective_row
    j_band = ref.objective_from_band(selected_moments["mean"], problem.beta, problem.delta, band, objective_row)
    check(report, prefix + ".objective", result["J_band"] == j_band and result["root_band"] == band)
    he = (problem.upper - problem.lower) / spec["eta_intervals"]
    hl = (problem.lambda_upper - 1) / spec["lambda_intervals"]
    first = problem.beta * (problem.upper - problem.lower) * he / 2
    first += problem.beta * max((problem.upper - problem.lower) ** 2, problem.delta) * hl / 4
    second = problem.beta * (he * he + problem.delta * hl * hl) / 8
    reference["bounds"] = {"first_order": first, "second_order": second,
                           "mesh": min(first, second)}
    check(report, prefix + ".mesh",
          (result["mesh_error_first_order"], result["mesh_error_second_order"], result["mesh_error"]) ==
          (first, second, min(first, second)))
    check(report, prefix + ".frozen_mesh", result["mesh_error"] == ref.rational(expected["mesh"]))
    check(report, prefix + ".global_bounds",
          result["global_upper"] == best["G"] + min(first, second) and
          result["global_lower"] == max(best["G"], j_band[0]) and
          result["selected_global_gap_upper"] == result["global_upper"] - result["global_lower"] >= 0)
    if "G" in expected:
        check(report, prefix + ".frozen_G", best["G"] == ref.rational(expected["G"]))
    check(report, prefix + ".retained_objective", journal["objective_return"] == (result["J_band"], result["root_band"]))
    reference["status"] = "COMPLETE"


def inspect_refusal(report, row, spec):
    journal, expected = row["journal"], spec["expected"]
    prefix = spec["id"]
    check(report, prefix + ".failure_status", journal["status"] == "FAILED")
    check(report, prefix + ".no_return", "returned_result" not in journal and "result" not in row)
    check(report, prefix + ".complete_prefix",
          len(journal.get("grid_points", ())) == expected["completed_grid"])
    if prefix == "EXPECTED_BUDGET":
        check(report, prefix + ".early", "grid_points" not in journal and not journal.get("root_calls"))
    else:
        point = journal["active_point"]
        a = 128 * ((1 << 126) - 1)
        expected_fraction = F(a + 1, a) + F(a, a + 1)
        row["expected_late_prefix"] = {"a": a, "fraction": expected_fraction}
        check(report, prefix + ".first_G", journal["grid_points"][0]["G"] == 0)
        check(report, prefix + ".active", (point["eta_index"], point["lambda_index"]) == (0, 1))
        check(report, prefix + ".active_lambda", point["lambda"] == F(a + 1, a))
        check(report, prefix + ".operation", journal["current_arithmetic"]["operation"] == "add")
        check(report, prefix + ".operands",
              journal["current_arithmetic"]["operands"] == (F(a + 1, a), F(a, a + 1)))
        check(report, prefix + ".raw_result",
              journal["current_arithmetic"]["returned_value"] == expected_fraction and
              journal["current_fraction"] == expected_fraction)
        check(report, prefix + ".bits", journal["maximum_fraction_bits"] == 267)
        check(report, prefix + ".no_root", not journal.get("root_calls"))


def inspect_closed_relations(inputs, report):
    calls = {row["id"]: row for row in report["calls"]}
    rows = []
    report["independent_roots"] = rows
    roots = {}
    for item in inputs["independent_roots"]:
        row = {"id": item["id"]}
        rows.append(row)
        value = ref.rational(item["radicand"])
        roots[item["id"]] = ref.independent_root(value, row, report["reference_isqrt"])
        inspect_root(report, "reference." + item["id"], row, value)
    closed = {"objectives": {}, "fixed_rho": []}
    report["closed_relations"] = closed
    beta, delta = F(1, 2), F(4)
    root_r_band = calls["G_COARSE"]["result"]["root_band"]
    objective_inputs = (("conditional_R", F(-4, 5), roots["conditional_R"]),
                        ("root_S", F(-1, 2), roots["root_S"]),
                        ("root_R", F(-2, 5), root_r_band))
    intervals = {}
    for label, mean, band in objective_inputs:
        saved = {}
        closed["objectives"][label] = saved
        intervals[label] = ref.objective_from_band(mean, beta, delta, band, saved)
    conditional = (intervals["conditional_R"][0] + 1, intervals["conditional_R"][1] + 1)
    root_delta = (intervals["root_R"][0] - intervals["root_S"][1],
                  intervals["root_R"][1] - intervals["root_S"][0])
    closed["conditional_R_minus_S"] = conditional
    closed["root_R_minus_S"] = root_delta
    check(report, "time_inconsistency.conditional", conditional[1] < F(-1, 50))
    check(report, "time_inconsistency.root", root_delta[0] > F(1, 250))
    check(report, "time_inconsistency.integer_witness", 124 > 121 and F(17) > F(361, 25))
    eta, scale = F(-2, 5), F(27, 25)
    for family, call_id in (("root", "G_COARSE"), ("conditional", "A_CONDITIONAL")):
        results = {}
        for moment in calls[call_id]["independent_reference"]["moments"]:
            row = {"family": family, "policy": moment["name"]}
            closed["fixed_rho"].append(row)
            ref.surrogate(moment["mean"], moment["second"], beta, delta, eta, scale, row)
            results[moment["name"]] = row
        difference = results["R"]["G"] - results["S"]["G"]
        closed[family + "_fixed_rho_difference"] = difference
        check(report, family + ".fixed_rho",
              difference == (F(13, 1080) if family == "root" else F(13, 540)))
    closed["expectation_budget"] = {
        "pure_costs": (F(0), F(1)), "pure_payoffs": (F(-1), F(0)),
        "budget": F(1, 2), "mixture_expected_cost": F(1, 2),
        "feasible_pure": "P0", "mixture_J_band": intervals["root_S"],
        "improvement_band": (intervals["root_S"][0] + 1, intervals["root_S"][1] + 1)}
    check(report, "expected_budget.feasible_mixture",
          F(0) <= F(1, 2) < F(1) and closed["expectation_budget"]["improvement_band"][0] > F(2, 5))
    closed["random_fee_01"] = {
        "gross": F(0), "fees": (F(0), F(1)), "probabilities": (F(1, 2), F(1, 2)),
        "true_J_band": intervals["root_S"], "incorrect_mean_fee_J": F(-1, 2),
        "optimistic_substitution_error": (F(-1, 2) - intervals["root_S"][1],
                                          F(-1, 2) - intervals["root_S"][0])}
    check(report, "random_fee.mean_substitution",
          closed["random_fee_01"]["optimistic_substitution_error"][0] > 0)
    check(report, "refinement.quarter_bound",
          calls["G_REFINED"]["result"]["mesh_error_second_order"] * 4 ==
          calls["G_COARSE"]["result"]["mesh_error_second_order"])
    check(report, "refinement.no_forced_strict_improvement",
          calls["G_REFINED"]["result"]["selected"]["G"] >= calls["G_COARSE"]["result"]["selected"]["G"])
    closed["status"] = "COMPLETE"


def qualify(inputs, report):
    if type(report) is not dict or report:
        raise ValueError("fresh qualification report required")
    report.update({"schema": "hepta.terminal-control.fixed-seven.report.v1",
                   "status": "ENTERED", "input": inputs, "calls": [], "checks": [],
                   "solve_entered": 0, "solve_returned": 0, "expected_refusals": 0,
                   "reference_isqrt": {"entered": 0, "returned": 0},
                   "current_case": None, "first_error": None, "secondary_errors": [],
                   "model_calls": 0, "provider_calls": 0, "h_calls": 0, "hia_calls": 0,
                   "old_qualification_replays": 0})
    try:
        check(report, "input.schema", inputs["schema"] == "hepta.terminal-control.fixed-seven.inputs.v1")
        check(report, "input.menu", tuple(s["id"] for s in inputs["cases"]) == IDS)
        check(report, "input.objective", inputs["objective_family"] == "global_terminal_precommitment")
        for spec in inputs["cases"]:
            row = {"id": spec["id"], "input": spec, "journal": {}, "status": "PREPARING"}
            report["calls"].append(row)
            report["current_case"] = spec["id"]
            problem = build_problem(spec["problem"])
            row["prepared_problem"] = problem
            expected = spec["expected"]
            row["status"] = "CALL_ENTERED"
            report["solve_entered"] += 1
            case_error = None
            try:
                try:
                    result = solve(problem, eta_intervals=spec["eta_intervals"],
                                   lambda_intervals=spec["lambda_intervals"], journal=row["journal"])
                except BaseException as error:
                    row["exception"] = {"type": type(error).__name__, "message": str(error)}
                    row["status"] = "RAISED"
                    matches = (expected["kind"] == "REFUSAL" and type(error) is ValueError and
                               type(error).__name__ == expected["type"] and str(error) == expected["message"])
                    if not matches:
                        report["checks"].append({"id": spec["id"] + ".expected_exception", "passed": False})
                        report["first_error"] = row["exception"]
                        raise
                    report["expected_refusals"] += 1
                    row["status"] = "EXPECTED_REFUSAL"
                    check(report, spec["id"] + ".exact_exception", matches)
                    inspect_refusal(report, row, spec)
                else:
                    row["result"] = result
                    row["status"] = "RETURNED"
                    report["solve_returned"] += 1
                    check(report, spec["id"] + ".expected_return", expected["kind"] == "RETURN")
                    inspect_success(report, row, problem, spec)
            except BaseException as error:
                case_error = error
                saved_error = {"type": type(error).__name__, "message": str(error)}
                if report["first_error"] is None:
                    report["first_error"] = saved_error
                elif report["first_error"] != saved_error:
                    report["secondary_errors"].append(saved_error)
                raise
            finally:
                try:
                    refresh(report)
                except BaseException as error:
                    saved_error = {"type": type(error).__name__, "message": str(error)}
                    if report["first_error"] is None:
                        report["first_error"] = saved_error
                    elif report["first_error"] != saved_error:
                        report["secondary_errors"].append(saved_error)
                    if case_error is None:
                        raise
        inspect_closed_relations(inputs, report)
        refresh(report)
        for name, expected in inputs["expected_counts"].items():
            actual = len(report["unique_radicands"]) if name == "unique_radicands" else report[name]
            check(report, "count." + name, actual == expected)
        check(report, "count.reference_isqrt_entered", report["reference_isqrt"]["entered"] == 2)
        check(report, "counterexample.scope_is_declared_only",
              inputs["complete_declared_model_only"] is True)
    except BaseException as error:
        report["status"] = "FAILED"
        saved_error = {"type": type(error).__name__, "message": str(error)}
        if report["first_error"] is None:
            report["first_error"] = saved_error
        elif report["first_error"] != saved_error:
            report["secondary_errors"].append(saved_error)
        raise
    report["current_case"] = None
    report["checks_attempted"] = len(report["checks"])
    report["checks_passed"] = sum(int(r["passed"]) for r in report["checks"])
    report["status"] = "PASS"
    return {key: report[key] for key in ("status", "solve_entered", "solve_returned",
            "expected_refusals", "completed_grid", "entered_grid", "total_isqrt_returned")}

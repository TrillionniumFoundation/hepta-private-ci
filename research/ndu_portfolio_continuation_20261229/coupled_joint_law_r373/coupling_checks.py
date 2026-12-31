"""Frozen checks of joint coupling and recursive STOP/cost interfaces."""
from copy import deepcopy
from fractions import Fraction as F
from coupling_math import (ZERO, ONE, need, rat, pair, risk, transport_bound,
                           interval_difference, overlaps, lifted_density,
                           divergence, marginal, enclose_sqrt)


class Checks:
    def __init__(self):
        self.rows = []
        self.failed = 0

    def require(self, name, condition):
        ok = bool(condition)
        self.rows.append({"name": name, "ok": ok})
        if not ok:
            self.failed += 1
            raise AssertionError(name)


def latent_matrix(spec):
    weights = tuple(map(rat, spec["weights"]))
    lp = tuple(tuple(map(rat, row)) for row in spec["left_success"])
    rp = tuple(tuple(map(rat, row)) for row in spec["right_success"])
    outcomes = tuple(tuple(v) for v in spec["outcomes"])
    need(weights == (F(1, 2), F(1, 2)), "fixed latent weights")
    need(outcomes == ((0, 0), (0, 1), (1, 0), (1, 1)), "fixed joint outcomes")
    matrix = [[ZERO for _ in outcomes] for _ in outcomes]
    for wh, left, right in zip(weights, lp, rp):
        need(left[0] == right[0], "common first decoder")
        second = {(0, 0): 1 - max(left[1], right[1]),
                  (0, 1): max(ZERO, right[1] - left[1]),
                  (1, 0): max(ZERO, left[1] - right[1]),
                  (1, 1): min(left[1], right[1])}
        for first in (0, 1):
            first_mass = left[0] if first else 1 - left[0]
            for (sl, sr), second_mass in second.items():
                i, j = outcomes.index((first, sl)), outcomes.index((first, sr))
                matrix[i][j] += wh * first_mass * second_mass
    return tuple(tuple(row) for row in matrix)


def check_lift(label, side, parsed, solved, checks):
    original = parsed["left" if side == 0 else "right"]
    h = lifted_density(original["p"], solved["full_feasible_q"],
                       parsed["entries"], side)
    weights = parsed["weights"]
    checks.require(label + ".density_nonnegative", all(v >= 0 for v in h))
    checks.require(label + ".density_normalized",
                   sum((p * hi for p, hi in zip(weights, h)), ZERO) == 1)
    checks.require(label + ".chi_preserved",
                   divergence(weights, h) == solved["chi_square"])
    checks.require(label + ".ball_feasible",
                   solved["chi_square"] <= parsed["beta"] ** 2 * parsed["delta"])
    original_payoff = sum((q * y for q, y in
                           zip(solved["full_feasible_q"], original["values"])), ZERO)
    joint_payoff = sum((w * hi * original["values"][entry[side]]
                       for w, hi, entry in zip(weights, h, parsed["entries"])), ZERO)
    checks.require(label + ".linear_payoff_preserved", joint_payoff == original_payoff)
    return {"density": h, "chi_square": solved["chi_square"],
            "linear_payoff": joint_payoff,
            "penalty_preserved_by_identical_argument": True}


def chosen_action(interval, stop):
    if interval[1] < stop:
        return "stop"
    if stop < interval[0]:
        return "continue"
    raise ValueError("fixed STOP comparison unresolved")


def check_pair(raw, menu, work, records, checks):
    work["current_case"] = raw["id"]
    work["pair_cases_started"] += 1
    parsed = pair(raw)
    record = {"id": raw["id"], "input": raw, "parsed": parsed, "solves": {}}
    records.append(record)
    solved = record["solves"]
    for side in ("left", "right"):
        item = parsed[side]
        solved[side] = risk(item["p"], item["values"], parsed["beta"],
                            parsed["delta"], menu, work, raw["id"] + "." + side)
    weights = parsed["weights"]
    for side_index, side in enumerate(("left", "right")):
        values = tuple(parsed[side]["values"][entry[side_index]]
                       for entry in parsed["entries"])
        solved["joint_" + side] = risk(weights, values, parsed["beta"],
                                       parsed["delta"], menu, work,
                                       raw["id"] + ".joint_" + side)
        checks.require(raw["id"] + ".joint_risk_" + side,
                       overlaps(solved[side]["value"], solved["joint_" + side]["value"]))
    record["left_lift"] = check_lift(raw["id"] + ".lift_left", 0, parsed,
                                    solved["left"], checks)
    record["right_lift"] = check_lift(raw["id"] + ".lift_right", 1, parsed,
                                     solved["right"], checks)
    bound = transport_bound(parsed, menu, work)
    record["bound"] = bound
    difference = interval_difference(solved["left"]["value"], solved["right"]["value"])
    record["actual_risk_difference_interval"] = difference
    widths = sum((v["value"][1] - v["value"][0]
                  for v in (solved["left"], solved["right"])), ZERO)
    checks.require(raw["id"] + ".theorem_intersection",
                   overlaps(difference, bound["signed_interval"]))
    checks.require(raw["id"] + ".numerical_enclosure_accounted",
                   difference[0] >= bound["signed_interval"][0] - widths
                   and difference[1] <= bound["signed_interval"][1] + widths)
    checks.require(raw["id"] + ".central_to_rms",
                   (abs(parsed["mean"]) + bound["centered_radius"][0]) ** 2
                   <= (1 + parsed["beta"] ** 2 * parsed["delta"]) * parsed["second"])
    original_difference = interval_difference(solved["left"]["original_value"],
                                              solved["right"]["original_value"])
    record["original_kernel_difference_interval"] = original_difference
    original_widths = sum((s["original_value"][1] - s["original_value"][0]
                           for s in (solved["left"], solved["right"])), ZERO)
    checks.require(raw["id"] + ".original_theorem_intersection",
                   overlaps(original_difference, bound["signed_interval"]))
    checks.require(raw["id"] + ".original_numerical_enclosure_accounted",
                   original_difference[0] >= bound["signed_interval"][0] - original_widths
                   and original_difference[1] <= bound["signed_interval"][1] + original_widths)
    expected = raw["expected"]
    if expected.get("original_difference_sign") == "negative":
        checks.require(raw["id"] + ".original_differs_from_robust",
                       original_difference[1] < 0)
    for index, side in enumerate(("left", "right")):
        item = solved[side]
        checks.require(raw["id"] + ".original_flag_" + side,
                       item["original_optimizer_nonnegative"]
                       == expected["original_flags"][index])
        exact = expected.get("exact_" + side + "_value")
        if exact is not None:
            exact = rat(exact)
            checks.require(raw["id"] + ".exact_value_" + side,
                           item["value"][0] <= exact <= item["value"][1])
        for zero in expected.get(side + "_zero", []):
            local = item["source_support_indices"].index(zero)
            checks.require(raw["id"] + ".active_" + side + "_" + str(zero),
                           local in item["guaranteed_zero"])
        if expected.get("both_strictly_positive") or expected.get(side + "_strictly_positive"):
            checks.require(raw["id"] + ".positive_" + side,
                           len(item["guaranteed_positive"]) == len(item["p"]))
    if "difference" in expected:
        exact = rat(expected["difference"])
        checks.require(raw["id"] + ".exact_difference",
                       difference[0] <= exact <= difference[1])
    if expected["sign"] == "positive":
        checks.require(raw["id"] + ".positive_improvement", difference[0] > 0)
    elif expected["sign"] == "negative":
        checks.require(raw["id"] + ".negative_difference", difference[1] < 0)
    if expected.get("payoff_equal_on_coupling"):
        checks.require(raw["id"] + ".exact_transport_identity",
                       all(d == 0 for d in parsed["differences"]))
    for side in ("left", "right"):
        if side + "_variance" in expected:
            checks.require(raw["id"] + ".variance_" + side,
                           solved[side]["variance"] == rat(expected[side + "_variance"]))
    if expected.get("same_cost_and_state_marginals"):
        for fields in (("cost",), ("discount", "continuation", "next_mode", "next_state")):
            left = marginal(parsed["left"]["observations"], parsed["left"]["p"], fields)
            right = marginal(parsed["right"]["observations"], parsed["right"]["p"], fields)
            checks.require(raw["id"] + ".matching_marginal_" + fields[0], left == right)
    if "stop_value" in expected:
        stop = rat(expected["stop_value"])
        record["direct_stop_value"] = stop
        record["root_actions"] = {}
        for side in ("left", "right"):
            action = chosen_action(solved[side]["value"], stop)
            record["root_actions"][side] = action
            checks.require(raw["id"] + ".stop_action_" + side,
                           action == expected[side + "_action"])
        if expected.get("check_deployed_reference_stop_regret"):
            regret = (solved["left"]["value"][0] - stop,
                      solved["left"]["value"][1] - stop)
            record["real_regret_of_reference_stop_interval"] = regret
            record["dynamic_2e_upper"] = 2 * bound["absolute_upper"]
            checks.require(raw["id"] + ".dynamic_loss_nonzero", regret[0] > 0)
            checks.require(raw["id"] + ".dynamic_2e", regret[1] <= record["dynamic_2e_upper"])
    if "shared_latent" in raw:
        checks.require(raw["id"] + ".conditional_shared_latent_construction",
                       latent_matrix(raw["shared_latent"]) == parsed["matrix"])
    work["pair_cases_completed"] += 1
    work["current_case"] = None


def compression(menu, work, records, checks):
    raw = menu["density_compression"]
    matrix = tuple(tuple(map(rat, row)) for row in raw["coupling"])
    density = tuple(tuple(map(rat, row)) for row in raw["density"])
    p, pp = tuple(map(rat, raw["p"])), tuple(map(rat, raw["p_prime"]))
    beta, delta = rat(raw["beta"]), rat(raw["delta"])
    n, m = len(p), len(pp)
    checks.require("compression.marginals",
                   tuple(sum(row) for row in matrix) == p
                   and tuple(sum(matrix[i][j] for i in range(n)) for j in range(m)) == pp)
    mean_h = sum((matrix[i][j] * density[i][j] for i in range(n) for j in range(m)), ZERO)
    chi = sum((matrix[i][j] * (density[i][j] - 1) ** 2
               for i in range(n) for j in range(m)), ZERO)
    checks.require("compression.feasible", mean_h == 1 and 0 <= chi <= beta * beta * delta
                   and all(h >= 0 for row in density for h in row))
    row_h = tuple(sum((matrix[i][j] * density[i][j] for j in range(m)), ZERO) / p[i]
                  for i in range(n))
    col_h = tuple(sum((matrix[i][j] * density[i][j] for i in range(n)), ZERO) / pp[j]
                  for j in range(m))
    chis = (chi, divergence(p, row_h), divergence(pp, col_h))
    penalties = []
    for value in chis:
        sq = enclose_sqrt(1 - value / (beta * beta * delta), menu, work)
        penalties.append((beta * delta * (1 - sq[1]), beta * delta * (1 - sq[0])))
    checks.require("compression.row_strict_jensen", chis[1] < chis[0])
    checks.require("compression.column_strict_jensen", chis[2] < chis[0])
    checks.require("compression.row_penalty_direction", penalties[1][1] < penalties[0][0])
    checks.require("compression.column_penalty_direction", penalties[2][1] < penalties[0][0])
    for side, (weights, h, values) in enumerate(((p, row_h, raw["row_payoff"]),
                                                (pp, col_h, raw["column_payoff"]))):
        values = tuple(map(rat, values))
        compressed = sum((pi * hi * yi for pi, hi, yi in zip(weights, h, values)), ZERO)
        joint = sum((matrix[i][j] * density[i][j] * values[i if side == 0 else j]
                     for i in range(n) for j in range(m)), ZERO)
        checks.require("compression.payoff_" + str(side), compressed == joint)
    records.append({"id": "DENSITY_COMPRESSION", "input": raw, "density_mean": mean_h,
                    "chi_joint_row_column": chis, "penalties_joint_row_column": penalties,
                    "row_density": row_h, "column_density": col_h})


def negative_inputs(menu, records, checks):
    for label in menu["negatives"]:
        raw = deepcopy(menu["pairs"][0])
        if label == "negative_coupling":
            raw["coupling"][0][0] = "-1/2"
        elif label == "wrong_row_marginal":
            raw["coupling"][0][0] = "5/8"
        elif label == "wrong_column_marginal":
            raw["coupling"][0] = ["1/4", "1/4"]
        elif label == "unnormalized_nominal":
            raw["left"]["p"][1] = "3/4"
        elif label == "negative_beta":
            raw["beta"] = "-1"
        elif label == "zero_delta":
            raw["delta"] = "0"
        elif label == "float_probability":
            raw["left"]["p"][0] = 0.5
        elif label == "invalid_child_mode":
            raw["left"]["observations"][0]["next_mode"] = "unknown"
        else:
            raise ValueError("unfrozen negative case")
        error = None
        try:
            pair(raw)
        except ValueError as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}
        checks.require("negative." + label, error is not None)
        records.append({"id": "NEGATIVE_" + label, "input": raw, "rejection": error})


def discontinuity(menu, work, records, checks):
    raw = menu["discontinuous_readout"]
    work["current_case"] = "DISCONTINUOUS_READOUT"
    beta, delta = rat(raw["beta"]), rat(raw["delta"])
    left_state, right_state = rat(raw["left_state"]), rat(raw["right_state"])
    yl, yr = rat(raw["left_payoff"]), rat(raw["right_payoff"])
    checks.require("discontinuity.exact_indicator",
                   yl == int(left_state >= 0) and yr == int(right_state >= 0))
    left = risk((ONE,), (yl,), beta, delta, menu, work, "discontinuity.left")
    right = risk((ONE,), (yr,), beta, delta, menu, work, "discontinuity.right")
    difference = interval_difference(left["value"], right["value"])
    expected = rat(raw["expect_risk_difference"])
    checks.require("discontinuity.actual_risk",
                   difference == (expected, expected) and expected == -1)
    false_bound_squared = (1 + beta * beta * delta) * (left_state - right_state) ** 2
    checks.require("discontinuity.unit_lipschitz_claim_rejected",
                   false_bound_squared < expected ** 2)
    records.append({"id": "DISCONTINUOUS_READOUT", "input": raw,
                    "left_solve": left, "right_solve": right,
                    "risk_difference": difference,
                    "claimed_unit_lipschitz_bound_squared": false_bound_squared,
                    "distance_alone_does_not_cover_readout": True})
    work["current_case"] = None


def qualify(menu, work, records, checks):
    need(menu["schema"] == "ndu-joint-coupling-menu-v1", "fixed schema")
    need(menu["status"] == "SOURCE_ONLY_UNRUN", "unchanged authored menu")
    need((menu["root_bits"], menu["sqrt_bits"], menu["maximum_iterations"]) ==
         (80, 112, 512), "fixed numerical budgets")
    need(len(menu["pairs"]) == 9 and len(menu["negatives"]) == 8, "fixed case counts")
    need(len({c["id"] for c in menu["pairs"]}) == 9, "unique fixed cases")
    work["phase"] = "joint_pairs"
    for raw in menu["pairs"]:
        check_pair(raw, menu, work, records, checks)
    work["phase"] = "density_compression"
    compression(menu, work, records, checks)
    work["phase"] = "negative_inputs"
    negative_inputs(menu, records, checks)
    work["phase"] = "discontinuous_readout"
    discontinuity(menu, work, records, checks)
    checks.require("menu.completed_pairs",
                   work["pair_cases_started"] == work["pair_cases_completed"] == 9)
    checks.require("menu.completed_risk_calls",
                   work["risk_solve_calls_started"] ==
                   work["risk_solve_calls_completed"] == menu["planned"]["risk_solve_calls"])
    checks.require("menu.no_bracket_expansions", work["risk_bracket_expansions"] == 0)
    checks.require("menu.bound_sqrt_completion",
                   work["bound_sqrt_calls_started"] == work["bound_sqrt_calls_completed"] == 21)
    need(len(checks.rows) == menu["planned"]["qualifier_predicates"], "fixed predicate count")
    work["phase"] = "complete"

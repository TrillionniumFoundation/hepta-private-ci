"""Fold only already-saved atoms and verify the complete saved cost ledger."""
from fractions import Fraction
import json


def require(ok, message, details=None):
    if not ok:
        error = ValueError(message)
        error.saved_witness = wire(details)
        raise error


def q(value):
    require(type(value) is str, "Canonical saved Fraction string")
    result = Fraction(value)
    require(str(result) == value, "No rounded decimal or noncanonical fraction")
    return result


def wire(value):
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, dict):
        return {k: wire(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [wire(v) for v in value]
    return value


def jsonl(path, tick):
    result = []
    with path.open("rb") as stream:
        while True:
            tick()
            raw = stream.readline((1 << 20) + 1)
            if not raw:
                break
            require(len(raw) <= 1 << 20 and raw.endswith(b"\n"), "Complete bounded saved JSONL line")
            result.append(json.loads(raw))
    return result


def indexed(rows, keys, count):
    result = {tuple(r[k] for k in keys): r for r in rows}
    require(len(result) == len(rows) == count, "Complete unique saved row keys")
    return result


def label(delta):
    return "lower" if delta < 0 else "higher" if delta > 0 else "equal"


def level_moments(args, pins, tick):
    plan = pins["plan"]
    cases_list = jsonl(args.prior_run / "qualification/cases.jsonl", tick)
    atoms = jsonl(args.prior_run / "qualification/atoms.jsonl", tick)
    checks = jsonl(args.prior_run / "qualification/checks.jsonl", tick)
    cases = indexed(cases_list, ("case",), 154)
    require(len(atoms) == 1840 and len(indexed(checks, ("case", "check"), 835)) == 835
            and all(r["passed"] is True for r in checks), "Whole original saved law and check inventory")
    by_case = {}
    for atom in atoms:
        require((atom["case"],) in cases, "Every saved atom belongs to an original case")
        by_case.setdefault(atom["case"], []).append(atom)
    old_rows = jsonl(args.cost_run / pins["cost_child"] / "comparisons.jsonl", tick)
    old = indexed(old_rows, ("profile", "p"), 15)
    saved_rows = json.loads((args.run / "science/LEVEL_MOMENTS.json").read_bytes())
    saved = indexed(saved_rows, ("profile", "p"), 15)
    keys = {(f, p) for f in plan["profiles"] for p in plan["parameters"]}
    require(set(saved) == set(old) == keys, "All five profiles and all three fixed parameters")
    result, atom_uses, fine_uses = {}, 0, 0
    costs = plan["level_costs"]
    weights = [Fraction(5, 8) * Fraction(3, 8) ** l for l in range(5)]
    head, calls = sum(weights, Fraction(0)), sum((w * c for w, c in zip(weights, costs)), Fraction(0))
    require(head == Fraction(32525, 32768) and calls == Fraction(3905, 2048), "Frozen finite level law and analytic cost")
    for key in sorted(keys):
        tick()
        profile, parameter = key
        prefix = profile + ":" + parameter
        require(saved[key]["saved_comparison"] == old[key], "Full saved-cost row was retained unchanged")
        levels = []
        for l, cost in enumerate(costs):
            case = cases[(prefix + ":level:" + str(l),)]
            rows = by_case[case["case"]]
            bound, width = (1, 1) if l == 0 else (cost // 2, 2)
            count = (bound + 1) ** width
            require(len(rows) == len({tuple(r["counts"]) for r in rows}) == count
                    and case["kind"] == "level" and case["level"] == l
                    and case["profile"] == profile and case["p"] == parameter, "Saved level support, not new atom enumeration")
            mass = mean = second = fine_mean = fine_second = Fraction(0)
            for r in rows:
                probability, delta, fine = q(r["probability"]), q(r["delta"]), q(r["fine"])
                coarse = Fraction(0) if l == 0 else q(r["coarse"])
                require(probability > 0 and delta == fine - coarse and r["samples"] == cost and r["level"] == l
                        and len(r["counts"]) == width and all(type(k) is int and 0 <= k <= bound for k in r["counts"]),
                        "Original saved probability, delta and inner-call cost")
                mass += probability
                mean += probability * delta
                second += probability * delta * delta
                fine_mean += probability * fine
                fine_second += probability * fine * fine
            variance = second - mean * mean
            require(mass == 1 and variance >= 0 and mean == q(case["delta_mean"])
                    and second == q(case["delta_second_moment"]), "Exact mass and moments of saved level atoms")
            levels.append(dict(level=l, cost=cost, mean=mean, second=second, variance=variance))
            atom_uses += count
        fine_uses += len(rows)
        require(saved[key]["levels"] == wire(levels), "All five saved level-moment rows, including zero variances")
        mu = sum((r["mean"] for r in levels), Fraction(0))
        cap = cases[(prefix + ":cap:4",)]
        target, bias = q(cap["true_gradient"]), q(cap["bias"])
        cap_second = sum((r["second"] / weights[l] for l, r in enumerate(levels)), Fraction(0))
        require(mu == fine_mean == q(cap["mean"]) == q(cap["direct_reference"])
                and bias == mu - target and q(cap["second_moment"]) == cap_second
                and [q(v) for v in cap["level_probabilities"]] == weights
                and q(cap["tail_probability"]) == 1 - head and q(cap["tail_output"]) == 0
                and q(cap["expected_inner_calls"]) == calls and cap["maximum_inner_calls"] == 16,
                "Same finite t4, retained infinite-target bias and cap responsibility")
        methods = {}
        for name, moment, cost in (("direct_fine", fine_second, Fraction(16)),
                                  ("zero_tail_cap", cap_second, calls),
                                  ("conditioned_cap", head * cap_second, calls / head)):
            variance = moment - mu * mu
            require(variance >= 0 and 0 < cost <= 16, "Nonnegative saved-law variance and bounded expected calls")
            methods[name] = dict(mean=mu, second_moment=moment, variance=variance,
                expected_inner_calls=cost, maximum_inner_calls=16, variance_times_expected_calls=variance * cost)
        direct_product = methods["direct_fine"]["variance_times_expected_calls"]
        for m in methods.values():
            difference = m["variance_times_expected_calls"] - direct_product
            m.update(product_minus_direct=difference, ratio_defined=direct_product != 0,
                ratio_to_direct=m["variance_times_expected_calls"] / direct_product if direct_product else None,
                comparison_to_direct=label(difference))
        gain = methods["zero_tail_cap"]["variance_times_expected_calls"] - methods["conditioned_cap"]["variance_times_expected_calls"]
        require(gain == calls * mu * mu * (1 / head - 1), "Exact finite-head conditioning identity")
        expected_old = dict(profile=profile, p=parameter, K=4, finite_target_t4=mu,
            infinite_target_gradient=target, finite_target_bias=bias, head_mass=head, methods=methods,
            conditioned_product_gain_over_zero_tail=gain, conditioned_gain_formula=gain,
            identity_exact=True, existing_fine_atoms=len(rows))
        require(old[key] == wire(expected_old), "Whole original 15-law comparison row, without filtering negatives")
        result[key] = dict(levels=levels, mean=mu, bias=bias, methods=methods)
    require(atom_uses == 1815 and fine_uses == 1215, "Saved level atom uses; fine references are not new samples")
    return result, dict(original_cases=154, original_atoms=1840, original_checks=835, verified_level_rows=75,
        level_atom_uses=atom_uses, fine_atom_references=fine_uses, other_retained_atoms=1840 - atom_uses,
        new_atoms=0, original_checks_rerun=False)


def comparisons(args, pins, families, tables, tick):
    rows = json.loads((args.run / "science/COMPARISONS.json").read_bytes())
    mapped = indexed(rows, ("profile", "p", "budget"), 75)
    keys = {(f, p, b) for f, p in families for b in pins["plan"]["budgets"]}
    require(set(mapped) == keys, "All 75 budget rows")
    names = ("stratified_oracle", "direct_fine", "zero_tail_cap", "conditioned_cap")
    totals = {name: {k: 0 for k in ("lower", "equal", "higher")} for name in names}
    diagnostics, final_candidate_checks, affine_negative = [], 0, 0
    for key in sorted(keys):
        tick()
        profile, parameter, budget = key
        family, row = families[profile, parameter], mapped[key]
        require(set(row["methods"]) == set(names), "Exactly the four declared methods")
        selected = row["methods"]["stratified_oracle"]
        allocation = tuple(selected["allocation"])
        cost, value = selected["deterministic_calls"], q(selected["variance"])
        require(type(row["budget"]) is int and type(cost) is int and len(allocation) == 5
                and all(type(n) is int and n >= 1 for n in allocation), "Integer final budget and positive allocation")
        witness = tables[profile, parameter][4, cost]
        require(witness["allocation"] == allocation and witness["variance"] == value, "Selected policy is an actual saved final state")
        chosen = (value, cost, allocation)
        for (level, spent), other in tables[profile, parameter].items():
            if level == 4 and spent <= budget:
                final_candidate_checks += 1
                alternative = (other["variance"], spent, other["allocation"])
                if chosen > alternative:
                    require(False, "Budget winner fails variance/cost/lexicographic dominance",
                            dict(profile=profile, p=parameter, budget=budget, selected=chosen, alternative=alternative))
        require(sum(c * n for c, n in zip(pins["plan"]["level_costs"], allocation)) == cost <= budget,
                "Selected deterministic cost is the actual allocation sum")
        repeats, bias, mu = budget // 16, family["bias"], family["mean"]
        variances = [r["variance"] for r in family["levels"]]
        require(value <= variances[0] / (budget - 30) + sum(variances[1:], Fraction(0)),
                "Saved winner is no worse than the predeclared explicit feasible allocation")
        direct = family["methods"]["direct_fine"]["variance"] / repeats
        expected = {}
        for name in names:
            if name == "stratified_oracle":
                m = dict(variance=value, allocation=allocation, deterministic_calls=cost,
                         worst_case_calls=cost, expected_calls=Fraction(cost), repeats=None)
            else:
                old = family["methods"][name]
                m = dict(variance=old["variance"] / repeats, allocation=None,
                    deterministic_calls=16 * repeats if name == "direct_fine" else None,
                    worst_case_calls=16 * repeats, expected_calls=repeats * old["expected_inner_calls"], repeats=repeats)
            difference = m["variance"] - direct
            m.update(finite_target_mean=mu, variance_minus_direct=difference,
                variance_ratio_to_direct=m["variance"] / direct if direct else None,
                ratio_defined=direct != 0, comparison_to_direct=label(difference),
                expected_unused_budget=budget - m["expected_calls"],
                worst_case_unused_budget=budget - m["worst_case_calls"], mse_to_infinite_target=m["variance"] + bias * bias)
            require(0 <= m["expected_calls"] <= m["worst_case_calls"] <= budget and m["variance"] >= 0,
                    "Expected and worst-case costs obey the same hard budget")
            expected[name] = m
            totals[name][m["comparison_to_direct"]] += 1
        require(row == wire(dict(profile=profile, p=parameter, budget=budget, finite_target_t4=mu,
                                finite_target_bias=bias, methods=expected)), "Every saved comparison field matches exact reconstruction")
        if profile == "affine":
            variances = [r["variance"] for r in family["levels"]]
            require(variances[0] > 0 and variances[1:] == [0] * 4 and allocation == (budget - 30, 1, 1, 1, 1)
                    and value == variances[0] / (budget - 30) > direct == variances[0] / budget,
                    "Mandatory high-level samples preserve every affine negative result")
            affine_negative += 1
        diagnostics.append(dict(profile=profile, p=parameter, budget=budget, allocation=allocation,
            actual_stratified_cost=cost, comparisons={name: {k: expected[name][k] for k in
                ("variance_minus_direct", "variance_ratio_to_direct", "comparison_to_direct",
                 "expected_calls", "worst_case_calls")} for name in names}))
    require(affine_negative == 15, "All fifteen affine negative rows remain")
    summary = json.loads((args.run / "science/SUMMARY.json").read_bytes())
    require(summary["all_rows"] == 75 and summary["comparisons_to_direct"] == totals
            and len(indexed(summary["timings"], ("profile", "p"), 15)) == 15, "Complete saved summary and timing identities")
    require(set((r["profile"], r["p"]) for r in summary["timings"]) == set(families)
            and all(type(r[k]) is int and r[k] >= 0 for r in summary["timings"]
                    for k in ("wall_ns_including_state_log", "cpu_ns_including_state_log")), "Planning timings are not estimator costs")
    return diagnostics, dict(rows=75, methods_per_row=4, fields_reconstructed=True, comparisons_to_direct=totals,
                            affine_stratified_higher=affine_negative, final_state_inequalities=final_candidate_checks)

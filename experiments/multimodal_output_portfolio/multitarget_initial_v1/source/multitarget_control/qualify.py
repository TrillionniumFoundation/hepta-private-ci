"""One fixed new qualification; no old80, one-hot or neural entry replay."""
import argparse
import copy
from dataclasses import replace
import math
from pathlib import Path
import time
from .config import (INTERIOR_POLICY, LIMITS, SLSQP_STARTS, TOLERANCE,
                     fixed_profiles, initial_variant, unbound_fixture)
from .common import Work, support_full
from .evidence import Evidence, verify_sources
from .model import full, reduced
from .solve import solve
from .waterfill import threshold


def flat(rows):
    return [v for row in rows for v in row]


def begin_case(evidence, name):
    case = {"name": name, "complete": False, "checks": []}
    evidence.state["cases"].append(case)
    evidence.state["current_case"] = name
    return case


def save_many(evidence, items, primary):
    save_error = None
    for name, value in items:
        try:
            evidence.write(name, value)
        except BaseException as error:
            evidence.error(error, "save:"+name, cleanup=primary is not None or save_error is not None)
            if primary is None and save_error is None:
                save_error = error
    if primary is None and save_error is not None:
        raise save_error


def solve_saved(name, profile, evidence, deadline):
    if evidence.state["candidate_solves"] >= LIMITS["candidate_solves"]:
        raise RuntimeError("fixed candidate solve count exhausted")
    evidence.state["candidate_solves"] += 1
    result = solve(profile, deadline)
    evidence.state["candidate_summaries"].append({"name": name, "complete": result["complete"],
        "status": result["status"], "first_error": result["first_error"],
        "counts": result["counts"], "wall_seconds": result["wall_seconds"]})
    evidence.write(name+".candidate.json", result)
    return result


def vertices_saved(evidence, reference, gradient):
    if evidence.state["vertex_support_calls"] >= LIMITS["vertex_support_invocations"]:
        raise RuntimeError("fixed independent vertex-support count exhausted")
    evidence.state["vertex_support_calls"] += 1
    return reference.vertex_support(gradient)


def threshold_attempt(evidence):
    if evidence.state["direct_threshold_calls"] >= LIMITS["threshold_brent_attempts"]:
        raise RuntimeError("fixed direct threshold comparison count exhausted")
    evidence.state["direct_threshold_calls"] += 1


def compare_point(case, point, other, evidence, reference, label):
    vertices = vertices_saved(evidence, reference, other["gradient"])
    gap = vertices["support"]-sum(a*b for a, b in zip(flat(other["gradient"]), flat(point["policy"])))
    value_error = point["value"]-other["value"]
    gradient_error = max(abs(a-b) for a, b in zip(flat(point["gradient"]), flat(other["gradient"])))
    initial_error = max(abs(a-b) for a, b in zip(point["initial_gradient"], other["initial_gradient"]))
    evidence.check(case, label+":value", abs(value_error) <= TOLERANCE["value"], value_error)
    evidence.check(case, label+":full20_gradient", gradient_error <= TOLERANCE["gradient"], gradient_error)
    evidence.check(case, label+":initial_partial", initial_error <= TOLERANCE["gradient"], initial_error)
    evidence.check(case, label+":full_gap", abs(point["gamma_full"]-gap) <= TOLERANCE["support"], gap)
    evidence.check(case, label+":629_support", abs(vertices["support"]-support_full(other["gradient"]))
                   <= TOLERANCE["support"], vertices["support"])
    return {"value_error": value_error, "gradient_error": gradient_error,
            "initial_error": initial_error, "independent_gamma": gap, "vertices": vertices}


def run_profile(name, profile, evidence, deadline, reference):
    case = begin_case(evidence, name)
    candidate = solve_saved(name, profile, evidence, deadline)
    evidence.check(case, "candidate_full20_gate", candidate["complete"], candidate["first_error"])
    oracle = reference.Oracle(profile, LIMITS["oracle_evaluations_per_profile"], deadline)
    auxiliary = Work(1, deadline)
    observed = {"profile": profile.binding(), "curvature": profile.curvature_bounds(),
                "thresholds": [], "fd20": [], "slsqp": []}
    primary = None
    try:
        for j in range(4):
            for i in range(4):
                threshold_attempt(evidence)
                expected = oracle.threshold(i, j)
                actual = threshold(profile.alpha[i], profile.length[i], profile.late_targets[j][i], profile.price[i])
                row = {"row": j, "coordinate": i, "actual": actual, "brent": expected}
                observed["thresholds"].append(row)
                evidence.check(case, "threshold_"+str(j)+"_"+str(i),
                               abs(actual["share"]-expected) <= TOLERANCE["threshold"], row)
        if candidate["final"] is not None:
            point = candidate["final"]
            other = oracle.evaluate(point["policy"], "candidate_final")
            observed["candidate_crosscheck"] = compare_point(case, point, other, evidence, reference, "final")
        interior = full(profile, copy.deepcopy(INTERIOR_POLICY), auxiliary)
        oracle_base = oracle.evaluate(INTERIOR_POLICY, "finite_difference_base")
        evidence.check(case, "interior_value", abs(interior["value"]-oracle_base["value"])
                       <= TOLERANCE["value"], interior["value"]-oracle_base["value"])
        for coordinate in range(20):
            j, i = divmod(coordinate, 4)
            plus, minus = copy.deepcopy(INTERIOR_POLICY), copy.deepcopy(INTERIOR_POLICY)
            plus[j][i] += TOLERANCE["fd_step"]
            minus[j][i] -= TOLERANCE["fd_step"]
            upper = oracle.evaluate(plus, "fd_plus_"+str(coordinate))["value"]
            lower = oracle.evaluate(minus, "fd_minus_"+str(coordinate))["value"]
            derivative = (upper-lower)/(2*TOLERANCE["fd_step"])
            row = {"coordinate": coordinate, "finite_difference": derivative,
                   "candidate": interior["gradient"][j][i], "oracle": oracle_base["gradient"][j][i]}
            observed["fd20"].append(row)
            evidence.check(case, "fd20_"+str(coordinate),
                           max(abs(derivative-row[k]) for k in ("candidate", "oracle")) <= TOLERANCE["gradient"], row)
        for i in range(4):
            join = interior["initial_gradient"][i]-interior["gradient"][0][i]-profile.price[i]/interior["outer_slope"]
            evidence.check(case, "initial_is_not_carry_gradient_"+str(i), abs(join) <= TOLERANCE["gradient"], join)
        for start, policy in enumerate(SLSQP_STARTS):
            if evidence.state["slsqp_calls"] >= LIMITS["slsqp_attempts"]:
                raise RuntimeError("fixed independent SLSQP count exhausted")
            evidence.state["slsqp_calls"] += 1
            result = reference.slsqp(oracle, copy.deepcopy(policy), "slsqp_"+str(start))
            observed["slsqp"].append(result)
            evidence.check(case, "slsqp_complete_"+str(start), result["complete"], result["first_error"])
            if not result["complete"]:
                continue
            point = result["final"]
            vertices = vertices_saved(evidence, reference, point["gradient"])
            gap = vertices["support"]-sum(a*b for a, b in zip(flat(point["gradient"]), flat(point["policy"])))
            result["vertices"], result["gamma_full"] = vertices, gap
            evidence.check(case, "slsqp_status_"+str(start), result["optimizer_success"], result["message"])
            evidence.check(case, "slsqp_feasible_"+str(start), min(result["minimum_slack"], result["minimum_coordinate"])
                           >= -TOLERANCE["slsqp_feasibility"], [result["minimum_slack"], result["minimum_coordinate"]])
            evidence.check(case, "slsqp_gamma_"+str(start), -TOLERANCE["slsqp_feasibility"] <= gap
                           <= TOLERANCE["slsqp_gap"], gap)
            if candidate["final"] is not None:
                error = candidate["final"]["value"]-point["value"]
                evidence.check(case, "slsqp_value_"+str(start), abs(error) <= TOLERANCE["slsqp_value"], error)
        if name == "M2_overshoot_stop":
            point = candidate["final"]
            evidence.check(case, "analytic_all_stop", point is not None and all(v == 0 for v in flat(point["policy"])),
                           None if point is None else point["policy"])
            evidence.check(case, "negative_initial_gradient_retained", point is not None and max(point["initial_gradient"]) < 0,
                           None if point is None else point["initial_gradient"])
        case["complete"] = True
        return {"candidate": candidate, "interior": interior, "oracle_base": oracle_base}
    except BaseException as error:
        primary = error
        evidence.error(error, name)
        raise
    finally:
        case["oracle_counts"], case["auxiliary_counts"] = dict(oracle.counts), dict(auxiliary.state)
        save_many(evidence, [(name+".oracle.json", {"counts": oracle.counts, "rows": oracle.rows, "unfinished_query": oracle.current}),
                             (name+".qualification.json", {"case": case, "observations": observed})], primary)


def run_initial_coordinate(coordinate, profile, base, evidence, deadline, reference):
    name = "initial_coordinate_"+str(coordinate)
    case = begin_case(evidence, name)
    observed = {"coordinate": coordinate, "step": TOLERANCE["initial_step"], "variants": []}
    primary = None
    try:
        for direction, suffix in ((-1, "minus"), (1, "plus")):
            changed = initial_variant(profile, coordinate, direction)
            item = {"direction": direction, "profile": changed.binding(), "candidate": None,
                    "fixed_policy_value": None, "candidate_oracle_value": None}
            observed["variants"].append(item)
            candidate = solve_saved(name+"_"+suffix, changed, evidence, deadline)
            item["candidate"] = {"complete": candidate["complete"], "status": candidate["status"],
                                 "first_error": candidate["first_error"], "counts": candidate["counts"],
                                 "wall_seconds": candidate["wall_seconds"], "final": candidate["final"]}
            evidence.check(case, suffix+":candidate_full20_gate", candidate["complete"], candidate["first_error"])
            oracle = reference.Oracle(changed, LIMITS["initial_oracle_evaluations_each"], deadline)
            try:
                item["fixed_policy_value"] = oracle.evaluate(INTERIOR_POLICY, suffix+":fixed_policy")["value"]
                if candidate["final"] is not None:
                    other = oracle.evaluate(candidate["final"]["policy"], suffix+":candidate_final")
                    item["candidate_oracle_value"] = other["value"]
                    item["crosscheck"] = compare_point(case, candidate["final"], other, evidence, reference, suffix)
            finally:
                item["oracle"] = {"counts": dict(oracle.counts), "rows": oracle.rows, "unfinished_query": oracle.current}
        minus, plus = observed["variants"]
        step = TOLERANCE["initial_step"]
        fixed_fd = (plus["fixed_policy_value"]-minus["fixed_policy_value"])/(2*step)
        fixed_grad = base["interior"]["initial_gradient"][coordinate]
        observed["fixed_control"] = {"finite_difference": fixed_fd, "same_forward_partial": fixed_grad}
        # The larger, predeclared step also has ordinary truncation error.
        evidence.check(case, "fixed_control_initial_fd", abs(fixed_fd-fixed_grad) <= TOLERANCE["initial_envelope_fd"],
                       observed["fixed_control"])
        eligible = (base["candidate"]["complete"] and all(v["candidate"]["complete"] for v in observed["variants"])
                    and all(v["candidate_oracle_value"] is not None for v in observed["variants"]))
        evidence.check(case, "optimized_fd_points_accepted", eligible, [base["candidate"]["status"]]
                       + [v["candidate"]["status"] for v in observed["variants"]])
        if eligible:
            optimized_fd = (plus["candidate_oracle_value"]-minus["candidate_oracle_value"])/(2*step)
            gradient = base["candidate"]["final"]["initial_gradient"][coordinate]
            observed["optimized"] = {"finite_difference": optimized_fd, "envelope_partial": gradient,
                                     "error": optimized_fd-gradient, "formal_envelope_error_bound": False}
            evidence.check(case, "optimized_initial_envelope_fd", abs(optimized_fd-gradient)
                           <= TOLERANCE["initial_envelope_fd"], observed["optimized"])
        case["complete"] = True
    except BaseException as error:
        primary = error
        evidence.error(error, name)
        raise
    finally:
        save_many(evidence, [(name+".qualification.json", {"case": case, "observations": observed})], primary)


def run_water_cases(profiles, evidence, deadline, reference):
    work = Work(7, deadline)
    rows, oracle_records = [], []
    primary = None
    try:
        binding = profiles[1][1]
        oracle = reference.Oracle(binding, 6, deadline)
        oracle_records.append({"profile": binding.binding(), "object": oracle})
        case = begin_case(evidence, "water_binding")
        point = reduced(binding, [0.0]*4, work)
        other = oracle.evaluate(point["policy"], "binding")
        rows.append({"case": case, "point": point, "oracle": other})
        evidence.check(case, "all_four_rows_binding", point["activity"] == ["binding"]*4, point["activity"])
        evidence.check(case, "value", abs(point["value"]-other["value"]) <= TOLERANCE["value"],
                       point["value"]-other["value"])
        evidence.check(case, "non_diagonal_service_retained", any(point["policy"][j+1][i] > 0
                       for j in range(4) for i in range(4) if i != j), point["late_amounts"])
        case["complete"] = True
        case = begin_case(evidence, "water_carry_zero")
        center = reduced(binding, [.25]*4, work)
        center_other = oracle.evaluate(center["policy"], "zero_carry")
        record = {"case": case, "center": center, "oracle": center_other, "directions": []}
        rows.append(record)
        evidence.check(case, "late_zero", all(v == 0 for v in flat(center["late_amounts"])), center["late_amounts"])
        for i in range(4):
            x = [.25]*4
            x[i] -= TOLERANCE["seam_step"]
            low = reduced(binding, x, work)
            low_other = oracle.evaluate(low["policy"], "zero_carry_minus_"+str(i))
            difference = (center_other["value"]-low_other["value"])/TOLERANCE["seam_step"]
            record["directions"].append({"coordinate": i, "point": low, "oracle": low_other,
                                          "relative_derivative": difference})
            evidence.check(case, "relative_initial_budget_direction_"+str(i),
                           abs(difference-center["reduced_gradient"][i]) <= TOLERANCE["seam_derivative"],
                           [difference, center["reduced_gradient"][i]])
        case["complete"] = True
        unbound = unbound_fixture(profiles[0][1])
        other_oracle = reference.Oracle(unbound, 1, deadline)
        oracle_records.append({"profile": unbound.binding(), "object": other_oracle})
        case = begin_case(evidence, "water_unbound_positive")
        point = reduced(unbound, [0.0]*4, work)
        other = other_oracle.evaluate(point["policy"], "unbound")
        rows.append({"case": case, "point": point, "oracle": other, "profile": unbound.binding()})
        evidence.check(case, "all_rows_unbound", point["activity"] == ["unbound"]*4, point["activity"])
        evidence.check(case, "positive_known_amounts", max(abs(v-1/16) for v in flat(point["late_amounts"]))
                       <= TOLERANCE["threshold"], point["late_amounts"])
        evidence.check(case, "value", abs(point["value"]-other["value"]) <= TOLERANCE["value"],
                       point["value"]-other["value"])
        case["complete"] = True
    except BaseException as error:
        primary = error
        evidence.error(error, "water_boundaries")
        raise
    finally:
        saved = [{"profile": r["profile"], "counts": r["object"].counts, "rows": r["object"].rows,
                  "unfinished_query": r["object"].current} for r in oracle_records]
        save_many(evidence, [("WATER_BOUNDARIES.json", {"records": rows, "work": work.state, "oracles": saved})], primary)


def run_threshold_boundaries(profile, evidence, deadline, reference):
    case = begin_case(evidence, "absolute_threshold_boundaries")
    observations = []
    primary = None
    try:
        a, length = .25, 2.0
        m0_half = a/-math.expm1(-a*length)
        fixed = [(0.0, 0.0, 0.0), (1.0, 0.0, 2.0), (.5, m0_half, 0.0), (.375, .125, None)]
        for target, price, analytic in fixed:
            targets = list(profile.late_targets)
            targets[0] = (target,)+targets[0][1:]
            changed = replace(profile, alpha=(a,)+profile.alpha[1:], length=(length,)+profile.length[1:],
                              price=(price,)+profile.price[1:], late_targets=tuple(targets))
            oracle = reference.Oracle(changed, 0, deadline)
            item = {"target": target, "price": price, "length": length, "actual": None}
            observations.append(item)
            try:
                threshold_attempt(evidence)
                item["actual"] = threshold(a, length, target, price)
                item["brent"] = oracle.threshold(0, 0)
                error = item["actual"]["share"]-item["brent"]
                evidence.check(case, "independent_threshold_"+str(len(observations)), abs(error) <= TOLERANCE["threshold"], item)
                if analytic is not None:
                    evidence.check(case, "analytic_endpoint_"+str(len(observations)), item["actual"]["share"] == analytic, analytic)
            finally:
                item["oracle_counts"] = dict(oracle.counts)
        case["complete"] = True
    except BaseException as error:
        primary = error
        evidence.error(error, "absolute_threshold_boundaries")
        raise
    finally:
        save_many(evidence, [("THRESHOLD_BOUNDARIES.json", {"case": case, "observations": observations})], primary)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    arguments = parser.parse_args()
    started = time.monotonic()
    deadline = started+LIMITS["scientific_seconds"]
    evidence = Evidence(arguments.output, LIMITS)
    evidence.state.update(candidate_solves=0, candidate_summaries=[], direct_threshold_calls=0,
                          vertex_support_calls=0, slsqp_calls=0, encoder_forward_backward=0,
                          law_parameter_derivatives_supported=False, old_qualification_replays=0)
    source_root = Path(__file__).resolve().parents[1]
    try:
        evidence.write("INTENT.json", {"limits": LIMITS, "tolerances": TOLERANCE, "arguments": vars(arguments),
                                       "entry": "multitarget_control.qualify"})
        evidence.state["source_before"] = verify_sources(Path(arguments.source_freeze), arguments.freeze_sha256, source_root)
        from . import reference
        import scipy
        import numpy
        evidence.state["dependencies"] = {"numpy": numpy.__version__, "scipy": scipy.__version__}
        profiles = fixed_profiles()
        evidence.write("PROFILES.json", {"profiles": [{"name": n, "profile": p.binding()} for n, p in profiles],
                                         "starts": SLSQP_STARTS, "unbound_fixture": unbound_fixture(profiles[0][1]).binding()})
        if len(profiles) != LIMITS["profiles"]:
            raise AssertionError("four fixed main profiles required")
        bases = [run_profile(n, p, evidence, deadline, reference) for n, p in profiles]
        for i in range(4):
            run_initial_coordinate(i, profiles[0][1], bases[0], evidence, deadline, reference)
        run_water_cases(profiles, evidence, deadline, reference)
        run_threshold_boundaries(profiles[0][1], evidence, deadline, reference)
        if (len(evidence.state["cases"]) != LIMITS["all_cases"]
                or evidence.state["candidate_solves"] != 12 or evidence.state["direct_threshold_calls"] != 68
                or evidence.state["slsqp_calls"] != 8):
            raise AssertionError("fixed case/solve/direct-threshold inventory mismatch")
        evidence.state["current_case"] = None
        evidence.state["complete"] = all(c["complete"] for c in evidence.state["cases"])
    except BaseException as error:
        evidence.error(error, "entry")
    finally:
        try:
            evidence.state["source_after"] = verify_sources(Path(arguments.source_freeze), arguments.freeze_sha256, source_root)
            if evidence.state.get("source_before") != evidence.state["source_after"]:
                raise ValueError("source physical identity changed across new qualification")
        except BaseException as error:
            evidence.error(error, "source_after", cleanup=evidence.state["first_error"] is not None)
        evidence.state["wall_seconds"] = time.monotonic()-started
        evidence.state["all_checks_pass"] = all(c["pass"] for case in evidence.state["cases"] for c in case["checks"])
        evidence.state["passed"] = (evidence.state["complete"] and evidence.state["all_checks_pass"]
                                     and evidence.state["first_error"] is None and not evidence.state["cleanup_errors"])
        evidence.state["artifacts"] = list(evidence.files)
        evidence.state["output_io_before_result"] = {"requested_bytes": evidence.bytes_requested,
                                                     "actual_written_bytes": evidence.bytes_written}
        try:
            info = evidence.write("RESULT.json", evidence.state, final=True)
            print(__import__("json").dumps({"complete": evidence.state["complete"], "passed": evidence.state["passed"],
                                           "result": info}, separators=(",", ":")), flush=True)
        except BaseException as error:
            evidence.state["passed"] = False
            evidence.error(error, "final_output", cleanup=True)
            print(__import__("json").dumps({"complete": False, "first_error": evidence.state["first_error"],
                                           "cleanup_errors": evidence.state["cleanup_errors"]}, separators=(",", ":")), flush=True)
    return 0 if evidence.state["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

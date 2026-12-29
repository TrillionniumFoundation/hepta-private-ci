"""One bounded entry. SOURCE_ONLY until Root separately authorizes execution."""
import argparse
import copy
from pathlib import Path
import time
from .config import INTERIOR_POLICY, LIMITS, SLSQP_STARTS, TOLERANCE, fixed_profiles
from .evidence import Evidence, verify_sources
from .model import Work, full, reduced, support_full, thresholds
from .solve import solve


def flatten(rows):
    return [v for row in rows for v in row]


def begin_case(evidence, name):
    row = {"name": name, "complete": False, "checks": []}
    evidence.state["cases"].append(row)
    evidence.state["current_case"] = name
    return row


def run_profile(name, profile, evidence, deadline, reference):
    case = begin_case(evidence, name)
    candidate = solve(profile, deadline)
    evidence.write(name+".candidate.json", candidate)
    case["candidate_status"] = candidate["status"]
    case["candidate_wall_seconds"] = candidate["wall_seconds"]
    evidence.check(case, "candidate_complete_full20_gate", candidate["complete"], candidate["first_error"])
    oracle = reference.Oracle(profile, LIMITS["oracle_evaluations_per_profile"], deadline)
    auxiliary = Work(1, deadline)
    observations = {"profile": profile.binding(), "curvature": profile.curvature_bounds(),
                    "threshold_comparisons": [], "finite_differences": [], "slsqp": [], "support": []}
    primary = None
    try:
        for i in range(4):
            expected = oracle.threshold(i)
            actual = candidate["thresholds"][i]["share"]
            row = {"coordinate": i, "candidate": actual, "brent": expected, "difference": actual-expected}
            observations["threshold_comparisons"].append(row)
            evidence.check(case, "threshold_"+str(i), abs(actual-expected) <= TOLERANCE["threshold"], row)
        if candidate["final"] is not None:
            point = candidate["final"]
            other = oracle.evaluate(point["policy"], "candidate_final")
            value_error = point["value"]-other["value"]
            gradient_error = max(abs(a-b) for a, b in zip(flatten(point["gradient"]), flatten(other["gradient"])))
            vertices = reference.vertex_support(other["gradient"])
            full_dot = sum(a*b for a, b in zip(flatten(other["gradient"]), flatten(point["policy"])))
            other_gap = vertices["support"]-full_dot
            observations["candidate_crosscheck"] = {"value_error": value_error,
                                                     "gradient_error": gradient_error,
                                                     "independent_full_gap": other_gap}
            observations["support"].append({"label": "candidate_final", **vertices})
            evidence.check(case, "full20_value", abs(value_error) <= TOLERANCE["value"], value_error)
            evidence.check(case, "full20_gradient", gradient_error <= TOLERANCE["gradient"], gradient_error)
            evidence.check(case, "full20_gap", abs(point["gamma_full"]-other_gap) <= TOLERANCE["support"], other_gap)
            evidence.check(case, "629_support_vs_compact", abs(vertices["support"]-support_full(other["gradient"]))
                           <= TOLERANCE["support"], vertices["support"])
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
                   "candidate_gradient": interior["gradient"][j][i],
                   "independent_gradient": oracle_base["gradient"][j][i]}
            observations["finite_differences"].append(row)
            error = max(abs(derivative-row[key]) for key in ("candidate_gradient", "independent_gradient"))
            evidence.check(case, "fd_"+str(coordinate), error <= TOLERANCE["gradient"], row)
        for start, policy in enumerate(SLSQP_STARTS):
            answer = reference.slsqp(oracle, copy.deepcopy(policy), "slsqp_"+str(start))
            observations["slsqp"].append(answer)
            evidence.check(case, "slsqp_complete_"+str(start), answer["complete"], answer["first_error"])
            if not answer["complete"]:
                continue
            point = answer["final"]
            vertices = reference.vertex_support(point["gradient"])
            gap = vertices["support"]-sum(a*b for a, b in zip(flatten(point["gradient"]), flatten(point["policy"])))
            observations["support"].append({"label": "slsqp_"+str(start), **vertices})
            evidence.check(case, "slsqp_status_"+str(start), answer["optimizer_success"], answer["message"])
            evidence.check(case, "slsqp_feasible_"+str(start), min(answer["minimum_slack"], answer["minimum_coordinate"])
                           >= -TOLERANCE["slsqp_feasibility"], [answer["minimum_slack"], answer["minimum_coordinate"]])
            evidence.check(case, "slsqp_full_gap_"+str(start), -TOLERANCE["slsqp_feasibility"] <= gap
                           <= TOLERANCE["slsqp_gap"], gap)
            if candidate["final"] is not None:
                difference = candidate["final"]["value"]-point["value"]
                evidence.check(case, "slsqp_value_"+str(start), abs(difference) <= TOLERANCE["slsqp_value"], difference)
        if name == "H2_all_stop":
            final = candidate["final"]
            evidence.check(case, "analytic_high_price_stop", final is not None and all(v == 0 for v in flatten(final["policy"])),
                           None if final is None else final["policy"])
        case["complete"] = True
    except BaseException as error:
        primary = error
        evidence.error(error, name)
        raise
    finally:
        case["oracle_counts"] = dict(oracle.counts)
        case["auxiliary_counts"] = dict(auxiliary.state)
        save_primary = None
        for filename, value in ((name+".oracle.json", {"counts": oracle.counts, "rows": oracle.rows,
                                                      "unfinished_query": oracle.current}),
                                (name+".qualification.json", {"case": case, "observations": observations})):
            try:
                evidence.write(filename, value)
            except BaseException as error:
                evidence.error(error, "save:"+filename, cleanup=primary is not None or save_primary is not None)
                if primary is None and save_primary is None:
                    save_primary = error
        if primary is not None and not case["complete"]:
            evidence.state["current_case"] = name
        if primary is None and save_primary is not None:
            raise save_primary


def run_seams(profile, evidence, deadline):
    bound = thresholds(profile)
    work = Work(11, deadline)
    points = []
    pending = None
    primary = None
    try:
        for name, base, coordinate, expected in (
                ("seam_NI", [.5, .125, 0, 0], 0, ("I", "N")),
                ("seam_IC", [.25, .25, .25, 0], 1, ("I", "C"))):
            case = begin_case(evidence, name)
            pending = {"name": name, "points": []}
            points.append(pending)
            for offset in (-1, 0, 1):
                x = list(base)
                x[coordinate] += offset*TOLERANCE["seam_step"]
                pending["points"].append(reduced(profile, x, bound, work))
            low, center, high = pending["points"]
            difference = (high["value"]-low["value"])/(2*TOLERANCE["seam_step"])
            evidence.check(case, "activity_sides", (low["activity"][0], high["activity"][0]) == expected,
                           [low["activity"], center["activity"], high["activity"]])
            evidence.check(case, "common_value_derivative", abs(difference-center["reduced_gradient"][coordinate])
                           <= TOLERANCE["seam_derivative"], [difference, center["reduced_gradient"][coordinate]])
            case["complete"] = True
        case = begin_case(evidence, "seam_carry_zero")
        pending = {"name": "seam_carry_zero", "points": []}
        points.append(pending)
        base = [.25]*4
        center = reduced(profile, base, bound, work)
        pending["points"].append(center)
        evidence.check(case, "no_late_when_carry_zero", center["reserve"] == 0 and center["late_amounts"] == [0]*4,
                       center["late_amounts"])
        for coordinate in range(4):
            x = list(base)
            x[coordinate] -= TOLERANCE["seam_step"]
            low = reduced(profile, x, bound, work)
            pending["points"].append(low)
            derivative = (center["value"]-low["value"])/TOLERANCE["seam_step"]
            evidence.check(case, "relative_derivative_"+str(coordinate), abs(derivative-center["reduced_gradient"][coordinate])
                           <= TOLERANCE["seam_derivative"], [derivative, center["reduced_gradient"][coordinate]])
        case["complete"] = True
    except BaseException as error:
        primary = error
        evidence.error(error, "seams")
        raise
    finally:
        try:
            evidence.write("SEAMS.json", {"points": points, "counts": work.state,
                                          "scope": "relative closed-domain derivatives, not an infeasible extension"})
        except BaseException as error:
            evidence.error(error, "save:SEAMS", cleanup=primary is not None)
            if primary is None:
                raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    arguments = parser.parse_args()
    started = time.monotonic()
    deadline = started+LIMITS["scientific_seconds"]
    evidence = Evidence(arguments.output, LIMITS)
    source_root = Path(__file__).resolve().parents[1]
    try:
        evidence.write("INTENT.json", {"plan": LIMITS, "tolerances": TOLERANCE,
                                       "entry": "heterogeneous_control.qualify", "arguments": vars(arguments)})
        evidence.state["source_before"] = verify_sources(Path(arguments.source_freeze), arguments.freeze_sha256, source_root)
        from . import reference
        import scipy
        import numpy
        evidence.state["dependencies"] = {"numpy": numpy.__version__, "scipy": scipy.__version__}
        profiles = fixed_profiles()
        if len(profiles) != LIMITS["profiles"]:
            raise AssertionError("profile inventory")
        evidence.write("PROFILES.json", {"profiles": [{"name": n, "profile": p.binding()} for n, p in profiles],
                                         "baseline_starts": SLSQP_STARTS})
        for name, profile in profiles:
            run_profile(name, profile, evidence, deadline, reference)
        run_seams(profiles[-1][1], evidence, deadline)
        evidence.state["current_case"] = None
        if len(evidence.state["cases"]) != LIMITS["all_cases"]:
            raise AssertionError("nine fixed cases required")
        evidence.state["complete"] = all(case["complete"] for case in evidence.state["cases"])
    except BaseException as error:
        evidence.error(error, "entry")
    finally:
        try:
            evidence.state["source_after"] = verify_sources(Path(arguments.source_freeze), arguments.freeze_sha256, source_root)
            if (evidence.state.get("source_before") is not None
                    and evidence.state["source_before"] != evidence.state["source_after"]):
                raise ValueError("source physical identity changed across qualification")
        except BaseException as error:
            evidence.error(error, "source_after", cleanup=evidence.state["first_error"] is not None)
        evidence.state["wall_seconds"] = time.monotonic()-started
        evidence.state["all_checks_pass"] = all(check["pass"] for case in evidence.state["cases"] for check in case["checks"])
        evidence.state["passed"] = (evidence.state["complete"] and evidence.state["all_checks_pass"]
                                     and evidence.state["first_error"] is None and not evidence.state["cleanup_errors"])
        evidence.state["artifacts"] = list(evidence.files)
        evidence.state["output_io_before_result"] = {"requested_bytes": evidence.bytes_requested,
                                                     "actual_written_bytes": evidence.bytes_written}
        try:
            record = evidence.write("RESULT.json", evidence.state, final=True)
            print(__import__("json").dumps({"complete": evidence.state["complete"], "passed": evidence.state["passed"],
                                           "result": record}, separators=(",", ":")), flush=True)
        except BaseException as error:
            evidence.state["passed"] = False
            evidence.error(error, "final_output", cleanup=True)
            print(__import__("json").dumps({"complete": False, "first_error": evidence.state["first_error"],
                                           "cleanup_errors": evidence.state["cleanup_errors"]}, separators=(",", ":")), flush=True)
    return 0 if evidence.state["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

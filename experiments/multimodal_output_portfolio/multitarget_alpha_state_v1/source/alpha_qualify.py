"""One frozen qualification; authoring this file does not run it."""
import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import time

from alpha_binding import canonical
from alpha_config import (ENVELOPE_H, ENDPOINT_POLICY, FIXED_H, FIXED_POLICY, LIMITS,
                          REJECTION_NAMES, SEEDS, TOLERANCE, base_profile,
                          endpoint_profile, output_names, perturb)
from alpha_state_vjp import augment_full, augment_solve
from multitarget_control.common import Work
from multitarget_control.evidence import Evidence, pinned_read
from multitarget_control.model import full
from multitarget_control.solve import solve


def verify_sources(path, expected, root):
    raw, freeze_observation = pinned_read(path, 32768)
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("alpha source freeze identity mismatch")
    freeze = json.loads(raw)
    if freeze["schema"] != "ndu.alpha-state-source-freeze.v1" or len(freeze["files"]) != LIMITS["source_files"]:
        raise ValueError("alpha source freeze schema or count mismatch")
    names, observations = set(), []
    for row in freeze["files"]:
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts or str(relative) in names:
            raise ValueError("nonunique or unsafe frozen path")
        names.add(str(relative))
        content, observation = pinned_read(root/relative, 65536)
        if len(content) != row["bytes"] or observation["sha256"] != row["sha256"]:
            raise ValueError("frozen source mismatch: "+str(relative))
        observations.append(observation)
    return {"freeze": freeze_observation, "files": observations}


class Harness:
    def __init__(self, evidence, deadline, reference):
        self.e, self.deadline, self.reference = evidence, deadline, reference
        self.counts = {"candidate_solves": 0, "direct_full": 0, "oracle_values": 0,
                       "vertex_support_calls": 0, "augmentation_attempts": 0,
                       "augmentation_successes": 0, "expected_rejections": 0}
        self.oracle_rows, self.direct_rows, self.solve_summaries = [], [], []
        self.e.state.update(counts=self.counts, direct_rows=self.direct_rows,
                            solve_summaries=self.solve_summaries)

    def attempt(self, key):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("fixed alpha qualification scientific deadline")
        if self.counts[key] >= LIMITS[key]:
            raise RuntimeError("fixed alpha qualification cap: "+key)
        self.counts[key] += 1

    def check(self, case, name, passed, observed=None):
        self.e.check(case, name, passed, observed)

    def augment(self, profile, value, label, solved=True, seed=1.0):
        self.attempt("augmentation_attempts")
        answer = (augment_solve if solved else augment_full)(profile, value, forward_id=label, cotangent=seed)
        self.counts["augmentation_successes"] += 1
        return answer

    def direct(self, profile, policy, label):
        self.attempt("direct_full")
        work = Work(1, self.deadline)
        record = {"label": label, "profile": profile.binding(), "complete": False}
        self.direct_rows.append(record)
        try:
            record["point"] = full(profile, policy, work)
            record["augmentation"] = self.augment(profile, record["point"], label, solved=False)
            record["complete"] = True
            return record
        finally:
            record["work"] = dict(work.state)

    def optimize(self, profile, label):
        self.attempt("candidate_solves")
        index, started = self.counts["candidate_solves"]-1, time.monotonic()
        record = {"label": label, "profile": profile.binding(), "complete": False}
        self.solve_summaries.append(record)
        actual, primary = None, None
        try:
            actual = solve(profile, self.deadline)
            record.update(status=actual["status"], complete=actual["complete"], counts=actual["counts"],
                          first_error=actual["first_error"], final_gate=actual.get("final_gate"))
        except BaseException as error:
            primary = error
            record["unexpected_error"] = {"type": type(error).__name__, "message": str(error),
                                          "diagnostics": getattr(error, "diagnostics", None)}
            raise
        finally:
            record["wall_seconds"] = time.monotonic()-started
            save(self.e, "SOLVE_%02d.json" % index, {"summary": record, "actual": actual}, primary)
        augmented = self.augment(profile, actual, label)
        return actual, augmented

    def oracle(self, profile, policy, label):
        self.attempt("oracle_values")
        oracle = self.reference.Oracle(profile, maximum=1, deadline=self.deadline)
        record = {"label": label, "profile": profile.binding(), "complete": False}
        self.oracle_rows.append(record)
        try:
            record["result"] = oracle.evaluate(policy, label)
            record["complete"] = True
            return record["result"]
        finally:
            record.update(counts=dict(oracle.counts), current=oracle.current, rows=oracle.rows)

    def support(self, point):
        self.attempt("vertex_support_calls")
        result = self.reference.vertex_support(point["gradient"])
        result["independent_gap"] = result["support"]-math.fsum(
            point["gradient"][j][i]*point["policy"][j][i] for j in range(5) for i in range(4))
        return result


def save(evidence, name, value, primary=None):
    try:
        evidence.write(name, value)
    except BaseException as error:
        evidence.error(error, "save:"+name, cleanup=primary is not None)
        if primary is None:
            raise


def run_case(h, name, body):
    index = len(h.e.state["cases"])
    case = {"name": name, "complete": False, "checks": [], "observations": {}}
    h.e.state["cases"].append(case)
    h.e.state["current_case"] = name
    primary = None
    try:
        body(case)
        case["complete"] = True
    except BaseException as error:
        primary = error
        h.e.error(error, name)
        raise
    finally:
        save(h.e, "CASE_%02d.json" % index, case, primary)


def point_joins(h, case, point, independent, support, prefix):
    value_error = point["value"]-independent["value"]
    gradient_error = max(abs(a-b) for row, other in zip(point["gradient"], independent["gradient"])
                         for a, b in zip(row, other))
    h.check(case, prefix+"value", abs(value_error) <= TOLERANCE["value"], value_error)
    h.check(case, prefix+"full20_gradient", gradient_error <= TOLERANCE["full_gradient"], gradient_error)
    gap_error = point["gamma_full"]-support["independent_gap"]
    h.check(case, prefix+"629_vertex_gap", abs(gap_error) <= TOLERANCE["gap_join"], gap_error)


def fixed_case(h, profile, fixed, independent, support, field, coordinate):
    def body(case):
        if field == "initial" and coordinate == 0:
            point_joins(h, case, fixed["point"], independent, support, "base_")
        items = []
        case["observations"].update(field=field, coordinate=coordinate, step=FIXED_H, queries=items)
        for delta in (FIXED_H, -FIXED_H, FIXED_H/2, -FIXED_H/2):
            changed = perturb(profile, field, coordinate, delta)
            row = h.oracle(changed, FIXED_POLICY, case["name"]+":"+str(delta))
            items.append({"delta": delta, "value": row["value"]})
        coarse = (items[0]["value"]-items[1]["value"])/(2*FIXED_H)
        fine = (items[2]["value"]-items[3]["value"])/FIXED_H
        extrapolated = (4*fine-coarse)/3
        key = "initial_gradient" if field == "initial" else "alpha_gradient"
        analytic = fixed["augmentation"][key][coordinate]
        error = analytic-extrapolated
        limit = TOLERANCE["fixed_partial_absolute"]+TOLERANCE["fixed_partial_relative"]*abs(analytic)
        case["observations"].update(coarse=coarse, fine=fine, richardson=extrapolated,
                                    analytic=analytic, error=error, acceptance_limit=limit)
        h.check(case, "independent_fixed_control_partial", abs(error) <= limit, error)
    run_case(h, "fixed_"+field+"_"+str(coordinate), body)


def envelope_case(h, profile, base, base_aug, base_oracle, base_support, coordinate):
    def body(case):
        if coordinate == 0:
            point_joins(h, case, base["final"], base_oracle, base_support, "base_opt_")
        items = []
        case["observations"].update(coordinate=coordinate, step=ENVELOPE_H, queries=items)
        for delta in (ENVELOPE_H, -ENVELOPE_H, ENVELOPE_H/2, -ENVELOPE_H/2):
            changed = perturb(profile, "alpha", coordinate, delta)
            actual, augmented = h.optimize(changed, case["name"]+":"+str(delta))
            point = actual["final"]
            item = {"delta": delta, "augmentation": augmented, "gamma_full": point["gamma_full"],
                    "candidate_value": point["value"], "complete": False}
            items.append(item)
            oracle = h.oracle(changed, point["policy"], case["name"]+":oracle:"+str(delta))
            support = h.support(point)
            item.update(oracle_value=oracle["value"], vertex_support=support, complete=True)
            point_joins(h, case, point, oracle, support, "delta_"+str(delta)+"_")
        coarse = (items[0]["oracle_value"]-items[1]["oracle_value"])/(2*ENVELOPE_H)
        fine = (items[2]["oracle_value"]-items[3]["oracle_value"])/ENVELOPE_H
        extrapolated = 2*fine-coarse
        analytic = base_aug["alpha_gradient"][coordinate]
        error = analytic-extrapolated
        limit = TOLERANCE["envelope_partial_absolute"]+TOLERANCE["envelope_partial_relative"]*abs(analytic)
        case["observations"].update(coarse=coarse, fine=fine, extrapolated=extrapolated,
                                    analytic=analytic, error=error, acceptance_limit=limit,
                                    extrapolation_scope="observed C1 diagnostic, no guaranteed asymptotic order")
        h.check(case, "observed_reoptimized_alpha_partial", abs(error) <= limit, error)
    run_case(h, "envelope_alpha_"+str(coordinate), body)


def endpoint_case(h):
    def body(case):
        profile = endpoint_profile()
        direct = h.direct(profile, ENDPOINT_POLICY, "endpoint_fixed")
        case["observations"]["direct"] = direct
        oracle = h.oracle(profile, ENDPOINT_POLICY, "endpoint_base")
        support = h.support(direct["point"])
        point_joins(h, case, direct["point"], oracle, support, "endpoint_")
        augmented = direct["augmentation"]
        h.check(case, "alpha_at_state_L_is_zero", augmented["alpha_gradient"][0] == 0.0,
                augmented["alpha_gradient"][0])
        h.check(case, "alpha_at_state_zero_is_zero", augmented["alpha_gradient"][1] == 0.0,
                augmented["alpha_gradient"][1])
        h.check(case, "omitted_denominator_is_detectably_wrong",
                augmented["omitted_denominator_alpha_gradient"][0] < 0.0,
                augmented["omitted_denominator_alpha_gradient"][0])
        queries = []
        case["observations"]["queries"] = queries
        for delta in (FIXED_H, -FIXED_H):
            changed = perturb(profile, "alpha", 0, delta)
            row = h.oracle(changed, ENDPOINT_POLICY, "endpoint_alpha:"+str(delta))
            queries.append({"delta": delta, "value": row["value"]})
        difference = (queries[0]["value"]-queries[1]["value"])/(2*FIXED_H)
        h.check(case, "independent_endpoint_alpha_zero", abs(difference) <= TOLERANCE["fixed_partial_absolute"], difference)
    run_case(h, "normalization_endpoint_and_missing_denominator", body)


def rejection_case(h, profile, base):
    def body(case):
        rows = []
        case["observations"]["rejections"] = rows
        for name in REJECTION_NAMES:
            changed, p = deepcopy(base), profile
            point = changed["final"]
            if name == "profile_binding":
                p = perturb(profile, "alpha", 0, 2**-8)
            elif name == "atom_order":
                point["atom_values"][0] += .125
            elif name == "root_residual":
                point["outer_root"] = [point["value"], .125, 0]
            elif name == "late_slope":
                point["late_slopes"][0] = 0.0
            elif name == "state_binding":
                point["first_state"][0] += .125
            elif name == "initial_gradient_join":
                point["gradient"][0][0] += .125
            record = {"name": name, "rejected": False}
            rows.append(record)
            try:
                record["unexpected_acceptance"] = h.augment(p, changed, "reject/"+name)
            except ValueError as error:
                h.attempt("expected_rejections")
                record.update(rejected=True, error={"type": type(error).__name__, "message": str(error),
                                                    "diagnostics": getattr(error, "diagnostics", None)})
            h.check(case, name+"_rejected", record["rejected"], record)
            if name == "root_residual" and record["rejected"]:
                progress = record["error"]["diagnostics"]["adapter"]
                h.check(case, "root_residual_before_derivative_work",
                        progress["normalizer_completions"] == progress["curve_partial_completions"] == 0,
                        progress)
    run_case(h, "six_same_forward_binding_rejections", body)


def seeded_case(h, profile, base, original_aug):
    def body(case):
        before = canonical(base)
        rows = []
        case["observations"]["seeds"] = rows
        for index, seed in enumerate(SEEDS):
            result = h.augment(profile, base, "seed/"+str(index), seed=seed)
            rows.append({"seed": seed, "result": deepcopy(result)})
            for key, source in (("initial", "initial_gradient"), ("alpha", "alpha_gradient"),
                                ("omitted_denominator_alpha", "omitted_denominator_alpha_gradient")):
                expected = [seed*v for v in original_aug[source]]
                h.check(case, str(seed)+":"+key, result["seeded"][key] == expected,
                        {"actual": result["seeded"][key], "expected": expected})
            h.check(case, str(seed)+":no_new_evaluation",
                    all(result["counts"][k] == 0 for k in ("new_solves", "new_full_evaluations",
                                                           "new_implicit_roots", "model_forward_backward")), result["counts"])
            result["binding"]["point"]["policy"][0][0] = -123.0
            result["same_forward"]["atom_values"][0] = 321.0
            h.check(case, str(seed)+":returned_report_isolated", canonical(base) == before)
        h.check(case, "original_augmentation_not_aliased", original_aug["same_forward"]["policy"][0][0] >= 0)
    run_case(h, "seed_linearity_and_report_isolation", body)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    deadline = started+LIMITS["scientific_seconds"]
    evidence = Evidence(args.output, LIMITS)
    evidence.state.update(schema="ndu.alpha-state-qualification.v1", old_menu_replays=0,
                          learned_encoder_forward_backward=0, native_account_claim=False,
                          all_results_observed_f64=True, allowlist=output_names())
    root = Path(__file__).resolve().parent
    harness = None
    try:
        evidence.write("INTENT.json", {"limits": LIMITS, "tolerances": TOLERANCE, "arguments": vars(args),
                                      "entry": "alpha_qualify", "fixed_h": FIXED_H, "envelope_h": ENVELOPE_H})
        evidence.state["source_before"] = verify_sources(Path(args.source_freeze), args.freeze_sha256, root)
        from multitarget_control import reference
        import numpy
        import scipy
        evidence.state["dependencies"] = {"numpy": numpy.__version__, "scipy": scipy.__version__}
        harness = Harness(evidence, deadline, reference)
        profile = base_profile()
        evidence.write("PROFILES.json", {"base": profile.binding(), "endpoint": endpoint_profile().binding(),
                                         "fixed_policy": FIXED_POLICY, "endpoint_policy": ENDPOINT_POLICY,
                                         "seeds": SEEDS, "rejections": REJECTION_NAMES})
        fixed = harness.direct(profile, FIXED_POLICY, "fixed_control")
        independent = harness.oracle(profile, FIXED_POLICY, "fixed_control_base")
        fixed_support = harness.support(fixed["point"])
        base, augmented = harness.optimize(profile, "base_optimum")
        base_oracle = harness.oracle(profile, base["final"]["policy"], "base_optimum_value")
        base_support = harness.support(base["final"])
        evidence.write("SETUP.json", {"fixed": fixed, "fixed_oracle": independent,
                                      "fixed_support": fixed_support, "optimized_augmentation": augmented,
                                      "optimized_oracle": base_oracle, "optimized_support": base_support})
        for field in ("initial", "alpha"):
            for coordinate in range(4):
                fixed_case(harness, profile, fixed, independent, fixed_support, field, coordinate)
        for coordinate in range(4):
            envelope_case(harness, profile, base, augmented, base_oracle, base_support, coordinate)
        endpoint_case(harness)
        rejection_case(harness, profile, base)
        seeded_case(harness, profile, base, augmented)
        required = {name: LIMITS[name] for name in ("candidate_solves", "direct_full", "oracle_values",
                    "vertex_support_calls", "augmentation_attempts", "expected_rejections")}
        required["augmentation_successes"] = LIMITS["expected_augmentation_successes"]
        if harness.counts != required or len(evidence.state["cases"]) != LIMITS["all_cases"]:
            raise AssertionError("fixed alpha qualification inventory mismatch")
        evidence.state["current_case"] = None
        evidence.state["complete"] = all(case["complete"] for case in evidence.state["cases"])
    except BaseException as error:
        evidence.error(error, "entry")
    finally:
        if harness is not None:
            try:
                evidence.write("ORACLE_LOG.json", {"queries": harness.oracle_rows,
                    "implicit_root_attempts": sum(r["counts"]["implicit_brent_attempts"] for r in harness.oracle_rows),
                    "implicit_residual_calls": sum(r["counts"]["implicit_residual_calls"] for r in harness.oracle_rows)})
            except BaseException as error:
                evidence.error(error, "oracle_log", cleanup=evidence.state["first_error"] is not None)
        try:
            evidence.state["source_after"] = verify_sources(Path(args.source_freeze), args.freeze_sha256, root)
            if evidence.state.get("source_before") != evidence.state["source_after"]:
                raise ValueError("source physical identity changed during new qualification")
        except BaseException as error:
            evidence.error(error, "source_after", cleanup=evidence.state["first_error"] is not None)
        evidence.state["wall_seconds"] = time.monotonic()-started
        observed_names = [row["filename"] for row in evidence.files]+["RESULT.json"]
        inventory_ok = (len(observed_names) == len(set(observed_names))
                        and set(observed_names) <= set(output_names()))
        if evidence.state["complete"]:
            inventory_ok = inventory_ok and set(observed_names) == set(output_names())
        if not inventory_ok:
            evidence.error(AssertionError("fixed output inventory mismatch"), "output_inventory")
        evidence.state["all_checks_pass"] = all(check["pass"] for case in evidence.state["cases"] for check in case["checks"])
        evidence.state["passed"] = (evidence.state["complete"] and evidence.state["all_checks_pass"]
                                     and evidence.state["first_error"] is None and not evidence.state["cleanup_errors"])
        evidence.state["artifacts"] = list(evidence.files)
        evidence.state["output_io_before_result"] = {"requested_bytes": evidence.bytes_requested,
                                                     "actual_written_bytes": evidence.bytes_written}
        try:
            info = evidence.write("RESULT.json", evidence.state, final=True)
            print(json.dumps({"complete": evidence.state["complete"], "passed": evidence.state["passed"],
                              "result": info}, separators=(",", ":")), flush=True)
        except BaseException as error:
            evidence.state["passed"] = False
            evidence.error(error, "final_output", cleanup=True)
            print(json.dumps({"complete": False, "first_error": evidence.state["first_error"],
                              "cleanup_errors": evidence.state["cleanup_errors"]}, separators=(",", ":")), flush=True)
    return 0 if evidence.state["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""New stdlib-only boundary qualification; synthetic decisions are not scientific endpoints."""
import argparse
import ast
import copy
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback
from types import SimpleNamespace


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def inventory(root):
    return {p.relative_to(root).as_posix(): identity(p) for p in sorted(root.rglob("*")) if p.is_file()}


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser()
    for name in ("root", "output", "manifest"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    args.output.mkdir(mode=0o700, exist_ok=False)
    wall, cpu, cases = time.perf_counter_ns(), time.process_time_ns(), []
    result = dict(passed=False, scope="New source boundaries only; all endpoint decisions below are synthetic.",
                  model_calls=0, reverse_API_calls=0, LP_solves=0, arrays_decoded=0, errors=[])
    before = None
    try:
        if identity(args.manifest)["sha256"] != args.manifest_sha256:
            raise ValueError("exact_source_manifest")
        before = inventory(args.root)
        if before != json.loads(args.manifest.read_bytes())["files"]:
            raise ValueError("complete_candidate_source_identity")
        sys.path.insert(0, str(args.root / "source"))
        import backtrack_math as exact
        from backtrack_inputs import load_tables
        from backtrack_state import Search, CHECKS
        from backtrack_work import Work, UNIT
        spec = importlib.util.spec_from_file_location("qualified_backtrack_control",
            args.root / "execution/backtrack_saved_control.py")
        control = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(control)
        boot = SimpleNamespace(need=exact.need, identity=identity)
        helper = SimpleNamespace(read_json=lambda path: json.loads(path.read_bytes()))
        plan = json.loads((args.root / "qualification/BACKTRACK_PLAN.json").read_bytes())
        tables, direction_sources = load_tables(args.root, lambda: None)
        frozen = control.candidate_plan(boot, args.root, helper, exact)
        expected_sources = dict(direction_sources)
        failure = dict(type="SyntheticFailure", message="injected offline boundary", traceback="synthetic fixture")

        def case(name, action):
            began, clock = time.perf_counter_ns(), time.process_time_ns()
            record = dict(name=name, passed=False, synthetic=True)
            try:
                action()
                record["passed"] = True
            except BaseException:
                record["error"] = traceback.format_exc()
            record.update(wall_ns=time.perf_counter_ns() - began, cpu_ns=time.process_time_ns() - clock)
            cases.append(record)

        def reject(action):
            try:
                action()
            except (ValueError, KeyError, TypeError, OverflowError):
                return
            raise AssertionError("boundary_was_not_rejected")

        def changed(value, key, replacement):
            result = copy.deepcopy(value)
            result[key] = replacement
            return result

        def decide(accepted):
            checks = dict.fromkeys(CHECKS, True)
            if not accepted:
                checks["actual_reference_Armijo_quarter"] = False
            return dict(checks=checks, accepted=accepted)

        def summary(proposed, low=None, quality=F(0), pixel=F(0)):
            prediction = exact.fraction(proposed["actual_directional_products"][0])
            threshold = (prediction.numerator * (1 << 160) + 4 * prediction.denominator - 1) // (4 * prediction.denominator)
            low = threshold if low is None else low
            checks = dict(root_net_CE_strict_increase=low > 0, mean_quality_nondecrease=quality >= 0,
                          mean_pixel_error_nonincrease=pixel <= 0)
            return dict(seed=proposed["seed"], rows=512,
                root_net_CE_gain=dict(lo=str(low), hi=str(low), denominator_power=160),
                mean_delta=dict(quality=exact.record(quality), pixel_error=exact.record(pixel)),
                independent_acceptance_checks=checks, accepted_for_retained_training_domain=all(checks.values()))

        def check_gate(quality=F(0), pixel=F(0), low=None, wanted=True):
            value = exact.assess(summary(tables[7103][0], low, quality, pixel), tables[7103][0])
            exact.need(value["accepted"] is wanted, "synthetic_gate_expected_result")

        def synthetic_run(chooser):
            search, trials, records, events, reservations = Search(copy.deepcopy(tables)), [], {}, [], []
            events.append(dict(event="search_admitted", schema="hepta.root-law-bias.search-event.v1",
                maximum_trials=24, maximum_new_reverse_calls=0, upstream_reverse_API_calls=4608,
                seed_order=list(exact.SEEDS), k_order=list(range(8)), schedule="k-major_then_seed_ascending"))
            while (proposed := search.next()) is not None:
                seed, k = proposed["seed"], proposed["k"]
                reservation = dict(index=len(trials), seed=seed, k=k, complete=False, reserved=copy.deepcopy(UNIT))
                records[str(seed) + "/k" + str(k) + "/RESERVATION.json"] = reservation
                events.append(dict(event="trial_reserved_before_physical_work", reservation=reservation,
                    qualified=proposed["qualified"], candidate_bias_sha256=proposed["candidate_bias_sha256"]))
                search.launched()
                decision = decide(chooser(seed, k))
                search.complete(decision, True, True)
                trials.append(dict(seed=seed, k=k, complete=True, decision=decision))
                reservations.append(dict(reservation, complete=True))
                events.append(dict(event="trial_closed_and_selected_or_rejected", seed=seed, k=k,
                    decision=decision, selected={str(s): v for s, v in search.selected.items()}))
            report = search.report()
            records["SEARCH_RESULT.json"] = report
            result = dict(trials=trials, search=report, endpoint_summaries=report["seeds"],
                          actual_work=dict(reservations=reservations, active_reservation=None))
            return result, records, events

        def control_check(fixture):
            result, records, events = fixture
            memory = SimpleNamespace(read_json=lambda path: records[path.relative_to(Path("/synthetic")).as_posix()])
            def visit(name, count, action):
                exact.need(name == "SEARCH_EVENTS.jsonl.gz" and count == len(events), "synthetic_control_stream")
                for index, event in enumerate(events):
                    action(index, event)
            return control.check_control(boot, Path("/synthetic"), result, frozen, memory, visit)

        case("all_24_saved_candidate_words", lambda: exact.need(all(len(tables[s]) == 8 and
             all(v["qualified"] and v["new_gradient_calls"] == 0 for v in tables[s]) for s in exact.SEEDS),
             "all_predeclared_candidate_words_qualified"))
        case("collector_independent_candidate_plan", lambda: exact.need(
             frozen["candidates"] == {str(s): tables[s] for s in exact.SEEDS}
             and frozen["source_bindings"] == expected_sources, "two_byte_consumers_agree"))
        proposal = tables[7103][0]
        threshold = int(summary(proposal)["root_net_CE_gain"]["lo"])
        case("armijo_ceiling_accepts", lambda: check_gate())
        case("one_interval_unit_below_armijo_rejects", lambda: check_gate(low=threshold - 1, wanted=False))
        exact_proposal = copy.deepcopy(proposal)
        exact_proposal["actual_directional_products"][0] = exact.record(F(1, 1 << 158))
        case("armijo_exact_equality_accepts", lambda: exact.need(
             exact.assess(summary(exact_proposal, low=1), exact_proposal)["accepted"], "inclusive_exact_armijo"))
        case("zero_strict_root_gain_rejects", lambda: check_gate(low=0, wanted=False))
        case("negative_quality_rejects", lambda: check_gate(quality=F(-1, 1 << 100), wanted=False))
        case("positive_pixel_error_rejects", lambda: check_gate(pixel=F(1, 1 << 100), wanted=False))
        case("improved_quality_and_pixel_accepts", lambda: check_gate(quality=F(1), pixel=F(-1)))
        bad_summary = summary(proposal)
        bad_summary["root_net_CE_gain"]["hi"] = str(threshold - 1)
        case("reversed_CE_interval_rejected", lambda: reject(lambda: exact.assess(bad_summary, proposal)))
        case("contradictory_original_gate_rejected", lambda: reject(lambda: exact.assess(
             changed(summary(proposal), "accepted_for_retained_training_domain", False), proposal)))
        case("unqualified_candidate_not_evaluated", lambda: reject(lambda: exact.assess(
             summary(proposal), changed(proposal, "qualified", False))))
        for name, value in (("zero_denominator", {"numerator_hex": "0x1", "denominator_hex": "0x0"}),
                            ("negative_denominator", {"numerator_hex": "0x1", "denominator_hex": "-0x1"}),
                            ("noncanonical_fraction", {"numerator_hex": "0x01", "denominator_hex": "0x1"}),
                            ("extra_fraction_field", {"numerator_hex": "0x1", "denominator_hex": "0x1", "x": 0})):
            case(name, lambda v=value: reject(lambda: exact.fraction(v)))
        certificate = helper.read_json(args.root / "fixed_directions/CERTIFICATE_9301.json")
        malformed = copy.deepcopy(certificate)
        malformed["input"]["original_stored_declared_margin_feasible"] = True
        case("original_9301_failure_preserved", lambda: reject(lambda: exact.admit(malformed)))
        admitted = exact.admit(certificate)
        for name, k in (("negative_k_rejected", -1), ("ninth_step_rejected", 8), ("boolean_k_rejected", True)):
            case(name, lambda v=k: reject(lambda: exact.candidate(admitted, v)))
        case("nonfinite_bias_rejected", lambda: reject(lambda: exact.bias(["inf"] + proposal["original_bias_hex"][1:])))
        case("wrong_bias_dimension_rejected", lambda: reject(lambda: exact.bias(proposal["original_bias_hex"][:-1])))
        saved = helper.read_json(args.root / "fixed_directions/CANDIDATES_7103.json")["checks"][0]
        altered = copy.deepcopy(saved)
        altered["bias_hex"][0] = proposal["original_bias_hex"][0]
        case("altered_candidate_word_rejected", lambda: reject(lambda: exact.match_saved(proposal, altered)))
        case("altered_saved_armijo_threshold_rejected", lambda: reject(lambda: exact.match_saved(
             proposal, changed(saved, "armijo_reference_threshold", exact.record(F(0))))))
        complete = synthetic_run(lambda s, k: {7103: 2, 8207: 7, 9301: 0}[s] == k)
        case("first_acceptance_and_step_major_order", lambda: exact.need(
             control_check(complete) == {"7103": True, "8207": True, "9301": True}
             and [(t["seed"], t["k"]) for t in complete[0]["trials"]] ==
             [(7103, 0), (8207, 0), (9301, 0), (7103, 1), (8207, 1), (7103, 2)]
             + [(8207, k) for k in range(2, 8)], "independent_expected_first_acceptance_order"))
        rejected = synthetic_run(lambda s, k: False)
        case("all_24_actual_synthetic_rejections", lambda: exact.need(
             control_check(rejected) == dict.fromkeys(("7103", "8207", "9301"), False)
             and len(rejected[0]["trials"]) == 24
             and all(v["status"] == "all_rejected" for v in rejected[0]["search"]["seeds"].values()),
             "no_early_stop_when_all_reject"))
        case("exact_variable_inventory", lambda: exact.need(
             len(control.expected_files(complete[0]["trials"])) == 8 + 41 * len(complete[0]["trials"]),
             "all_full_trial_artifact_names"))
        altered_run = copy.deepcopy(complete)
        altered_run[0]["trials"].append(copy.deepcopy(altered_run[0]["trials"][0]))
        case("post_acceptance_extra_trial_rejected", lambda: reject(lambda: control_check(altered_run)))
        missing = copy.deepcopy(complete)
        missing[1].pop("7103/k0/RESERVATION.json")
        case("missing_durable_reservation_rejected", lambda: reject(lambda: control_check(missing)))
        swapped = copy.deepcopy(complete)
        swapped[0]["trials"][0], swapped[0]["trials"][1] = swapped[0]["trials"][1], swapped[0]["trials"][0]
        case("altered_trial_order_rejected", lambda: reject(lambda: control_check(swapped)))
        search = Search(copy.deepcopy(tables))
        case("none_failure_cannot_reopen_search", lambda: reject(lambda: search.fail(None)))
        search.next()
        case("unlaunched_completion_rejected", lambda: reject(lambda: search.complete(decide(True), True, True)))
        search.launched()
        case("unrestored_trial_cannot_commit", lambda: reject(lambda: search.complete(decide(True), False, True)))
        case("unclosed_evidence_cannot_commit", lambda: reject(lambda: search.complete(decide(True), True, False)))
        search.complete(decide(True), True, True)
        search.fail(failure)
        case("late_failure_preserves_provisional_only", lambda: exact.need(
             not search.report()["complete"] and search.report()["seeds"]["7103"]["selection_provisional"]
             and not any(r["accepted_for_retained_training_domain"] for r in search.report()["seeds"].values()),
             "failure_never_becomes_accepted_or_all_rejected"))
        case("failed_search_cannot_resume", lambda: reject(search.next))
        case("second_failure_not_rewritten", lambda: reject(lambda: search.fail(failure)))
        disqualified = copy.deepcopy(tables)
        for values in disqualified.values():
            for value in values:
                value["qualified"] = False
        algebra_only = Search(disqualified)
        case("qualification_rejection_uses_no_physical_attempt", lambda: exact.need(
             algebra_only.next() is None and algebra_only.report()["complete"]
             and algebra_only.report()["physical_attempts"] == 0, "algebra_rejects_before_physical_trial"))
        work = Work()
        case("unreserved_physical_record_rejected", lambda: reject(lambda: work.observe("witness", {})))
        work.reserve(7103, 0)
        case("second_active_reservation_rejected", lambda: reject(lambda: work.reserve(8207, 0)))
        case("new_reference_work_rejected", lambda: reject(lambda: work.observe("reference", {})))
        case("incomplete_work_cannot_finish", lambda: reject(work.finish))
        cap = Work()
        cap.reservations = [dict(seed=s, k=k, complete=True) for k in range(8) for s in exact.SEEDS]
        case("twenty_fifth_reservation_rejected", lambda: reject(lambda: cap.reserve(7103, 0)))
        case("source_AST_and_no_future_import", lambda: check_ast(args.root, exact.need))
        exact.need([c["name"] for c in cases] == plan["cases"] and all(c["passed"] for c in cases),
                   "all_frozen_boundary_cases_pass")
        exact.need(not any(n in sys.modules for n in ("torch", "numpy")) and inventory(args.root) == before,
                   "no_scientific_imports_and_source_unchanged")
        result.update(passed=True, cases=cases, source_before=before, source_after=inventory(args.root),
            exact_candidate_reconstructions=48, candidate_words_checked=24 * 64,
            source_npz_reads=0, unexposed_holdout_reads=0,
            parent_full_saved_row_closure_exercised=False, owner_or_model_dispatch_exercised=False)
    except BaseException:
        result["errors"].append(traceback.format_exc())
        result["cases"] = cases
    result.update(cpu_before_seal_ns=time.process_time_ns() - cpu, wall_before_seal_ns=time.perf_counter_ns() - wall)
    save(args.output / "RESULT.json", result)
    save(args.output / "MANIFEST.json", inventory(args.output))
    print(json.dumps(dict(passed=result["passed"], cases=len(cases), failed=[c["name"] for c in cases if not c["passed"]],
                         errors=result["errors"]), sort_keys=True))
    return 0 if result["passed"] else 1


def check_ast(root, need):
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_bytes(), filename=str(path))
        need(not any(isinstance(n, ast.ImportFrom) and n.module == "__future__" for n in ast.walk(tree)),
             "no_future_import:" + str(path))


if __name__ == "__main__":
    raise SystemExit(main())

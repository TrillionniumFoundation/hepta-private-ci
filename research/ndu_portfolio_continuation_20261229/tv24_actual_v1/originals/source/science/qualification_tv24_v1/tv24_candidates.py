"""Invoke exactly the fixed cohort once; retain originals before independent references."""
from fractions import Fraction
import time
from tv24_fixtures import InjectedCheckpointStop
from tv24_records import DriverBudget, RunDeadline, exception_record

__all__ = ["run_candidates"]


def _positive(spec, result, work, meter):
    checks = {"result_mapping": type(result) is dict}
    if not checks["result_mapping"]:
        return checks
    size, total = len(spec["counts"]), sum(spec["counts"])
    denominator = total * spec["radius"].denominator
    order = result["sorted_positions"]
    center, worst, best = (result[key] for key in
        ("center_numerators", "worst_numerators", "best_numerators"))
    checks["input_binding"] = all(result[key] == spec[key] for key in
                                  ("counts", "values", "radius", "box", "beta"))
    checks["denominator"] = (result["sample_count"] == total
        and result["denominator"] == denominator
        and result["radius_mass_numerator"] == total * spec["radius"].numerator)
    checks["stable_complete_order"] = (type(order) is tuple and len(order) == size
        and set(order) == set(range(size))
        and all((spec["values"][left], left) <= (spec["values"][right], right)
                for left, right in zip(order, order[1:])))
    checks["complete_laws"] = all(type(row) is tuple and len(row) == size
        and all(type(value) is int and 0 <= value <= denominator for value in row)
        and sum(row) == denominator for row in (center, worst, best))
    checks["center"] = center == tuple(count * spec["radius"].denominator
                                       for count in spec["counts"])
    checks["all_cdf_coordinates"] = all(
        result[key] == tuple(sum(row[index] for index in order[:prefix])
                             for prefix in range(1, size + 1))
        for row, key in ((center, "center_cdf_numerators"),
                         (worst, "worst_cdf_numerators"), (best, "best_cdf_numerators")))
    worst_l1 = sum(abs(x - p) for x, p in zip(worst, center))
    best_l1 = sum(abs(x - p) for x, p in zip(best, center))
    checks["exact_tv"] = (worst_l1 % 2 == best_l1 % 2 == 0
        and result["worst_tv_numerator"] == worst_l1 // 2
        and result["best_tv_numerator"] == best_l1 // 2
        and result["tv_denominator"] == denominator
        and Fraction(max(worst_l1, best_l1), 2 * denominator) <= spec["radius"])
    checks["completed_work"] = (work["completed"] is True
        and work["cdf_coordinates"] == work["verification_coordinates"] == size
        and work["checkpoints_attempted"] == meter["checkpoint_attempts"]
        and work["sort_assignments"] <= 2048 and work["sort_pair_decisions"] <= 1793)
    checks["scope"] = (result["scalar_F_value"] is None and result["inverse_h_value"] is None
        and result["global_dag_extrema"] is None and result["uniqueness_claimed"] is False
        and result["cross_node_rectangularity_verified"] is False
        and result["actual_observation_identity_verified"] is False
        and result["complete_joint_axis_verified"] is False
        and result["legacy_32bit_consumer_admitted"] is False
        and result["statistical_confidence"] is None
        and result["actual_host_cost"] is None and result["execution_permission"] == "DENY_ALL")
    name = spec["case_id"]
    if name == "P01":
        checks["singleton"] = center == worst == best == (denominator,)
    if name == "P02":
        checks["zero_radius"] = center == worst == best
    if name == "P03":
        checks["full_radius_axis"] = worst == (0, denominator) and best == (denominator, 0)
    if name == "P05":
        checks["middle_ties"] = order == (1, 0, 2, 3)
    if name == "P06":
        checks["all_ties"] = order == (0, 1, 2, 3)
    if name == "P08":
        mass = result["radius_mass_numerator"]
        checks["wide_intermediate"] = (denominator.bit_length() == mass.bit_length() == 104
            and (denominator + mass).bit_length() == 105
            and denominator + mass == (1 << 105) - 3 * (1 << 40))
    if name == "P09":
        checks["large_exact_order"] = (order == (1, 0)
            and all(max(abs(value.numerator).bit_length(),
                        value.denominator.bit_length()) == 4096 for value in spec["values"]))
    if name == "P10":
        checks["maximum_axis_work"] = (order == tuple(reversed(range(256)))
            and work["sort_assignments"] == 2048 and meter["checkpoint_attempts"] == 306)
    return checks


def _rejected(spec, error, work, meter, sentinel):
    name = spec["case_id"]
    checks = {"expected_exception_type": type(error).__name__ == spec["expected"]}
    if name == "R14":
        checks["work_untouched"] = work == {"occupied": 1}
        checks["no_uncreated_partial"] = not hasattr(error, "ndu_tv_law_work")
        checks["no_checkpoint"] = meter["checkpoint_attempts"] == 0
        return checks
    checks["same_caller_work"] = getattr(error, "ndu_tv_law_work", None) is work
    checks["not_completed"] = work.get("completed") is False
    checks["actual_checkpoint_count"] = (
        work.get("checkpoints_attempted") == meter["checkpoint_attempts"])
    if name in ("R09", "R10"):
        checks["original_injected_exception"] = error is sentinel
        checks["exact_stop_count"] = meter["checkpoint_attempts"] == spec["stop_at"]
    if name == "R09":
        checks["early_partial"] = work["stage"] == "admission" and work["counts_admitted"] == 0
    elif name == "R10":
        checks["late_partial"] = (work["stage"] == "return"
            and work["cdf_coordinates"] == work["verification_coordinates"] == 4
            and work["worst_tv_numerator"] is not None)
    elif name == "R02":
        checks["charged_prefix"] = (work["total_count"] == (1 << 40) + 1
            and work["counts_admitted"] == 2 and work["values_admitted"] == 1)
    elif name == "R01":
        checks["zero_history"] = (work["total_count"] == 0
            and work["counts_admitted"] == 2 and work["sort_completed"] is False)
    elif name in ("R11", "R12"):
        checks["early_axis_rejection"] = work["counts_admitted"] == 0
    elif name in ("R06", "R13"):
        checks["value_rejection"] = work["counts_admitted"] == 1 and work["values_admitted"] == 0
    return checks


def run_candidates(specs, core, writer, clock, context):
    ledger = dict(public_calls=0, returned=0, raised=0, passed=0,
                  checkpoint_attempts=0, frozen_public_cap=24, frozen_checkpoint_cap=7344)
    context["candidate_ledger"] = ledger
    cases = []
    for spec in specs:
        clock.check()
        name = spec["case_id"]
        work = dict(spec["initial_work"])
        meter = dict(checkpoint_attempts=0)
        sentinel = (InjectedCheckpointStop("fixed " + name + " checkpoint stop")
                    if spec["stop_at"] is not None else None)
        active = dict(case_id=name, specification=spec, work=work, meter=meter,
                      result=None, error=None, checks=None, call_started=False)
        context["active_candidate"] = active
        intent = writer.save(name + "_INTENT.json", dict(
            schema="hepta.tv24.candidate-intent.v1", specification=spec,
            public_calls_before=ledger["public_calls"], initial_work=dict(work),
            shared_deadline_ns=clock.deadline_ns))

        def checkpoint():
            meter["checkpoint_attempts"] += 1
            ledger["checkpoint_attempts"] += 1
            clock.check()
            if meter["checkpoint_attempts"] > 306 or ledger["checkpoint_attempts"] > 7344:
                raise DriverBudget("fixed candidate checkpoint cap")
            if meter["checkpoint_attempts"] == spec["stop_at"]:
                raise sentinel

        error, result, started, cpu_started = None, None, time.monotonic_ns(), time.process_time_ns()
        clock.check()
        if ledger["public_calls"] >= 24:
            raise DriverBudget("fixed candidate public-call cap")
        active["call_started"] = True
        try:
            ledger["public_calls"] += 1
            result = core.extremal_joint_laws(spec["counts"], spec["values"],
                radius=spec["radius"], box=spec["box"], beta=spec["beta"],
                work=work, checkpoint=checkpoint)
            ledger["returned"] += 1
        except BaseException as caught:
            error = caught
            ledger["raised"] += 1
        active.update(result=result, error=None if error is None else exception_record(error),
                      elapsed_ns=time.monotonic_ns() - started,
                      cpu_elapsed_ns=time.process_time_ns() - cpu_started)
        if isinstance(error, (RunDeadline, DriverBudget, MemoryError, KeyboardInterrupt, SystemExit)):
            raise error
        try:
            if spec["expected"] == "RETURN":
                checks = ({"expected_return": False} if error is not None
                          else _positive(spec, result, work, meter))
            else:
                checks = ({"expected_rejection": False} if error is None
                          else _rejected(spec, error, work, meter, sentinel))
        except BaseException as check_error:
            if isinstance(check_error, (RunDeadline, MemoryError, KeyboardInterrupt, SystemExit)):
                raise
            active["check_error"] = exception_record(check_error)
            checks = {"checks_completed": False}
        active["checks"] = checks
        passed = bool(checks) and all(value is True for value in checks.values())
        active["passed"] = passed
        outcome = writer.save(name + "_OUTCOME.json", dict(
            schema="hepta.tv24.candidate-outcome.v1", **active))
        ledger["passed"] += int(passed)
        cases.append(dict(case_id=name, intent=intent, outcome=outcome, passed=passed))
        context["active_candidate"] = None
    ledger_checks = dict(public_calls=ledger["public_calls"] == 24,
        returns=ledger["returned"] == 10, rejections=ledger["raised"] == 14,
        all_cases=ledger["passed"] == 24, checkpoint_cap=ledger["checkpoint_attempts"] <= 7344)
    for row in cases:
        writer.read(row["intent"])
        writer.read(row["outcome"])
    inventory = dict(schema="hepta.tv24.candidate-seal.v1", cases=cases,
        ledger=ledger, checks=ledger_checks, passed=all(ledger_checks.values()),
        all_48_candidate_originals_read_back_before_reference_import=True,
        references_imported=False)
    seal = writer.save("CANDIDATE_SEAL.json", inventory)
    writer.read(seal)
    return inventory, seal

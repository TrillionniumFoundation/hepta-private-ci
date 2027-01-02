"""Reference orchestration; called only after all candidate originals are sealed."""
from fractions import Fraction
import json
import time
from tv24_records import DriverBudget, RunDeadline, encode, exception_record

__all__ = ["run_references"]


def _checks(spec, candidate, result, work, batch_records):
    denominator = candidate["denominator"]
    worst = tuple(Fraction(value, denominator) for value in candidate["worst_numerators"])
    best = tuple(Fraction(value, denominator) for value in candidate["best_numerators"])
    center = tuple(Fraction(value, sum(spec["counts"])) for value in spec["counts"])
    worst_cdf = tuple(Fraction(value, denominator) for value in candidate["worst_cdf_numerators"])
    best_cdf = tuple(Fraction(value, denominator) for value in candidate["best_cdf_numerators"])
    checks = dict(completed=work["completed"] is True,
        stable_order=result["order"] == candidate["sorted_positions"],
        candidate_feasible=all(sum(law, Fraction(0)) == 1 and min(law) >= 0
            and sum((abs(x - p) for x, p in zip(law, center)), Fraction(0)) / 2
                <= spec["radius"] for law in (worst, best)),
        no_nonlinear_vertex_claim=result["nonlinear_F_evaluated"] is False)
    if spec["case_id"] == "P10":
        checks.update(independent_laws=(result["worst"] == worst and result["best"] == best),
            every_prefix=(result["worst_cdf"] == worst_cdf and result["best_cdf"] == best_cdf),
            complete_moves=(work["completed_moves"] == len(work["moves"]) == 510),
            exact_reference_checkpoint_count=work["checkpoints_attempted"] == 514)
    else:
        groups = {1: 1, 2: 4, 3: 36, 4: 816}[len(spec["counts"])]
        checks.update(every_linear_prefix=(result["maximum_cdf"] == worst_cdf
                                          and result["minimum_cdf"] == best_cdf),
            all_active_sets=(work["groups_attempted"] == work["groups_completed"]
                             == result["active_sets"] == batch_records == groups),
            all_vertices=(result["vertex_count"] == len(work["vertices"]) > 0),
            no_pending_groups=not work["pending_records"],
            linear_extrema_only=result["linear_prefix_extrema_only"] is True)
    return checks


def run_references(inventory, vertex, transport, writer, clock, context):
    ledger = dict(public_calls=0, returned=0, passed=0, checkpoint_attempts=0,
                  active_sets_completed=0, transport_moves_completed=0,
                  emitted_batch_attempts=0, emitted_batches_saved=0)
    context["reference_ledger"] = ledger
    records = []
    for case in inventory["cases"][:10]:
        clock.check()
        candidate_original = writer.read(case["outcome"])
        spec = writer.read(case["intent"])["specification"]
        if (not candidate_original["passed"] or candidate_original["case_id"] != spec["case_id"]
                or candidate_original["specification"] != spec):
            raise AssertionError("reference binds exact saved candidate and input")
        name, candidate = spec["case_id"], candidate_original["result"]
        work, meter, batches = {}, dict(checkpoint_attempts=0), []
        active = dict(case_id=name, specification=spec, candidate=case["outcome"],
            partial_work=work, meter=meter, batches=batches, result=None,
            error=None, checks=None, call_started=False)
        context["active_reference"] = active

        def checkpoint():
            meter["checkpoint_attempts"] += 1
            ledger["checkpoint_attempts"] += 1
            clock.check()
            if ledger["checkpoint_attempts"] > 10534:
                raise DriverBudget("fixed complete-reference checkpoint cap")

        def emit(items):
            if not 1 <= len(items) <= 64 or len(batches) >= 13:
                raise DriverBudget("fixed active-set record batch cap")
            for item in items:
                size = len(json.dumps(encode(item), sort_keys=True, ensure_ascii=True,
                    allow_nan=False, separators=(",", ":")).encode("utf-8"))
                if size > 1600:
                    raise DriverBudget("proved per-active-set original byte cap")
            ledger["emitted_batch_attempts"] += 1
            pin = writer.save(name + "_VERTICES_%02d.json" % len(batches), dict(
                schema="hepta.tv24.active-set-batch.v1", case_id=name,
                ordinal=len(batches), records=items))
            batches.append(pin)
            ledger["emitted_batches_saved"] += 1

        kwargs = dict(work=work, checkpoint=checkpoint)
        if name == "P10":
            function = transport.transport_reference
        else:
            function = vertex.vertex_cdf_reference
            kwargs["emit"] = emit
        intent = writer.save(name + "_REFERENCE_INTENT.json", dict(
            schema="hepta.tv24.reference-intent.v1", specification=spec,
            candidate=case["outcome"], public_calls_before=ledger["public_calls"],
            shared_deadline_ns=clock.deadline_ns,
            algorithm="greedy-mass-transfer" if name == "P10" else "complete-active-set-polytope"))
        clock.check()
        if ledger["public_calls"] >= 10:
            raise DriverBudget("fixed reference public-call cap")
        error, result, started, cpu_started = None, None, time.monotonic_ns(), time.process_time_ns()
        active["call_started"] = True
        try:
            ledger["public_calls"] += 1
            result = function(spec["counts"], spec["values"], spec["radius"], **kwargs)
            ledger["returned"] += 1
        except BaseException as caught:
            error = caught
        active.update(result=result, error=None if error is None else exception_record(error),
            exception_work_is_original=(None if error is None else
                getattr(error, "ndu_tv_reference_work", None) is work),
            elapsed_ns=time.monotonic_ns() - started,
            cpu_elapsed_ns=time.process_time_ns() - cpu_started)
        if error is not None:
            if (writer.first_error is None
                    and not isinstance(error, (RunDeadline, MemoryError, KeyboardInterrupt, SystemExit))):
                writer.save(name + "_REFERENCE_OUTCOME.json", dict(
                    schema="hepta.tv24.reference-outcome.v1", **active))
            raise error
        batch_records = 0
        for index, pin in enumerate(batches):
            saved = writer.read(pin)
            if saved["case_id"] != name or saved["ordinal"] != index:
                raise AssertionError("active-set original ordering")
            batch_records += len(saved["records"])
        checks = _checks(spec, candidate, result, work, batch_records)
        checks["actual_checkpoints"] = work["checkpoints_attempted"] == meter["checkpoint_attempts"]
        passed = bool(checks) and all(value is True for value in checks.values())
        active.update(checks=checks, passed=passed)
        outcome = writer.save(name + "_REFERENCE_OUTCOME.json", dict(
            schema="hepta.tv24.reference-outcome.v1", **active))
        ledger["passed"] += int(passed)
        ledger["active_sets_completed"] += work.get("groups_completed", 0)
        ledger["transport_moves_completed"] += work.get("completed_moves", 0)
        records.append(dict(case_id=name, intent=intent, outcome=outcome, batches=list(batches),
                            passed=passed))
        context["active_reference"] = None
    checks = dict(public_calls=ledger["public_calls"] == 10, all_returned=ledger["returned"] == 10,
        all_passed=ledger["passed"] == 10, all_active_sets=ledger["active_sets_completed"] == 2501,
        all_moves=ledger["transport_moves_completed"] == 510,
        all_batches=ledger["emitted_batch_attempts"] == ledger["emitted_batches_saved"] == 45,
        exact_checkpoint_total=ledger["checkpoint_attempts"] == 10534)
    return dict(schema="hepta.tv24.reference-summary.v1", records=records,
                ledger=ledger, checks=checks, passed=all(checks.values()))

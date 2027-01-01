"""Exactly32 calls; retain all originals before any semantic reader or oracle import."""
from time import monotonic_ns
from .actions_io import raw_json, error_record
from .q_capture import encode
from .q_contract import CASE_IDS, ROW_IDS, POINT_IDS, POSITIVE_IDS
from .q_failure import Failure
from .q_work import counters


def _require(ok, name):
    if not ok:
        raise AssertionError(name)


def _expected(case, error, modules):
    if case.expected_exception is None:
        return error is None
    from unsmoothed_head_probability_bridge_v1.work import BridgeError, BridgeBudget
    types = {"BridgeError": BridgeError, "BridgeBudget": BridgeBudget,
        "TypeError": TypeError, "ValueError": ValueError,
        "PlannedCheckpointStop": modules[0].PlannedCheckpointStop,
        "PlannedBatchStop": modules[2].PlannedBatchStop}
    if error is None or type(error) is not types[case.expected_exception]:
        return False
    if hasattr(case, "expected_code") and case.expected_code is not None:
        if getattr(error, "code", None) != case.expected_code:
            return False
    messages = {
        "R13_nonempty_work": "fresh caller-owned work dictionary required",
        "R14_first_checkpoint": "PREDECLARED_FIRST_CHECKPOINT",
        "R15_final_checkpoint": "PREDECLARED_FINAL_CHECKPOINT",
        "R27_below_new_floor": "prediction: probability outside the declared range",
        "R28_unnormalized_complete_row": "prediction: row must already sum to one",
        "R32_batch_final_callback": "PREDECLARED_BATCH_FINAL"}
    return case.name not in messages or str(error) == messages[case.name]


def collect(store, clock, state, bundle, source):
    from .q_modules import fixtures
    from .q_admission import origins
    from categorical256_ndu_interval_v1 import interval_fixed as fixed, elementary
    clock.check()
    cases, modules, registry = fixtures(bundle, clock, state)
    _require(tuple(c.name for c in cases) == CASE_IDS, "EXACT32_CASE_ORDER")
    rows = [store.write("FIXTURE_PLAN.json", dict(ids=list(CASE_IDS),
        parent28_unchanged=True, new_batch_ids=list(CASE_IDS[-4:]),
        fixture_factories=3, candidates=32, expected_returns=11, expected_refusals=21))]
    rows.append(store.write("IMPORTS_CANDIDATE.json", origins(bundle, source, False)))
    state["library_initial"] = counters(fixed, elementary)
    rows.append(store.write("LIBRARY_BEFORE.json", state["library_initial"]))
    for ordinal, case in enumerate(cases):
        clock.check()
        operation = "row" if ordinal < 24 else "point" if ordinal < 28 else "batch"
        state["current_candidate"] = dict(id=case.name, ordinal=ordinal, operation=operation)
        prefix = "cases/" + case.name + "/"
        typed = encode(case, registry)
        inp = store.write(prefix + "INPUT.json", dict(case=typed, operation=operation,
            deadline_ns=clock.deadline_ns, source_freeze_sha256=source["freeze_sha256"]))
        before = counters(fixed, elementary)
        work = {}
        state["current_unretained_work"] = work
        entered = store.write(prefix + "ENTERED.json", dict(name=case.name, ordinal=ordinal,
            input=inp, work_before=encode(work), library_before=before,
            monotonic_ns=monotonic_ns(), reference_imported=False))
        rows.extend((inp, entered))
        failure, value, caught, returned = Failure(), None, None, False
        clock.check()
        state["candidate_attempts"] += 1
        state[operation + "_entries"] += 1
        try:
            if operation == "row":
                value = modules[0].invoke(case, work=work, checkpoint=clock.check)
            elif operation == "point":
                value = modules[1].invoke(case, deadline_ns=clock.deadline_ns)
            else:
                value = modules[2].invoke(case, work=work, checkpoint=clock.check)
            returned = True
            state["candidate_returns"] += 1
        except BaseException as error:
            caught = error
            failure.remember("candidate", error)
        try:
            after = failure.attempt("library_after", lambda: counters(fixed, elementary))
            original = failure.attempt("capture_return",
                lambda: encode(value, registry) if returned else None)
            attrs = failure.attempt("capture_exception_attributes", lambda: encode({
                name: getattr(caught, name, None) for name in
                ("optimizer_work", "optimizer_partial", "returned_evaluation")}))
            if operation == "point":
                work = (value["work"] if returned
                        else getattr(caught, "optimizer_work", None))
                state["current_unretained_work"] = work
            encoded_work = failure.attempt("capture_work", lambda: encode(work))
            failure.attempt("input_unchanged", lambda: _require(
                raw_json(encode(case, registry)) == raw_json(typed), "FIXTURE_MUTATED"))
            saved = failure.attempt("retain_return", lambda: store.write(prefix + "RETURNED.json",
                dict(name=case.name, input=inp, entered=entered, returned=returned,
                    original_return=original,
                    original_exception=None if caught is None else error_record(caught, failure.tb),
                    original_exception_attributes=attrs, library_before=before,
                    library_after=after, observed_ns=monotonic_ns(), failure=failure.record())))
            work_pin = failure.attempt("retain_work", lambda: store.write(prefix + "WORK.json",
                dict(name=case.name, operation=operation, original_work=encoded_work,
                     retained_return=saved, library_before=before, library_after=after)))
            for pin in (saved, work_pin):
                if pin is not None:
                    rows.append(pin)
            if work_pin is not None:
                state["current_unretained_work"] = None
            failure.attempt("postcall_clock", clock.check)
            matched = _expected(case, caught, modules)
            expected_primary = (caught is not None and failure.primary is caught
                and matched and not failure.secondary_seen and not failure.secondary_record_failed)
            if failure.primary is not None and not expected_primary:
                failure.raise_first()
            _require(matched and returned == (case.name in POSITIVE_IDS),
                     "FROZEN_EXPECTED_OUTCOME")
            _require(saved is not None and work_pin is not None, "COMPLETE_CASE_RETENTION")
            if caught is not None:
                state["expected_refusals"] += 1
            state["candidate_completed_ids"].append(case.name)
        except BaseException as error:
            if error is not failure.primary:
                failure.remember("case_observation", error)
            def preserve():
                state["candidate_observation_failure"] = dict(
                    name=case.name, record=None, record_unavailable=True)
                state["candidate_observation_failure"].update(
                    record=failure.record(), record_unavailable=False)
                return store.write(prefix + "OBSERVATION_FAILURE.json",
                                   state["candidate_observation_failure"])
            failure.attempt("retain_observation_failure", preserve)
            failure.raise_first()
    state["current_candidate"] = state["current_unretained_work"] = None
    state["library_final_candidate"] = counters(fixed, elementary)
    rows.append(store.write("LIBRARY_AFTER.json", state["library_final_candidate"]))
    rows.append(store.write("IMPORTS_SEALED.json", origins(bundle, source, False)))
    _require(state["candidate_attempts"] == 32 and state["candidate_returns"] == 11
        and state["expected_refusals"] == 21 and state["row_entries"] == 24
        and state["point_entries"] == 4 and state["batch_entries"] == 4, "EXACT_CANDIDATE_COUNTS")
    return rows

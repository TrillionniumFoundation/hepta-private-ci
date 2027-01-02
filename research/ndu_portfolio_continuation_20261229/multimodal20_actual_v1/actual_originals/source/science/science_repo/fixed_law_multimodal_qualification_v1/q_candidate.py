"""All twenty original public calls, captured before any reference import."""
from time import monotonic_ns
from .actions_io import raw_json, error_record
from .q_capture import encode
from .q_contract import CASE_IDS, ERRORS, WORK_KINDS
from .q_failure import Failure


def counters(fixed, elementary):
    value = {**{"fixed." + k: v for k, v in fixed.WORK.items()},
             **{"elementary." + k: v for k, v in elementary.WORK.items()}}
    names = {"fixed.integer_square_root_calls", "elementary.h_evaluations",
        "elementary.cosh_series_terms", "elementary.log_series_terms",
        "elementary.inverse_calls", "elementary.inverse_point_calls",
        "elementary.inverse_iterations"}
    if set(value) != names or any(type(v) is not int or v < 0 for v in value.values()):
        raise ValueError("LIBRARY_COUNTER_SCHEMA")
    return value


def delta(before, after):
    if set(before) != set(after) or any(after[k] < before[k] for k in before):
        raise ValueError("LIBRARY_COUNTER_RESET")
    return {k: after[k] - before[k] for k in before}


def check_work(work, observed, limit, deadline):
    if type(work) is not dict:
        raise ValueError("MISSING_ORIGINAL_WORK")
    for key in ("reserved_units", "attempted_units", "reservation_limit",
                "metered_entries", "elapsed_ns", "deadline_ns"):
        if type(work.get(key)) is not int or work[key] < 0:
            raise ValueError("WORK_INTEGER")
    if (work["reservation_limit"] != limit or work["deadline_ns"] != deadline
            or not work["reserved_units"] <= limit
            or work["attempted_units"] < work["reserved_units"]):
        raise ValueError("WORK_LIMIT_OR_DEADLINE")
    kinds, library = work["by_kind"], work["library_observed"]
    if (type(kinds) is not dict or not set(kinds) <= WORK_KINDS
            or any(type(v) is not int or v < 0 for v in kinds.values())
            or sum(kinds.values()) != work["reserved_units"]
            or type(library) is not dict or set(library) - set(observed)
            or any(type(v) is not int or v < 0 for v in library.values())
            or any(library.get(k, 0) != v for k, v in observed.items())):
        raise ValueError("WORK_OBSERVED_CROSSLINK")
    if type(work["expired"]) is not bool or type(work["secondary_types"]) is not tuple:
        raise ValueError("WORK_FLAGS")


def collect(store, clock, state, bundle, source):
    clock.check()
    from fixed_law_multimodal_optimizer_v2 import contract
    from . import fixtures
    from categorical256_ndu_interval_v1 import interval_fixed as fixed, elementary
    from .q_admission import origins
    registry = {fixtures.Case: "Case", contract.Problem: "Problem",
        contract.Modality: "Modality", contract.JointLogLeaf: "JointLogLeaf",
        contract.ChanceNode: "ChanceNode", contract.PaidSupport: "PaidSupport"}
    clock.check()
    state["fixture_factory_attempts"] += 1
    declared = fixtures.cases()
    state["fixture_factory_returns"] += 1
    if type(declared) is not tuple or tuple(c.name for c in declared) != CASE_IDS:
        raise ValueError("FIXED_CASE_SET")
    rows = [store.write("FIXTURES.json", encode(declared, registry))]
    rows.append(store.write("IMPORTS_CANDIDATE.json", origins(bundle, source, False)))
    initial = counters(fixed, elementary)
    state["library_initial"] = initial
    expected_types = {"ValueError": ValueError, "TypeError": TypeError}
    for ordinal, case in enumerate(declared):
        clock.check()
        state["current_candidate"] = case.name
        prefix = "cases/" + case.name + "/"
        typed = encode(case, registry)
        public_deadline = clock.deadline_ns
        inp = store.write(prefix + "INPUT.json", dict(case=typed,
            deadline_ns=public_deadline, operation=case.operation,
            tolerance=["1", str(1 << 40)] if case.operation == "optimize" else None,
            source_freeze_sha256=source["freeze_sha256"]))
        before = counters(fixed, elementary)
        entered = store.write(prefix + "ENTERED.json", dict(ordinal=ordinal,
            name=case.name, input=inp, library_before=before,
            monotonic_ns=monotonic_ns(), reference_imported=False))
        rows.extend((inp, entered))
        failure = Failure()
        value = error = None
        returned = False
        clock.check()
        state["candidate_attempts"] += 1
        if case.operation == "optimize":
            state["optimize_entries"] += 1
        elif case.operation == "evaluate":
            state["evaluate_at_entries"] += 1
        else:
            raise AssertionError("UNDECLARED_CASE_ENTRY")
        try:
            value = fixtures.invoke(case, deadline_ns=clock.deadline_ns)
            returned = True
            state["candidate_returns"] += 1
        except BaseException as caught:
            error = caught
            failure.remember("candidate", caught)
        try:
            after = failure.attempt("library_after", lambda: counters(fixed, elementary))
            original = failure.attempt("capture_return", lambda: encode(value) if returned else None)
            attrs = failure.attempt("capture_exception_attributes", lambda: encode({
                name: getattr(error, name, None) for name in
                ("optimizer_work", "optimizer_partial", "returned_evaluation")}) if error else None)
            failure.attempt("input_unchanged", lambda: _same(
                raw_json(encode(case, registry)), raw_json(typed), "FIXTURE_MUTATION"))
            def retain_return():
                record = dict(name=case.name, input=inp, entered=entered,
                    returned=returned, original_return=original,
                    original_exception=None if error is None else error_record(error, error.__traceback__),
                    original_exception_attributes=attrs, library_before=before,
                    library_after=after, observed_ns=monotonic_ns(), failure=failure.record())
                return store.write(prefix + "RETURNED.json", record)
            retained = failure.attempt("retain_return", retain_return)
            if retained is not None:
                rows.append(retained)
            failure.attempt("postcall_phase", clock.check)
            matched = False
            if ordinal >= 10 and error is not None:
                kind, message = ERRORS[ordinal - 10]
                matched = type(error) is expected_types[kind] and str(error) == message
            accepted_primary = (error is not None and failure.primary is error
                                and matched and not failure.secondary_seen)
            if failure.primary is not None and not accepted_primary:
                failure.raise_first()
            if retained is None:
                failure.raise_first()
                raise RuntimeError("CANDIDATE_RETENTION_FAILED")
            if ordinal >= 10 and not matched:
                raise AssertionError("EXPECTED_REFUSAL_RETURNED")
            if ordinal < 10 and not returned:
                failure.raise_first()
            observed = delta(before, after)
            work = value["work"] if returned else getattr(error, "optimizer_work", None)
            check_work(work, observed, case.operation_limit, public_deadline)
            if ordinal >= 10:
                if any(observed.values()) or work["by_kind"].get("range_reduction", 0):
                    raise AssertionError("REFUSAL_PERFORMED_NUMERIC_WORK")
                state["expected_refusals"] += 1
            elif case.name == "P10_reservation_stop":
                if (value["status"] != "RESERVATION_LIMIT" or value["completed_evaluations"] != 0
                        or any(observed.values()) or work["reserved_units"] != 27
                        or work["attempted_units"] != 155 or work["metered_entries"] != 28
                        or work["by_kind"].get("evaluation_attempt", 0) != 0):
                    raise AssertionError("PRE_EVALUATION_RESERVATION_BOUNDARY")
            if work["expired"]:
                raise AssertionError("UNEXPECTED_EXPIRED_WORK")
            rows.append(store.write(prefix + "CHECK.json", dict(name=case.name,
                passed=True, expected_refusal=matched, library_delta=observed,
                work=encode(work), entered_ordinal=ordinal)))
            state["candidate_completed_ids"].append(case.name)
        except BaseException as observation:
            if observation is not failure.primary:
                failure.remember("case_observation", observation)
            def retain_failure_state():
                state["candidate_observation_failure"] = dict(
                    name=case.name, ordinal=ordinal, record=None,
                    record_unavailable=True)
                snapshot = failure.record()
                state["candidate_observation_failure"].update(
                    record=snapshot, record_unavailable=False)
            failure.attempt("case_failure_state", retain_failure_state)
            failure.raise_first()
    state["library_final_candidate"] = counters(fixed, elementary)
    if (state["candidate_attempts"] != 20 or state["candidate_returns"] != 10
            or state["expected_refusals"] != 10 or state["optimize_entries"] != 3
            or state["evaluate_at_entries"] != 17):
        raise AssertionError("CANDIDATE_COUNTS")
    return rows


def _same(left, right, message):
    if left != right:
        raise AssertionError(message)

"""One genuine public invocation per fixed case, with retained typed originals."""

from time import monotonic_ns

from approximate_inner_gap_v1 import GapDeadline, GapError, GapResult, GapWork, compute_gap, record_bytes
from .capture_input import returned_record, typed_input
from .fixtures import EXPECTED_FAILURES, POSITIVE_IDS, fixture
from .support import Failure


class FinalCheckpointError(RuntimeError):
    pass


def capture_case(case_id, store, phase, state, event):
    state["fixture_attempts"] += 1
    value = fixture(case_id)
    state["fixture_returns"] += 1
    captured = typed_input(value)
    store.json(f"cases/{case_id}/INPUT.json", captured)
    local = Failure()
    state["case_failures"][case_id] = local
    def checkpoint(stage):
        phase.check()
        if case_id == "R12" and stage == "final":
            raise FinalCheckpointError("fixed-final-failure")
    deadline = 0 if case_id == "R13" else min(phase.deadline_ns, monotonic_ns() + 5_000_000_000)
    work = GapWork(deadline_ns=deadline, operation_limit=30 if case_id == "R11" else 128,
                   checkpoint=checkpoint)
    state["current"] = case_id
    state["live_work"] = work
    event("candidate_enter", case_id)
    returned, result = False, None
    try:
        phase.check()
        state["dispatch_attempts"] += 1
        result = compute_gap(value, work=work)
        returned = True
    except BaseException as error:
        local.remember("candidate", error)
    error = local.primary
    if error is None:
        code = None
    elif type(error) is GapError:
        code = error.code
    elif type(error) is GapDeadline:
        code = "DEADLINE"
    elif type(error) is FinalCheckpointError:
        code = "FINAL_CALLBACK"
    else:
        code = "UNEXPECTED_EXCEPTION"
    outcome = {
        "case": case_id, "returned": returned, "code": code,
        "returned_type": None if not returned else type(result).__name__,
        "returned_matches_provisional": returned and result is work.provisional_result,
        "public_attempts": work.public_attempts, "public_returns": work.public_returns,
        "attempts": work.attempts, "completed": work.completed,
        "checkpoint_attempts": work.checkpoint_attempts,
        "checkpoint_completed": work.checkpoint_completed,
        "exception": None, "execution_permission": "DENY_ALL",
        "physical_cost": None, "calibration_coverage": None,
    }
    observation_failed = False
    def retain(stage, function):
        nonlocal observation_failed
        try:
            return function()
        except BaseException as error:
            local.remember(stage, error)
            observation_failed = True
            return None
    outcome["exception"] = retain("capture_exception", local.record)
    if returned:
        retain("save_returned", lambda: store.json(f"cases/{case_id}/RETURNED.json",
                                                    returned_record(result)))
    raw = retain("capture_work", lambda: record_bytes(work))
    if raw is not None:
        retain("save_work", lambda: store.write(f"cases/{case_id}/WORK.json", raw))
    retain("save_outcome", lambda: store.json(f"cases/{case_id}/OUTCOME.json", outcome))
    retain("candidate_exit", lambda: event("candidate_exit", case_id, {
        "returned": returned, "public_attempts": work.public_attempts,
        "public_returns": work.public_returns, "attempts": work.attempts,
        "completed": work.completed, "code": code}))
    state["cases"].append({"case": case_id, "returned": returned, "code": code,
                           "public_attempts": work.public_attempts, "public_returns": work.public_returns,
                           "attempts": work.attempts, "completed": work.completed,
                           "checkpoint_attempts": work.checkpoint_attempts,
                           "checkpoint_completed": work.checkpoint_completed})
    retain("after_case_checkpoint", phase.check)
    if observation_failed:
        local.raise_first()
    if case_id in POSITIVE_IDS:
        if not returned or type(result) is not GapResult or result is not work.provisional_result:
            if local.primary is None:
                local.remember("return_contract", ValueError("UNEXPECTED_RETURN"))
            local.raise_first()
    elif returned or code != EXPECTED_FAILURES[case_id][0]:
        if local.primary is None:
            local.remember("return_contract", ValueError("UNEXPECTED_ACCEPTANCE"))
        local.raise_first()
    state["current"] = None
    state["live_work"] = None
    return outcome

"""Eight post-seal reference calls; retain results and partial work before checks."""

from time import monotonic_ns

from .support import Failure


def call_reference(case_id, data, oracle, store, phase, state, event):
    phase.check()
    deadline = min(phase.deadline_ns, monotonic_ns() + 5_000_000_000)
    event("reference_enter", case_id, {"deadline_ns": deadline})
    state["current_reference"] = case_id
    work = {}
    state["live_reference_work"] = work
    failed = Failure()
    state["reference_failures"][case_id] = failed
    result, returned = None, False
    state["reference_attempts"] += 1
    try:
        result = oracle(data, deadline_ns=deadline, work=work)
        returned = True
        state["reference_returns"] += 1
    except BaseException as error:
        failed.remember("independent_reference", error)
    observed = failed.attempt("reference_end_clock", monotonic_ns)
    failure_record = failed.attempt("reference_exception_record", failed.record)
    record = {"case": case_id, "returned": returned, "result": result, "work": work,
              "failure": failure_record, "observed_return_ns": observed,
              "candidate_calls_added": 0, "physical_cost": None,
              "input": store.identities[f"cases/{case_id}/INPUT.json"],
              "candidate_work": store.identities[f"cases/{case_id}/WORK.json"],
              "candidate_seal": store.identities["CANDIDATE_SEAL.json"]}
    saved = failed.attempt("retain_reference", lambda: store.json(
        f"cases/{case_id}/REFERENCE.json", record))
    def deadline_check():
        phase.check()
        if observed is None or observed >= deadline:
            raise TimeoutError("REFERENCE_DEADLINE")
    failed.attempt("reference_postcheck", deadline_check)
    if not returned and failed.primary is None:
        failed.remember("reference_return", ValueError("REFERENCE_NOT_RETURNED"))
    if saved is None and failed.primary is None:
        failed.remember("reference_retention", ValueError("REFERENCE_NOT_RETAINED"))
    failed.raise_first()
    state["references"].append({"case": case_id, "steps": work["steps"],
                                "returned": True, "deadline_ns": deadline})
    state["current_reference"] = None
    state["live_reference_work"] = None
    return result

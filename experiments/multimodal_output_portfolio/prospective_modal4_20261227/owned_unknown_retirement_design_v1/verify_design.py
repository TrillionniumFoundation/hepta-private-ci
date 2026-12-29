"""Offline finite evidence/state model, no production interface or dispatcher."""
from itertools import product
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRE = ("explicit_management_authorization", "exact_current_ownership",
       "complete_exclusive_inventory", "all_originals_durable",
       "enforced_scope_fence", "exact_original_worker_stopped")
POST = ("one_attempt_durable", "official_termination_evidence",
        "complete_allocation_absence", "same_allocation_generation",
        "scope_fence_still_enforced", "exact_original_worker_stopped",
        "all_management_originals_durable", "management_normal_success")


def may_attempt(state, attempts, evidence):
    return (state == "fenced" and attempts == 0
            and set(evidence) == set(PRE)
            and all(type(evidence[k]) is bool and evidence[k] for k in PRE))


def may_accept_termination(state, attempts, old_job_state, evidence):
    return (state in ("termination_attempted", "termination_unknown")
            and attempts == 1 and old_job_state == "unknown"
            and set(evidence) == set(POST)
            and all(type(evidence[k]) is bool and evidence[k] for k in POST))


def exclusive_write(name, value):
    path = ROOT / name
    data = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    assert path.read_bytes() == data
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"path": str(path), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def main():
    checks = []
    def check(name, value):
        assert value is True, name
        checks.append({"name": name, "passed": True})

    permitted = []
    for bits in product((False, True), repeat=len(PRE)):
        evidence = dict(zip(PRE, bits))
        good = may_attempt("fenced", 0, evidence)
        check("precondition-" + "".join(map(str, map(int, bits))), good == all(bits))
        if good:
            permitted.append(evidence)
    check("exactly-one-complete-precondition-vector", len(permitted) == 1)
    full_pre = dict.fromkeys(PRE, True)
    for state in ("review_only", "termination_attempted", "termination_unknown", "termination_verified"):
        for attempts in (0, 1, 2):
            check("no-mutation-" + state + "-" + str(attempts),
                  not may_attempt(state, attempts, full_pre))
    for attempts in (1, 2):
        check("fenced-no-repeat-" + str(attempts), not may_attempt("fenced", attempts, full_pre))
    count = 0
    for bits in product((False, True), repeat=len(POST)):
        evidence = dict(zip(POST, bits))
        good = may_accept_termination("termination_unknown", 1, "unknown", evidence)
        check("postcondition-" + "".join(map(str, map(int, bits))), good == all(bits))
        count += int(good)
    check("exactly-one-complete-postcondition-vector", count == 1)
    full_post = dict.fromkeys(POST, True)
    for old in ("failed", "cancelled", "succeeded", "absent"):
        check("cannot-fabricate-original-" + old,
              not may_accept_termination("termination_unknown", 1, old, full_post))
    for unrelated in ("missing_IOPUB", "missing_status", "HTTPError", "SSH255"):
        check("unrelated-observation-cannot-authorize-" + unrelated,
              not may_accept_termination("termination_unknown", 1, "unknown", {unrelated: True}))
    for key in PRE:
        evidence = dict(full_pre); evidence[key] = 1
        check("reject-nonbool-pre-" + key, not may_attempt("fenced", 0, evidence))
    for key in POST:
        evidence = dict(full_post); evidence[key] = 1
        check("reject-nonbool-post-" + key,
              not may_accept_termination("termination_unknown", 1, "unknown", evidence))
    saved_current = dict.fromkeys(PRE, False)
    saved_current["all_originals_durable"] = True
    check("current-saved-facts-have-no-new-management-authority",
          not may_attempt("review_only", 0, saved_current))
    result = {"schema": "ndu.owned-unknown-management-design-offline.v1",
              "passed": True, "checks": checks, "check_count": len(checks),
              "precondition_vectors": 2 ** len(PRE), "postcondition_vectors": 2 ** len(POST),
              "current_actual_action_authorized": False,
              "production_executor_implemented": False,
              "remote_requests": 0, "ledger_writes": 0, "provider_or_candidate_imports": 0,
              "model_or_target_calls": 0,
              "scope": "Finite abstract evidence/state implication model only; not management implementation or evidence authenticity verification."}
    print(json.dumps(exclusive_write("OFFLINE_RESULT.json", result), sort_keys=True))


if __name__ == "__main__":
    main()

"""Once-only post-seal checks with incremental originals and bounded work."""
from time import monotonic_ns
from .q_contract import (CASE_IDS, CHECKER_SECONDS, COUNT, EXPECTED_ATTEMPTS,
                         EXPECTED_COMPLETED, POSITIVE_IDS, PRESEAL_FILES)
from .q_decode import Budget
from .q_failure import describe
from .q_io import decoded, identity
from .q_reader import check_one

def check_deadline(clock, deadline):
    clock.check()
    if monotonic_ns() >= deadline:
        raise TimeoutError("independent checker deadline")

def verify_seal(originals, clock, deadline):
    check_deadline(clock, deadline)
    raw = originals.read("CANDIDATE_SEAL.json")
    seal = decoded(raw)
    if (set(seal) != {"schema", "candidate_count", "candidate_entries", "files", "sealed_ns",
                     "reference_imported_before_seal"}
            or seal["schema"] != "floor35.candidate-seal.v1"
            or seal["candidate_count"] != COUNT
            or seal["candidate_entries"] != {"floor": 28, "adapter": 7, "old_quantizer": 0, "old_directional": 0}
            or seal["reference_imported_before_seal"] is not False
            or type(seal["sealed_ns"]) is not int):
        raise AssertionError("candidate seal contract")
    if tuple(row["path"] for row in seal["files"]) != PRESEAL_FILES:
        raise AssertionError("complete candidate seal name set")
    for row in seal["files"]:
        check_deadline(clock, deadline)
        if set(row) != {"path", "bytes", "sha256"} or identity(originals.read(row["path"])) != {
                "bytes": row["bytes"], "sha256": row["sha256"]}:
            raise AssertionError("candidate original changed after seal")
    return identity(raw), seal

def verify_candidate_events(originals):
    data = originals.read("CANDIDATE_EVENTS.jsonl")
    if not data.endswith(b"\n"):
        raise AssertionError("unterminated candidate event")
    rows = [decoded(line) for line in data.splitlines()]
    if len(rows) != 70:
        raise AssertionError("candidate event count")
    for index, case_id in enumerate(CASE_IDS):
        prefix = "cases/" + case_id + "/"
        entered = decoded(originals.read(prefix + "ENTERED.json"))
        done = decoded(originals.read(prefix + "DONE.json"))
        if rows[2 * index] != {"event": "enter", **entered} or rows[2 * index + 1] != {
                "event": "done", **done}:
            raise AssertionError("candidate event order/crosslink")
    return identity(data)

def run(originals, failure, clock):
    started = monotonic_ns()
    deadline = min(clock.deadline, started + CHECKER_SECONDS * 1_000_000_000)
    seal_id, seal = verify_seal(originals, clock, deadline)
    events = verify_candidate_events(originals)
    imported = decoded(originals.read("CHECKER_IMPORT.json"))
    if (imported["candidate_seal"] != seal_id or imported["imported_ns"] < seal["sealed_ns"]
            or imported["reference_imported_before_seal"] is not False
            or not imported["source_bound_modules"]):
        raise AssertionError("checker import must follow complete original seal")
    check_deadline(clock, deadline)
    records = []
    for ordinal, case_id in enumerate(CASE_IDS):
        check_deadline(clock, deadline)
        originals.event("CHECKER_EVENTS.jsonl", {
            "event": "enter", "case_id": case_id, "ordinal": ordinal, "candidate_seal": seal_id})
        budget = Budget(clock, deadline)
        output = None
        try:
            output = check_one(case_id, originals, budget)
        except BaseException as error:
            failure.remember("independent-check:" + case_id, error)
            output = {
                "schema": "floor35.independent-case.v1", "case_id": case_id, "passed": False,
                "failure": describe(error), "checker_steps": budget.steps,
                "checker_maximum_integer_bits": budget.maximum_integer_bits,
                "candidate_replayed": False,
            }
            failure.attempt("checker-failure-cleanup-clock", clock.start_cleanup)
        failure.attempt("retain-check:" + case_id,
                        lambda: originals.write("checks/" + case_id + ".json", output))
        failure.attempt("retain-check-done:" + case_id, lambda: originals.event("CHECKER_EVENTS.jsonl", {
            "event": "done", "case_id": case_id, "ordinal": ordinal,
            "passed": output["passed"], "checker_steps": budget.steps}))
        failure.raise_first()
        records.append(output)
    checker_event_bytes = originals.read("CHECKER_EVENTS.jsonl")
    if not checker_event_bytes.endswith(b"\n"):
        raise AssertionError("unterminated checker event")
    checker_events = [decoded(line) for line in checker_event_bytes.splitlines()]
    if len(checker_events) != 70:
        raise AssertionError("checker event count")
    for ordinal, row in enumerate(records):
        if checker_events[2 * ordinal] != {
                "event": "enter", "case_id": row["case_id"], "ordinal": ordinal, "candidate_seal": seal_id
        } or checker_events[2 * ordinal + 1] != {
                "event": "done", "case_id": row["case_id"], "ordinal": ordinal,
                "passed": True, "checker_steps": row["checker_steps"]}:
            raise AssertionError("checker event order/crosslink")
    after_id, _ = verify_seal(originals, clock, deadline)
    if after_id != seal_id:
        raise AssertionError("seal bytes changed")
    attempts = sum(0 if row["work"] is None else row["work"]["attempts"] for row in records)
    completed = sum(0 if row["work"] is None else row["work"]["completed"] for row in records)
    if (len(records) != 35 or sum(row["kind"] == "returned" for row in records) != len(POSITIVE_IDS)
            or (attempts, completed) != (EXPECTED_ATTEMPTS, EXPECTED_COMPLETED)):
        raise AssertionError("independent complete aggregate")
    references = [row["reference"] for row in records if "reference" in row]
    if len(references) != 12 or sum(row["Y"] for row in references) != 27:
        raise AssertionError("fixed independent reference structure")
    check_deadline(clock, deadline)
    summary = {
        "schema": "floor35.independent-summary.v1", "passed": True,
        "records": records, "record_count": 35, "returned": 12, "refused": 23,
        "candidate_work": {"attempts": attempts, "completed": completed},
        "candidate_seal": seal_id, "candidate_event_identity": events,
        "checker_event_identity": identity(checker_event_bytes),
        "checker_steps": sum(row["checker_steps"] for row in records),
        "checker_deadline_ns": deadline, "checker_elapsed_ns": monotonic_ns() - started,
        "reference_requests": 12, "complete_law_nodes": 60,
        "branch_quadratics": 27, "branch_node_identities": 135, "candidate_replayed": False,
        "old_quantizer_calls": 0, "directional_moments_calls": 0,
        "physical_calibration": None, "execution_authority": "DENY_ALL",
    }
    originals.write("CHECKER_SUMMARY.json", summary)
    check_deadline(clock, deadline)
    return summary

"""One bounded qualification process; final output cannot override an earlier error."""

from pathlib import Path
import stat
import sys

from .admission import identity, no_children, origins, resources
from .layout import ALLOWED, FILE_COUNT, NORMAL, TOTAL_BYTES, file_limit
from .support import Failure, Phase, Store, canonical


def state_record(state):
    plain = {k: v for k, v in state.items() if k not in (
        "case_failures", "reference_failures", "live_work", "live_reference_work")}
    plain["case_failures"] = {k: v.record() for k, v in state["case_failures"].items()}
    plain["reference_failures"] = {k: v.record() for k, v in state["reference_failures"].items()}
    work = state["live_work"]
    plain["unretained_work"] = None if work is None else {
        "status": work.status, "attempts": work.attempts, "completed": work.completed,
        "public_attempts": work.public_attempts, "public_returns": work.public_returns,
        "complete_work_available_in_memory": True,
        "disk_completeness_unknown_after_io_failure": True}
    plain["live_reference_work"] = state["live_reference_work"]
    return plain


def physical_names(store):
    names, total, visited = set(), 0, 0
    for path in store.root.rglob("*"):
        store.phase.check()
        visited += 1
        if visited > FILE_COUNT + 64:
            raise ValueError("DIRECTORY_CAP")
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("SPECIAL_OUTPUT")
        name = path.relative_to(store.root).as_posix()
        if name not in ALLOWED or info.st_size > file_limit(name):
            raise ValueError("OUTPUT_NAME_OR_BYTES")
        names.add(name)
        total += info.st_size
        if len(names) > FILE_COUNT or total > TOTAL_BYTES:
            raise ValueError("INCLUSIVE_OUTPUT_CAP")
    return names, total


def main(root, output, freeze_sha256):
    root = Path(root).resolve(strict=True)
    output = Path(output).resolve(strict=False)
    if root == output or output.is_relative_to(root) or root.is_relative_to(output):
        raise ValueError("DISTINCT_SOURCE_AND_OUTPUT")
    if len(str(root)) > 240 or not str(root).isascii():
        raise ValueError("SOURCE_ROOT_PROFILE")
    phase, failed, store, before, before_resources = Phase(), Failure(), None, None, None
    state = {"fixture_attempts": 0, "fixture_returns": 0, "dispatch_attempts": 0,
             "events": 0, "cases": [], "case_checks": [], "reference_checks": [],
             "case_failures": {}, "reference_failures": {}, "references": [],
             "reference_attempts": 0, "reference_returns": 0,
             "current": None, "current_reference": None,
             "live_work": None, "live_reference_work": None}
    result = None
    try:
        before_resources = resources(apply=True)
        before = identity(root, freeze_sha256, phase)
        origins(root, before)
        store = Store(output, phase)
        store.json("SOURCE_BEFORE.json", before)
        from .run import run
        result = run(root, store, phase, before, state)
        phase.check()
    except BaseException as error:
        failed.remember("scientific_phase", error)
    failed.attempt("start_cleanup", phase.start_cleanup)
    def source_after():
        after = identity(root, freeze_sha256, phase)
        if before is None or after != before:
            raise ValueError("SOURCE_BEFORE_AFTER")
        return {"identity": after, "module_origins": origins(root, after), "unchanged": True}
    def retain(name, value):
        if store is not None and name not in store.reserved:
            store.json(name, value())
    failed.attempt("source_after", lambda: retain("SOURCE_AFTER.json", source_after))
    def resource_after():
        after = resources()
        if before_resources is None or after != before_resources:
            raise ValueError("RESOURCE_BEFORE_AFTER")
        no_children()
        return {"before": before_resources, "after": after, "echild": True,
                "clock_before_final_output": phase.record(),
                "final_exit_zero_required": True, "physical_cost": None}
    failed.attempt("resources_and_echild", lambda: retain("RESOURCE.json", resource_after))
    def complete_originals():
        if store is None or set(store.identities) != NORMAL:
            raise ValueError("NORMAL_180_ORIGINALS")
        names, _ = physical_names(store)
        if names != NORMAL or set(store.reserved) != NORMAL:
            raise ValueError("PHYSICAL_NORMAL_CLOSURE")
        for name in sorted(NORMAL):
            store.read(name)
    if failed.primary is None:
        failed.attempt("complete_originals", complete_originals)
    failed.attempt("before_final_output", phase.final_check)
    if failed.primary is None:
        failed.attempt("stdout", lambda: print(canonical({
            "scientific_checks_passed": result["scientific_checks_passed"],
            "candidate_calls": 22, "reference_calls": 8, "original_files": 180,
            "authoritative_exit_zero_required": True}).decode("ascii"), end="", flush=True))
    failed.attempt("after_stdout_flush", phase.final_check)
    def preserve_failure():
        if store is None:
            return
        retain("FAILURE.json", lambda: {"failure": failed.record(),
            "state": state_record(state), "clock": phase.record(),
            "retained_identities": dict(store.identities),
            "reserved_bytes": dict(store.reserved),
            "io_failures": [f.record() for f in store.io_failures]})
        retain("SECONDARY.json", lambda: {"failure": failed.record(),
            "io_failures": [f.record() for f in store.io_failures],
            "complete_transport_result": False})
    if failed.primary is not None:
        failed.attempt("preserve_failure", preserve_failure)
    failed.attempt("after_failure_journal", phase.final_check)
    failed.attempt("disarm", phase.disarm)
    failed.attempt("final_elapsed", phase.final_check)
    if failed.primary is not None:
        failed.attempt("preserve_late_failure", preserve_failure)
        failed.attempt("stderr_failure", lambda: print(
            "qualification failed; first error=" + type(failed.primary).__name__
            + "; secondary=" + str(len(failed.secondary))
            + "; unrecorded=" + str(failed.secondary_lost), file=sys.stderr, flush=True))
    failed.raise_first()
    return result

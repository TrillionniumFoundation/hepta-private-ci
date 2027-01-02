"""Exactly one original compose_bank_arithmetic call, then bounded private retention."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve(strict=True).parent))
from completion_supervisor import FirstError
from bank_retention_io import Retainer, need, raw, read, put, own_cgroup, clock
from bank_trace_export import Export

START = time.monotonic()
RETENTION_END = START + 350


def expired(*args):
    raise TimeoutError("BANK_CHILD_EXTERNAL_355_SECOND_BOUND")


def main():
    failure = FirstError()
    trace, work, result, retained, projection_ref = {}, None, None, None, None
    attempts, returned, owner_created = 0, False, False
    marks, work_after = {}, None
    os.umask(0o077)
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, max(.001, 355 - (time.monotonic() - START)))
    run_bytes = read(Path(sys.argv[1]), 1 << 20)
    need(hashlib.sha256(run_bytes).hexdigest() == sys.argv[2], "RUN_SHA256")
    run = json.loads(run_bytes)
    actual = Path(run["actual_root"])
    source = Path(run["source_root"])
    resource.setrlimit(resource.RLIMIT_AS, (16 << 30, 16 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (330, 330))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {0})
    try:
        marks["child_started_monotonic_ns"] = time.monotonic_ns()
        marks["child_started_cpu_ns"] = time.process_time_ns()
        cgroup = own_cgroup()
        need(sys.version == run["python_version"], "EXACT_PYTHON_VERSION")
        for relative in reversed(run["import_roots"]):
            path = source / relative
            need(path.resolve(strict=True) == path and path.is_dir(), "CANONICAL_IMPORT_ROOT")
            sys.path.insert(0, str(path))
        import numpy
        import scipy
        import torch
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        need((numpy.__version__, scipy.__version__, torch.__version__)
             == ("2.3.5", "1.17.0", "2.9.1+cpu"), "EXACT_SCIENTIFIC_DEPENDENCIES")
        need(torch.get_num_threads() == torch.get_num_interop_threads() == 1,
             "SINGLE_TORCH_THREADS")
        put(actual / "CHILD_ENVIRONMENT.json", raw({
            "python": sys.executable, "version": sys.version,
            "modules": {m.__name__: {"version": m.__version__, "file": m.__file__}
                        for m in (numpy, scipy, torch)},
            "affinity": sorted(os.sched_getaffinity(0)), "own_cgroup": cgroup,
            "AS": resource.getrlimit(resource.RLIMIT_AS),
            "CPU": resource.getrlimit(resource.RLIMIT_CPU),
            "FSIZE": resource.getrlimit(resource.RLIMIT_FSIZE),
            "threads": 1, "interop_threads": 1, "model_calls_by_environment": 0}), 1 << 20)
        from h36_p256_fixed_family_v1.inherited_work import Work
        from h36_weight_terminal_v1.common import canonical, sha
        from h36_weight_terminal_v1.topology import fee_clock_record
        from h36_bank_attained_v1 import compose_bank_arithmetic
        from real_is_output_bank_optimized_v2.contract import BankRequest
        from joint_state_v1.joint_owner import JointOwner
        scope = run["scope_raw_ascii"].encode("ascii")
        need(hashlib.sha256(scope).hexdigest() == run["scope_sha256"], "FIXED_SCOPE_BYTES")
        need(canonical(fee_clock_record()) == run["fee_clock_raw_ascii"].encode("ascii"),
             "ORIGINAL_FEE_CLOCK_EXACT")
        need(json.loads(scope)["fee_clock_digest"] == sha(canonical(fee_clock_record())),
             "FROZEN_FEE_CLOCK_DIGEST")
        put(actual / "SCOPE_ORIGINAL.json", scope, 16384)
        request = BankRequest(run["owner_run_id"], run["original_repo"],
            run["private_inputs_root"], run["bank_generation"], 131072, 488005)
        request.validate()
        owner_root = actual / "owner"
        owner_root.mkdir(mode=0o700)
        need(not (owner_root / "owner.sqlite").exists(), "FRESH_ORIGINAL_OWNER")
        marks["work_constructed_before_owner_monotonic_ns"] = time.monotonic_ns()
        work = Work(100000000, time.monotonic_ns() + 300000000000)
        owner = JointOwner.create(owner_root / "owner.sqlite")
        owner_created = True
        need(work.units == 0, "FRESH_WORK_INITIAL_UNITS")
        marks["compose_entry_monotonic_ns"] = time.monotonic_ns()
        marks["compose_entry_cpu_ns"] = time.process_time_ns()
        attempts = 1
        result = compose_bank_arithmetic(owner, request, scope,
            expected_scope_digest=run["scope_sha256"], work=work, trace=trace)
        returned = True
    except BaseException as error:
        failure.remember("original_bank_composition", error)
    finally:
        for key, function in (("compose_exit_monotonic_ns", time.monotonic_ns),
                              ("compose_exit_cpu_ns", time.process_time_ns)):
            try:
                marks[key] = function()
            except BaseException as error:
                failure.remember("exit_clock_diagnostic", error)
        if work is not None:
            try:
                work_after = {"snapshot": work.snapshot(), "started_ns": work.started_ns,
                              "deadline_ns": work.deadline_ns, "limit": work.limit}
            except BaseException as error:
                failure.remember("work_snapshot", error)
    # No owner.close(), restore(), ack(), rerun, or Work.check() is called here.
    try:
        owner_files = list((actual / "owner").iterdir()) if (actual / "owner").exists() else []
        owner_bytes = sum(path.lstat().st_size for path in owner_files)
        base_bytes = run["retention_fixed_bytes"] + owner_bytes
        base_files = run["retention_fixed_files"] + len(owner_files)
        retained = Retainer(actual / "retained", RETENTION_END, base_bytes, base_files)
        exporter = Export(retained, failure)
        projection = exporter.export(trace)
        projection_ref = retained.add("declared_trace_projection", raw(projection),
                                      provenance="new_bounded_diagnostic_projection")
        put(actual / "RETENTION_INDEX.json", raw(retained.index()), 2 << 20, RETENTION_END)
    except BaseException as error:
        failure.remember("complete_private_retention", error)
        if retained is not None:
            try:
                put(actual / "RETENTION_PARTIAL_INDEX.json", raw(retained.index()), 2 << 20)
            except BaseException as later:
                failure.remember("partial_index", later)
    try:
        observation = {
            "schema": "hepta.bank-attained.actual-call.v1", "request_id": run["request_id"],
            "compose_attempts": attempts, "compose_returned": returned,
            "source_trace_returned": trace.get("returned"),
            "source_provisional_present": trace.get("provisional") is not None,
            "outer_result_is_source_provisional": result is not None and result is trace.get("provisional"),
            "owner_created": owner_created, "owner_extra_close_restore_ack_calls": 0,
            "first_error": failure.record(), "work_after": work_after,
            "clock_marks": marks, "trace_projection": projection_ref,
            "complete_export_before_final_clock": failure.primary is None,
            "source_generation": run["source_generation"], "bank_generation": run["bank_generation"],
            "scope_sha256": run["scope_sha256"], "automatic_retries": 0,
            "normal_scope": "ARITHMETIC_COMPLETE_LIVE_ADMISSION_REFUSED",
            "acquisition_prefix_in_NDU": False, "physical_joint_law": None,
            "full_objective_value": None, "full_monetary_fee": None, "live_owner_gap": None,
            "cost_scope": "original Work, producer ledger and wrapper/retention clocks remain distinct",
            "authority_exit_and_outer_archive_required": True}
        put(actual / "CALL_OBSERVATION.json", raw(observation), 1 << 20, RETENTION_END)
        clock(RETENTION_END)
    except BaseException as error:
        failure.remember("call_observation", error)
    if failure.primary is not None:
        raise failure.primary.with_traceback(failure.tb)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

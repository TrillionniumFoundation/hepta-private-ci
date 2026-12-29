"""Isolated two-stage actor72 profile; each role has its own once-only normal."""
import time
ENTERED = time.monotonic()
import argparse
import importlib
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import traceback
sys.dont_write_bytecode = True
SOURCE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SOURCE / p) for p in ("runner", "source", "vendor")]
from actor72_io import manifest, save, write, read, record, preserve, write_all, error_row


def imported_sources(files):
    result = {}
    for name, module in sorted(sys.modules.copy().items()):
        p = getattr(module, "__file__", None)
        if p is None: continue
        p = Path(p).resolve()
        if p.is_relative_to(SOURCE):
            rel = p.relative_to(SOURCE).as_posix()
            if rel not in files or record(p, 1 << 20) != files[rel]:
                raise ValueError("Actual imported source differs from complete frozen closure")
            result[name] = {"relative": rel, **files[rel]}
    if any(n == "torch" or n.startswith("transformers") or n == "native_weighted_adapter" for n in sys.modules):
        raise ValueError("No foundation/native-C0 dependency in the hard producer or CE-only consumer")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", choices=("generate", "consume"), required=True)
    for name in ("source-manifest", "executor-manifest", "published-commit"):
        parser.add_argument("--" + name, required=True)
    for name in ("profile-root", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--generation-binding", type=Path)
    parser.add_argument("--generation-binding-sha256")
    args = parser.parse_args(); out = args.output
    if out.parent != SOURCE.parent or not out.is_absolute() or out.name != "science":
        raise ValueError("Owned new science sibling of copied source")
    os.umask(0o077); out.mkdir(parents=False, exist_ok=False)
    error = None; errors = []; passed = False; sf = None; store = None; meter = None
    consumer = None; kernel = None; runtime = None; before = None; lock = None
    close = None; readback = None; work_start = None; work_seconds = None; finish_attempted = False
    setup = {"source": False, "environment": False, "study_returned": False,
             "group_closed": False, "complete_readback": False, "prior_generation_admitted": False}
    try:
        sf = manifest(SOURCE, "SOURCE_MANIFEST.json", args.source_manifest); setup["source"] = True
        protocol = json.loads(read(SOURCE / "PROTOCOL.json", 1 << 20))
        from a72g_contract import RESOURCES
        if protocol["resources"] != RESOURCES or protocol["role_names"] != ["generate", "consume"]:
            raise ValueError("Frozen two-stage resource and role contract")
        if args.role == "generate":
            if args.generation_binding is not None or args.generation_binding_sha256 is not None:
                raise ValueError("G cannot consume a prior cache")
        elif args.generation_binding is None or args.generation_binding_sha256 is None:
            raise ValueError("C requires both the completed G binding and its identity")
        seconds = RESOURCES["generation_work_seconds" if args.role == "generate" else "consumer_work_seconds"]
        raw_cap = RESOURCES["generation_raw_cap_bytes" if args.role == "generate" else "consumer_raw_cap_bytes"]
        resource.setrlimit(resource.RLIMIT_AS, (RESOURCES["address_space_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (seconds + 6, seconds + 7))
        resource.setrlimit(resource.RLIMIT_FSIZE, (RESOURCES["science_archive_cap_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        allowed = sorted(os.sched_getaffinity(0))
        if not allowed: raise ValueError("An allowed CPU is required")
        os.sched_setaffinity(0, {allowed[0]})
        limits = {"affinity_before": allowed, "affinity_after": sorted(os.sched_getaffinity(0)),
            "limits": {n: list(resource.getrlimit(getattr(resource, n))) for n in
                       ("RLIMIT_AS", "RLIMIT_CPU", "RLIMIT_FSIZE", "RLIMIT_CORE")}}
        save(out / "LIMITS_RETURN_BEFORE_ASSERT.json", limits)
        if limits["affinity_after"] != [allowed[0]]: raise ValueError("Single CPU affinity")
        disk = shutil.disk_usage(out)
        save(out / "DISK_RETURN_BEFORE_ASSERT.json", {"free": disk.free, "minimum": RESOURCES["minimum_free_disk_bytes"]})
        if disk.free < RESOURCES["minimum_free_disk_bytes"]: raise ValueError("Original fixed 3GiB reserve")
        runtime = importlib.import_module("natural400_runtime")
        lock = json.loads(read(SOURCE / "bindings" / "ENVIRONMENT_LOCK.json", 65536))
        save(out / "ENVIRONMENT_PREFLIGHT.json", runtime.preflight(lock))
        import numpy as np
        before = runtime.before(lock, np); save(out / "ENVIRONMENT_BEFORE.json", before)
        setup["environment"] = True
        from n4_retention import Store
        from n4_return_pack import PURE_PROFILE
        work_start = time.monotonic()
        if args.role == "consume":
            from a72_prior_generation import admit_generation
            raw = read(args.generation_binding, 65536)
            admitted = admit_generation(SOURCE, args.profile_root, raw, args.generation_binding_sha256,
                out / "prior_generation", args.source_manifest, args.executor_manifest, args.published_commit)
            setup["prior_generation_admitted"] = True
        remaining = seconds - (time.monotonic() - work_start)
        if remaining <= 0: raise TimeoutError("Fixed role work budget, including completed-source admission")
        store = Store(out / "records", pure_profile=PURE_PROFILE, seconds=remaining, raw_cap=raw_cap)
        if args.role == "generate":
            from a72g_meter import Meter
            from a72g_study import run_generation
            from a72g_readback import verify_generation
            meter = Meter(store)
            kernel = run_generation(str(out), args.source_manifest, meter)
            setup["study_returned"] = True
            save(out / "KERNEL_RESULT.original.json", kernel)
            capture_names = {"names": list(store.capture_status), "callbacks": meter.callbacks, "major": meter.major}
            save(out / "CAPTURE_LOCATORS.json", capture_names)
            finish_attempted = True; meter.finish()
            close = store.close(); setup["group_closed"] = True
            save(out / "CLOSE_RETURN.original.json", close)
            save(out / "FINAL_CALL_INDEX.original.json", meter.final_index())
            readback = verify_generation(store.root, capture_names, kernel, meter.record(), close)
            save(out / "GENERATION_COMPLETE_READBACK.json", readback)
        else:
            from a72_consumer import run_consumer, compute_once, verify_consumer
            tree, emitted, scored, admission_raw, admission_sha, prior_report = admitted
            consumer = run_consumer(tree, emitted, scored, admission_raw, admission_sha, store)
            kernel = compute_once(consumer, tree, emitted, scored, admission_raw, admission_sha)
            setup["study_returned"] = True
            save(out / "KERNEL_RESULT.original.json", kernel)
            save(out / "CAPTURE_LOCATORS.json", {"names": consumer["recorder"].names})
            finish_attempted = True; consumer["recorder"].finish()
            close = store.close(); setup["group_closed"] = True
            save(out / "CLOSE_RETURN.original.json", close)
            readback = verify_consumer(store.root, consumer, close)
            save(out / "CONSUMER_COMPLETE_READBACK.json", readback)
        setup["complete_readback"] = True
        work_seconds = time.monotonic() - work_start
        if work_seconds >= seconds: raise TimeoutError("All returns and complete readback exceed the frozen role budget")
        save(out / "IMPORTED_SOURCES.json", imported_sources(sf))
        result = {"schema": "ndu.actor72.actual-stage-result.v2", "passed": True, "role": args.role,
            "source_manifest_sha256": args.source_manifest, "published_commit": args.published_commit,
            "kernel_file": record(out / "KERNEL_RESULT.original.json", 16 << 20),
            "readback_capture_count": readback["captures_read"], "work_wall_seconds": work_seconds,
            "setup": setup, "actual_normal_archive_separately_required": True,
            "automatic_adoption": False, "new_compile_runs": 0}
        save(out / "RESULT.json", result); passed = True
    except BaseException as caught:
        error = {"type": type(caught).__name__, "message": str(caught),
                 "traceback": traceback.format_exc(), "setup": dict(setup)}
        try: save(out / "FAILURE.json", error)
        except BaseException as e: error_row(errors, "failure_retention", e)
        try: write_all(2, (error["traceback"] + "\n").encode())
        except BaseException as e: error_row(errors, "stderr", e)
    finally:
        if not finish_attempted:
            finish_attempted = True
            try:
                if meter is not None: meter.finish()
                elif consumer is not None: consumer["recorder"].finish()
            except BaseException as e: error_row(errors, "final_actual_ledger", e)
        if store is not None and not store.close_attempted:
            try: close = store.close()
            except BaseException as e: error_row(errors, "group_close", e)
        counts = None
        if meter is not None:
            try:
                counts = meter.record()
                save(out / "ACTUAL_COUNTS.json", {"counts": counts, "setup": setup, "planned_is_not_actual": True})
                if not (out / "FINAL_CALL_INDEX.original.json").exists():
                    save(out / "FINAL_CALL_INDEX.original.json", meter.final_index())
            except BaseException as e: error_row(errors, "actual_counts", e)
        elif consumer is not None:
            try:
                r = consumer["recorder"]
                counts = {"trace": r.counts, "capture_names": r.names,
                          "pending": list(r.pending), "failed": r.failed}
                save(out / "ACTUAL_COUNTS.json", {"counts": counts, "setup": setup, "planned_is_not_actual": True})
            except BaseException as e: error_row(errors, "consumer_actual_counts", e)
        if store is not None:
            for name, get in (("RETENTION_TIMING.json", store.timing_report),
                              ("CLOSE_PREFIX.original.json", lambda: store.close_report)):
                try: save(out / name, get())
                except BaseException as e: error_row(errors, name, e)
        if before is not None:
            try: save(out / "ENVIRONMENT_AFTER.json", runtime.after(lock, before))
            except BaseException as e: error_row(errors, "environment_after", e)
        try:
            after = manifest(SOURCE, "SOURCE_MANIFEST.json", args.source_manifest)
            save(out / "SOURCE_AFTER.json", {"files": after, "unchanged": sf == after})
            if sf != after: raise ValueError("Frozen scientific source changed")
            save(out / "IMPORTED_SOURCES_AFTER.json", imported_sources(after))
        except BaseException as e: error_row(errors, "source_after", e)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        process = {"status": "PASSED" if passed and error is None and not errors else "FAILED",
            "role": args.role, "error": error, "finalization_errors": list(errors), "setup": setup,
            "scientific_return_received": kernel is not None, "actual_counts": counts,
            "work_wall_seconds": work_seconds, "wall_before_archive": time.monotonic() - ENTERED,
            "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
            "max_rss_kib": usage.ru_maxrss, "normal_complete_exit0_separately_required": True}
        try: save(out / "PROCESS.json", process)
        except BaseException as e: error_row(errors, "process_retention", e)
        try: archive = preserve(out, out.parent / "science.original.zip", 1536 << 20)
        except BaseException as e:
            error_row(errors, "science_archive", e); archive = {"preservation_passed": False, "within_fixed_cap": False}
        passed = passed and error is None and not errors and archive["preservation_passed"] and archive["within_fixed_cap"]
        receipt = {"passed": passed, "role": args.role, "error": error, "finalization_errors": list(errors),
            "archive": archive, "total_wall_seconds": time.monotonic() - ENTERED,
            "normal_actual_complete_exit0_separately_required": True}
        try: save(out.parent / "science.RECEIPT.json", receipt)
        except BaseException as e: error_row(errors, "science_receipt", e); passed = False
        try: write_all(1, (json.dumps(receipt, sort_keys=True) + "\n").encode())
        except BaseException as e: error_row(errors, "stdout", e); passed = False
    return 0 if passed and not errors else 1


if __name__ == "__main__": sys.exit(main())

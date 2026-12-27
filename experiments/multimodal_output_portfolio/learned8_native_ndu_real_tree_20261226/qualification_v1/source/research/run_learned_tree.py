"""Isolated locked finite qualification. Actual outer success remains necessary."""
import time
ENTERED = time.monotonic()
import argparse
import hashlib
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
sys.path[:0] = [str(SOURCE/p) for p in ("research", "group", "candidate", "prior427/research",
    "prior427/vendor_c0/research", "prior427/vendor_c0/legacy")]
from integration_io import source_manifest, read_bound, record, save, write, raw_json
from checked_io import write_all, report_error
from outer_support import preserve
from learned_contract import RESOURCES, COUNTS, CALLS, CAPTURES, EVENTS, FRAMES, PURE_PROFILE

def imported_sources(files):
    origins = {}
    for name, module in sorted(sys.modules.copy().items()):
        path = getattr(module, "__file__", None)
        if path is None: continue
        path = Path(path).resolve()
        if path.is_relative_to(SOURCE):
            rel = path.relative_to(SOURCE).as_posix()
            if rel not in files or record(path, cap=1 << 20) != files[rel]:
                raise ValueError("Loaded source origin not in the complete frozen closure")
            origins[name] = {"path":str(path), "relative":rel, **files[rel]}
    if "torch" in sys.modules or "transformers" in sys.modules:
        raise ValueError("No foundation import in this profile")
    return origins

def main():
    p = argparse.ArgumentParser()
    for name in ("source-manifest", "published-commit", "input-binding-sha256"):
        p.add_argument("--"+name, required=True)
    for name in ("input-binding", "output"):
        p.add_argument("--"+name, type=Path, required=True)
    args = p.parse_args(); out = args.output.resolve()
    if out.parent != SOURCE.parent or out == SOURCE: raise ValueError("Owned sibling science output")
    os.umask(0o077); out.mkdir(parents=False, exist_ok=False)
    error = None; errors = []; kernel = None; verified = False; store = None; meter = None
    before = None; runtime = None; limits = None; sf = None; work_start = None; work_seconds = None
    finish_attempted = False; readback = None; prior = None; baseline = None
    setup = {"source":False,"inputs":False,"priors":False,"environment":False,
        "study_returned":False,"closed":False,"all_typed_readback":False}
    try:
        sf = source_manifest(SOURCE, args.source_manifest); setup["source"] = True
        protocol = json.loads((SOURCE/"PROTOCOL.json").read_bytes())
        if protocol["resources"] != RESOURCES or protocol["expected_calls"] != COUNTS:
            raise ValueError("Same frozen matrix and independent resource profile")
        resource.setrlimit(resource.RLIMIT_AS, (RESOURCES["child_address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_CPU, (RESOURCES["child_cpu_seconds"], RESOURCES["child_cpu_seconds"]+1))
        resource.setrlimit(resource.RLIMIT_FSIZE, (RESOURCES["science_archive_cap_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_CORE, (0,0))
        allowed = sorted(os.sched_getaffinity(0))
        if not allowed: raise ValueError("A permitted CPU is required")
        os.sched_setaffinity(0, {allowed[0]})
        limits = {"affinity_before":allowed,"affinity_after":sorted(os.sched_getaffinity(0)),
            "limits":{n:list(resource.getrlimit(getattr(resource,n))) for n in
                      ("RLIMIT_AS","RLIMIT_CPU","RLIMIT_FSIZE","RLIMIT_CORE")}}
        save(out/"LIMITS_RETURN_BEFORE_ASSERT.json", limits)
        if limits["affinity_after"] != [allowed[0]]: raise ValueError("Independent single CPU affinity")
        disk = shutil.disk_usage(out)
        save(out/"DISK_RETURN_BEFORE_ASSERT.json", {"free":disk.free,"minimum":RESOURCES["minimum_free_disk_bytes"]})
        if disk.free < RESOURCES["minimum_free_disk_bytes"]: raise ValueError("Complete-prefix disk reserve")
        raw = read_bound(args.input_binding, {"bytes":args.input_binding.stat().st_size,
            "sha256":args.input_binding_sha256}, cap=65536)
        write(out/"INPUT_BINDING.original.json", raw); binding = json.loads(raw)
        if (binding.get("schema") != "ndu.learned8-native-real-tree.input.v1"
            or binding.get("source_commit") != args.published_commit
            or binding.get("source_manifest_sha256") != args.source_manifest
            or binding.get("execution_authorized") is not True):
            raise ValueError("Actual published-source and root execution binding")
        setup["inputs"] = True
        from learned_admission import admit_pure8, admit_old428
        admission_deadline = ENTERED + RESOURCES["before_science_admission_seconds"]
        def admit_check():
            if time.monotonic() >= admission_deadline: raise TimeoutError("Read-only prior admission budget")
        prior = admit_pure8(SOURCE, binding, out/"prior", admit_check)
        baseline = admit_old428(SOURCE, out/"prior", admit_check); setup["priors"] = True
        native = protocol["native_binary"]
        admit_check(); native_raw = read_bound(Path(native["path"]),
            {k:native[k] for k in ("bytes","sha256")}, cap=16 << 20)
        write(out/"ndu-finite-law-numeric.original", native_raw)
        (out/"ndu-finite-law-numeric.original").chmod(0o700)
        build = dict(protocol["native_binding"], binary_path=str(out/"ndu-finite-law-numeric.original"))
        save(out/"BUILD_BINDING.json", build)
        import numpy as np
        runtime = importlib.import_module("natural400_runtime")
        lock = json.loads((SOURCE/"prior427/bindings/ENVIRONMENT_LOCK.json").read_bytes())
        before = runtime.before(lock, np)
        save(out/"ENVIRONMENT_BEFORE.json", before); setup["environment"] = True
        from n4_retention import Store
        from learned_meter import Meter
        from learned_study import run
        from learned_readback import verify
        save(out/"IMPORTED_SOURCES_BEFORE.json", imported_sources(sf))
        retained_input = json.loads((SOURCE/"prior427/bindings/INPUT_BINDING.json").read_bytes())
        work_start = time.monotonic()
        store = Store(out/"records", pure_profile=PURE_PROFILE,
                      seconds=RESOURCES["work_seconds"], raw_cap=RESOURCES["recorder_raw_cap_bytes"])
        meter = Meter(store)
        kernel = run(meter, retained_input, baseline, build, str(out), args.source_manifest)
        setup["study_returned"] = True
        save(out/"KERNEL_RESULT.original.json", kernel)
        finish_attempted = True; meter.finish()
        close = store.close(); setup["closed"] = True
        save(out/"CLOSE_RETURN.original.json", close)
        final_index = meter.final_index(); save(out/"FINAL_CALL_INDEX.original.json", final_index)
        counts = meter.record()
        if (counts["actual_returned_calls"] != CALLS or counts["recorded_return_calls"] != CALLS
            or counts["durable_return_calls"] != CALLS or counts["pending_return_ids"]
            or counts["actual_returned_without_complete_capture_ids"] or counts["logging_errors"]
            or counts["open_call_ids"] or store.captures_recorded != CAPTURES or store.captures_retained != CAPTURES
            or close["events_recorded"] != EVENTS or close["events_durable"] != EVENTS
            or close["frontier"]["completed_frames"] != FRAMES or close["frontier"]["durable_frames"] != FRAMES):
            raise ValueError("Complete actual/recorded/durable matrix counts")
        readback = verify(SOURCE, out, meter, kernel); setup["all_typed_readback"] = True
        work_seconds = time.monotonic()-work_start
        if work_seconds >= RESOURCES["work_seconds"]: raise TimeoutError("Complete original returns exceed fixed work budget")
        result = {"schema":"ndu.learned8-native-real-tree.complete.v1","passed":True,
            "source_manifest_sha256":args.source_manifest,"published_commit":args.published_commit,
            "input_binding":record(out/"INPUT_BINDING.original.json",cap=65536),"kernel":kernel,
            "actual_counts":counts,"recording_counts":{"captures":CAPTURES,"events":EVENTS,"frames":FRAMES},
            "all_typed_captures_read":readback["captures_read"],"new_qualification_calls_in_readback":0,
            "work_wall_seconds":work_seconds,"prior_readout":prior,
            "readback_file":record(out/"TYPED_READBACK.original.json",cap=16 << 20),
            "recording_profile":PURE_PROFILE,"old_per_native_or_tick_durable_semantics_inherited":False,
            "old_baseline_forward_calls":0,"new_compile_runs":0,"new_hard_score_or_target_calls":0,
            "no_quality_or_training_adoption":True,"uncalibrated_tariff_remains_explicit":True}
        save(out/"RESULT.json", result); verified = True
    except BaseException as caught:
        error = {"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc(),"setup":dict(setup)}
        try: save(out/"FAILURE.json", error)
        except BaseException as e: report_error(errors,"failure_retention",e)
        try: write_all(2,(error["traceback"]+"\n").encode())
        except BaseException as e: report_error(errors,"stderr",e)
    finally:
        counts = None
        if meter is not None and not finish_attempted:
            finish_attempted = True
            try: meter.finish()
            except BaseException as e: report_error(errors,"meter_finish",e)
        if store is not None and not store.close_attempted:
            try: store.close()
            except BaseException as e: report_error(errors,"group_close",e)
        if meter is not None:
            try:
                counts = meter.record()
                if not (out/"FINAL_CALL_INDEX.original.json").exists():
                    save(out/"FINAL_CALL_INDEX.original.json", meter.final_index())
                save(out/"ACTUAL_COUNTS.json", {"counts":counts,"setup":setup,"planned_is_not_actual":True})
            except BaseException as e: report_error(errors,"actual_counts",e)
        if store is not None:
            for name, get in (("RETENTION_TIMING.json",store.timing_report),
                             ("CLOSE_PREFIX.original.json",lambda:store.close_report)):
                try: save(out/name, get())
                except BaseException as e: report_error(errors,name,e)
        if before is not None:
            try: save(out/"ENVIRONMENT_AFTER.json", runtime.after(lock,before))
            except BaseException as e: report_error(errors,"environment_after",e)
        try:
            after = source_manifest(SOURCE,args.source_manifest)
            save(out/"SOURCE_AFTER.json",{"files":after,"unchanged":sf==after})
            if sf!=after: raise ValueError("Source changed")
            save(out/"IMPORTED_SOURCES_AFTER.json",imported_sources(after))
        except BaseException as e: report_error(errors,"source_after",e)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        process = {"status":"PASSED" if verified and error is None and not errors else "FAILED",
            "science_returned_passed":kernel is not None and kernel.get("passed") is True,
            "complete_qualification_verified":verified,"error":error,"finalization_errors":list(errors),
            "actual_counts":counts,"setup":setup,"wall_before_archive":time.monotonic()-ENTERED,
            "work_wall_seconds":work_seconds,"user_cpu_seconds":usage.ru_utime,
            "system_cpu_seconds":usage.ru_stime,"max_rss_kib":usage.ru_maxrss,
            "actual_normal_terminal_and_complete_archives_separately_required":True,"automatic_retry":False}
        try: save(out/"PROCESS.json",process)
        except BaseException as e: report_error(errors,"process",e)
        try: archive = preserve(out,out.parent/(out.name+".original.zip"),RESOURCES["science_archive_cap_bytes"])
        except BaseException as e:
            report_error(errors,"science_archive",e);archive={"preservation_passed":False,"within_fixed_cap":False}
        passed = verified and error is None and not errors and archive["preservation_passed"] and archive["within_fixed_cap"]
        receipt = {"passed":passed,"process":process,"archive":archive,"error":error,
                   "finalization_errors":list(errors),"total_wall_seconds":time.monotonic()-ENTERED}
        try: save(out.parent/(out.name+".RECEIPT.json"),receipt)
        except BaseException as e: report_error(errors,"receipt",e);passed=False
        try: write_all(1,(json.dumps({"passed":passed,"archive":archive,"error":error,"finalization_errors":errors},sort_keys=True)+"\n").encode())
        except BaseException as e: report_error(errors,"stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__ == "__main__": sys.exit(main())

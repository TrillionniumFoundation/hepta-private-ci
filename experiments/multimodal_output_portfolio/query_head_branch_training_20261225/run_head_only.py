"""Single source-admitted qualification or matched training; no automatic retry."""
import time
ENTERED = time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_identity import environment, hex_id, qualified, sources
from hq_reference import capture
from checked_io import report_error, write_all, write_json as write


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", choices=("qualify", "train"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--old-archive", type=Path)
    parser.add_argument("--qualification-root", type=Path)
    parser.add_argument("--qualification-manifest")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    status, failure, ledgers, store = "FAILED", None, [], None
    finalization_errors = []
    try:
        hex_id(args.source_commit, 40)
        identity = sources(Path(__file__).resolve().parent, args.source_manifest)
        runtime = environment()
        if args.role == "qualify":
            if args.old_archive is None or args.qualification_root is not None or args.qualification_manifest is not None:
                raise ValueError("Qualification needs only the immutable legacy archive")
        elif args.qualification_root is None or args.qualification_manifest is None or args.old_archive is not None:
            raise ValueError("Training needs the successful fixed first-qualification originals")
        limits = {"CPU": [85, 90], "AS": [2 << 30, 2 << 30], "FSIZE": [4 << 20, 4 << 20],
                  "NOFILE": [64, 64], "CORE": [0, 0]}
        for name, values in limits.items():
            resource.setrlimit(getattr(resource, "RLIMIT_"+name), tuple(values))
        actual_limits = {name: list(resource.getrlimit(getattr(resource, "RLIMIT_"+name)))
                         for name in limits}
        affinity = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {affinity[0]})
        write(args.output/"ADMISSION.json", {"role": args.role, "source_commit": args.source_commit,
            "source": identity, "environment": runtime, "requested_limits": limits,
            "actual_limits": actual_limits,
            "cpu_affinity": sorted(os.sched_getaffinity(0)), "confirmation517_access": False})
        if actual_limits != limits:
            raise ValueError("Actual child limits differ from the fixed requested limits")
        if args.role == "qualify":
            reference = capture(args.old_archive, args.output/"legacy_reference")
            admitted_qualification = None
        else:
            admitted_qualification = qualified(args.qualification_root, args.qualification_manifest,
                                                args.source_manifest, runtime)
        from hq_dependencies import Store
        store = Store(args.output/"data")
        store.event("before_science", role=args.role, old_graph_replays=0, confirmation517_reads=0)
        science_started = time.monotonic()
        if args.role == "qualify":
            from hq_qualification import run
            result = run(store, args.output/"legacy_reference", reference, ledgers)
        else:
            from hq_study import run
            result = run(store, args.qualification_root, admitted_qualification, ledgers)
        result.update(role=args.role, source_commit=args.source_commit, source_manifest=args.source_manifest,
                      environment=runtime, scientific_wall_seconds=time.monotonic()-science_started,
                      entry_to_result_seconds=time.monotonic()-ENTERED)
        store.finish("RESULT.json", result)
        status = "PASSED"
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "ledgers": [{"entered": x.entered, "completed": x.completed,
                         "return_retention_failures": x.return_retention_failures} for x in ledgers]}
        try:
            write(args.output/"FAILURE.json", failure)
        except BaseException as failure_error:
            report_error(finalization_errors, "failure_record", failure_error)
        try:
            traceback.print_exc()
        except BaseException as traceback_error:
            report_error(finalization_errors, "traceback_stderr", traceback_error)
    finally:
        if store is not None:
            try:
                store.close()
            except BaseException as close_error:
                report_error(finalization_errors, "scientific_store_close", close_error)
        if finalization_errors:
            status = "FAILED"
        try:
            write(args.output/"PROCESS.json", {"status": status, "role": args.role,
                "failure_type": None if failure is None else failure["type"],
                "wall_seconds": time.monotonic()-ENTERED,
                "usage": list(resource.getrusage(resource.RUSAGE_SELF)),
                "finalization_errors_before_manifest": list(finalization_errors),
                "claim_requires_authoritative_exit_code_zero": True})
        except BaseException as process_error:
            report_error(finalization_errors, "process_record", process_error)
        # Every later metadata attempt is independent of earlier failures.
        files = {}
        try:
            paths = [path for path in sorted(args.output.rglob("*")) if path.is_file()]
        except BaseException as inventory_error:
            report_error(finalization_errors, "science_inventory", inventory_error)
            paths = []
        for path in paths:
            try:
                raw = path.read_bytes()
                files[str(path.relative_to(args.output))] = {"bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest()}
            except BaseException as hash_error:
                report_error(finalization_errors, "science_hash:"+str(path.relative_to(args.output)), hash_error)
        try:
            write(args.output/"FILE_MANIFEST.json", {"files": files,
                "finalization_errors_before_manifest": list(finalization_errors)})
        except BaseException as manifest_error:
            report_error(finalization_errors, "science_manifest", manifest_error)
        if finalization_errors:
            status = "FAILED"
            try:
                write(args.output/"FINALIZATION_ERRORS.json", {"errors": list(finalization_errors)})
            except BaseException as final_error:
                report_error(finalization_errors, "finalization_error_record", final_error)
    completion = {"status": status, "role": args.role, "wall_seconds": time.monotonic()-ENTERED,
                  "finalization_errors": list(finalization_errors)}
    try:
        write_all(1, (json.dumps(completion, sort_keys=True, allow_nan=False)+"\n").encode())
    except BaseException as stdout_error:
        report_error(finalization_errors, "child_completion_stdout", stdout_error)
        status = "FAILED"
    return 0 if status == "PASSED" and not finalization_errors else 1


if __name__ == "__main__":
    sys.exit(main())

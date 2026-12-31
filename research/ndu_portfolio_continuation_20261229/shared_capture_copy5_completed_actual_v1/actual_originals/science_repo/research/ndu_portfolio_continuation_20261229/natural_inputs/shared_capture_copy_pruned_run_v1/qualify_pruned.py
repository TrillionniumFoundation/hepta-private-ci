"""One complete finite Copy5 task; Runtime retains the unchanged outer supervisor."""
import argparse
import math
import os
from pathlib import Path
import signal
import sys
import time
import traceback

NATURAL = Path(__file__).resolve().parents[1]
for directory in (NATURAL.parents[2], NATURAL, NATURAL / "forward_process_interface_v1",
                  NATURAL / "video_forward_owner_v1"):
    sys.path.insert(0, str(directory))
from shared_capture_copy_catalog_qualification_v1.q_io import (
    read, write, identity, freeze_sources, check_after, resources, preserve_failure, bound_time)
from shared_capture_copy_pruned_run_v1.run_common import source_scope, PHASES


def arguments(started):
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full", *PHASES), required=True)
    for name in ("repo", "source-freeze", "freeze-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    for name in ("inputs", "inputs-sha256", "owner-dir", "resume-inputs", "resume-config",
                 "resume-config-sha256", "anchor"):
        parser.add_argument("--" + name)
    parser.add_argument("--deadline", type=float)
    parser.add_argument("--parent-pid", type=int)
    args = parser.parse_args()
    args.repo = Path(args.repo).resolve(strict=True)
    args.output = Path(args.output).resolve()
    args.source_freeze = Path(args.source_freeze).resolve(strict=True)
    if Path(__file__).resolve().parents[4] != args.repo:
        raise ValueError("the exact isolated canonical source root")
    fresh = (args.resume_inputs, args.resume_config, args.resume_config_sha256, args.anchor)
    if args.mode == "full":
        if (not args.inputs or not args.inputs_sha256 or any(fresh)
                or args.owner_dir is not None or args.deadline is not None or args.parent_pid is not None):
            raise ValueError("one full original-input task, no caller-fed child state")
        if args.output.exists():
            raise ValueError("one new output directory; no automatic retry")
        args.output.mkdir(mode=0o700, parents=True)
        args.deadline = started + 540
    else:
        if (not args.output.is_dir() or not args.owner_dir
                or type(args.parent_pid) is not int or args.parent_pid != os.getppid()
                or args.deadline is None or not math.isfinite(args.deadline)
                or not time.monotonic() < args.deadline <= started + 540):
            raise ValueError("actual parent and one still-live shared task deadline")
        args.owner_dir = Path(args.owner_dir).resolve(strict=True)
        expected = "failed_owner" if args.mode == "charged_failure" else "normal_owner"
        if (args.output.name != args.mode or args.owner_dir != args.output.parent / expected):
            raise ValueError("fixed phase order and one normal versus one charged-failure owner")
        if args.mode == "suffix":
            if args.inputs or args.inputs_sha256 or not all(fresh):
                raise ValueError("restored child receives only metadata and weights")
        elif not args.inputs or not args.inputs_sha256 or any(fresh):
            raise ValueError("normal and explicit wrong-past phases use the original pinned inputs")
    return args


def expired(signum, frame):
    raise TimeoutError("shared 540-second complete Copy5 task deadline")


def main():
    started = time.monotonic()
    args = arguments(started)
    os.umask(0o077)
    source_pin = sources = None
    primary = None
    complete = False
    report = {"schema": "hepta.copy5-entry-receipt.v1", "mode": args.mode,
        "pid": os.getpid(), "parent_pid": os.getppid(), "passed": False,
        "execution_complete": False, "deadline_monotonic": args.deadline,
        "whole_task_internal_seconds": 540, "whole_scientific_tree_seconds": 600,
        "outer_provider_seconds": 900, "new_training_updates": 0,
        "automatic_retry": False, "secondary_errors": []}
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, max(.001, args.deadline - time.monotonic()))
    try:
        before = resources()
        source_pin, source, sources = freeze_sources(args.repo, args.source_freeze, args.freeze_sha256)
        scope = source_scope(source)
        report.update(source_freeze=source_pin, scope=scope, resources=before)
        write(args.output / ("SOURCE_BEFORE_" + args.mode + ".json"), sources)
        write(args.output / ("RESOURCE_BEFORE_" + args.mode + ".json"), before)
        bound_time(args.deadline)
        if args.mode == "full":
            if "torch" in sys.modules or "numpy" in sys.modules:
                raise ValueError("parent composition does not load models")
            from shared_capture_copy_pruned_run_v1.run_phases import run_all
            report.update(run_all(args, scope, args.deadline))
        else:
            from shared_capture_copy_catalog_qualification_v1.qualify_copy import environment
            report["environment"] = environment()
            from shared_capture_copy_pruned_run_v1.run_phases import run_phase
            report["phase"] = run_phase(args, scope)
        bound_time(args.deadline)
        complete = True
    except BaseException as error:
        primary = error
        report.update(error_type=type(error).__name__, error=str(error)[:1024],
                      traceback=traceback.format_exc(limit=12)[-8192:])
        preserve_failure(args.output / ("ENTRY_FAILED_" + args.mode + ".json"), error,
                         {"report": lambda: report})
        traceback.print_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if sources is not None:
            try:
                write(args.output / ("SOURCE_AFTER_" + args.mode + ".json"), check_after(sources))
                if identity(read(args.source_freeze)) != source_pin:
                    raise ValueError("the complete source/request freeze changed")
                report["resources_after"] = resources()
                report["sources_unchanged"] = True
            except BaseException as secondary:
                report["sources_unchanged"] = False
                report["secondary_errors"].append({"stage": "source/resource after",
                    "type": type(secondary).__name__, "message": str(secondary)[:1024]})
                preserve_failure(args.output / ("FINAL_CHECK_FAILED_" + args.mode + ".json"),
                                 secondary, {"primary": lambda: report.get("error_type")})
        report["entry_seconds"] = time.monotonic() - started
        report["scientific_work_complete_before_final_flush"] = complete
        report["whole_tree_cleanup_and_inclusive_retention_are_external"] = True
        report["passed"] = (complete and primary is None and not report["secondary_errors"]
                            and report.get("sources_unchanged") is True)
        report["execution_complete"] = report["passed"]
        names = (["QUALIFICATION.json"] if args.mode == "full" else []) + [
            "ENTRY_RECEIPT_" + args.mode + ".json"]
        for name in names:
            try:
                write(args.output / name, report)
            except BaseException as secondary:
                report["passed"] = report["execution_complete"] = False
                report["secondary_errors"].append({"stage": "final flush " + name,
                    "type": type(secondary).__name__, "message": str(secondary)[:1024]})
                preserve_failure(args.output / ("FINAL_FLUSH_FAILED_" + args.mode + ".json"),
                                 secondary, {"report": lambda: report})
                traceback.print_exc()
    if time.monotonic() > args.deadline:
        error = TimeoutError("shared task deadline includes final source checks and receipt flush")
        preserve_failure(args.output / ("FINAL_DEADLINE_FAILED_" + args.mode + ".json"),
                         error, {"status_before_own_flush": lambda: report})
        return 1
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

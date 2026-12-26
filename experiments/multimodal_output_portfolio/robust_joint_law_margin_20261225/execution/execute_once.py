"""Actual one-attempt supervisor; admission/wait deadline accounting, not hard real time."""
import time
ENTERED = time.monotonic()
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from outer_support import checked_manifest, copy_members, preserve, record, write
from checked_io import report_error, write_all, write_bytes
from qualification_admission import admit_qualification


def hexadecimal(value, length):
    if len(value) != length or any(x not in "0123456789abcdef" for x in value):
        raise ValueError("An immutable lowercase published identity is required")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--commit", required=True)
    p.add_argument("--executor-manifest", required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--role", choices=("qualify","diagnose"), required=True)
    p.add_argument("--qualification-root", type=Path)
    p.add_argument("--qualification-manifest-sha256")
    args = p.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    process, error, science_passed, terminal = None, None, False, True
    plan, archive_record = None, None
    try:
        hexadecimal(args.commit, 40); hexadecimal(args.executor_manifest, 64)
        here = Path(__file__).resolve().parent
        executor_files = checked_manifest(here, "EXECUTOR_MANIFEST.json", args.executor_manifest)
        copy_members(here, root/"executor", executor_files, "EXECUTOR_MANIFEST.json")
        plan = json.loads((here/"PLAN_FIXED.json").read_bytes())
        role_plan = plan["roles"][args.role]
        source = here.parent
        source_files = checked_manifest(source, "SOURCE_MANIFEST.json", plan["source_manifest"])
        target = copy_members(source, root/"source", source_files, "SOURCE_MANIFEST.json")
        command = [plan["python"], "-I", "-S", "-B", str(target/"run_phase.py"),
            "--output", str(root/"science"), "--source-manifest", plan["source_manifest"],
            "--source-commit", args.commit, "--role", args.role]
        if args.role == "diagnose":
            if args.qualification_root is None or args.qualification_manifest_sha256 is None:
                raise ValueError("Matching completed qualification identity required")
            hexadecimal(args.qualification_manifest_sha256, 64)
            admitted_qualification = admit_qualification(args.qualification_root,
                args.qualification_manifest_sha256,args.commit,plan["source_manifest"])
            retained_qualification = copy_members(args.qualification_root,root/"qualification",
                admitted_qualification["files"],"FILE_MANIFEST.json")
            admit_qualification(retained_qualification,args.qualification_manifest_sha256,
                args.commit,plan["source_manifest"])
            command += ["--qualification-root",str(retained_qualification),
                        "--qualification-manifest-sha256",args.qualification_manifest_sha256]
        elif args.qualification_root is not None or args.qualification_manifest_sha256 is not None:
            raise ValueError("Qualification admits no completed result input")
        deadline = ENTERED + role_plan["outer_deadline_seconds"]
        environment = os.environ.copy()
        for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            environment[key] = "1"
        write(root/"CHILD_INTENT.json", {"command": command, "source_commit": args.commit,
            "source_manifest": plan["source_manifest"], "executor_manifest": args.executor_manifest,
            "role": args.role, "entered_monotonic": ENTERED, "deadline_monotonic": deadline,
            "automatic_retry": False})
        with (root/"stdout.raw").open("xb") as stdout, (root/"stderr.raw").open("xb") as stderr:
            remaining = deadline-time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Admission/I/O consumed the deadline; no child was started")
            process = subprocess.Popen(command, cwd=target, env=environment, stdout=stdout,
                                       stderr=stderr, start_new_session=True)
            terminal = False
            write(root/"CHILD_STARTED.json", {"pid": process.pid, "started_monotonic": time.monotonic()})
            try:
                budget = min(role_plan["child_seconds"], max(.001, deadline-time.monotonic()))
                process.wait(timeout=budget)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=3)
                raise TimeoutError("The fixed child wait budget expired")
            terminal = process.poll() is not None
            if process.returncode != 0:
                raise RuntimeError("The unique child failed; retained return code "+str(process.returncode))
        result = json.loads((root/"science/data/RESULT.json").read_bytes())
        child_process = json.loads((root/"science/PROCESS.json").read_bytes())
        science_passed = (result.get("passed") is True and result.get("role") == args.role
            and result.get("source_manifest") == plan["source_manifest"]
            and result.get("source_commit") == args.commit and child_process.get("status") == "PASSED"
            and child_process.get("error") is None and not child_process.get("finalization_errors"))
        if not science_passed:
            raise ValueError("The completed child lacks its exact successful result identity")
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        finalization_errors = []
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=3)
            except BaseException as stop_error:
                report_error(finalization_errors, "child_stop", stop_error)
        terminal = process is None or process.poll() is not None
        execution = {"role": args.role, "source_commit": args.commit, "science_passed": science_passed,
            "error": error, "child_started": process is not None, "child_terminal": terminal,
            "child_returncode": None if process is None else process.poll(),
            "wall_before_archive_seconds": time.monotonic()-ENTERED,
            "automatic_retry": False, "parent_io_and_scheduler_not_hard_realtime": True,
            "finalization_errors_at_execution_record": list(finalization_errors)}
        try:
            write(root/"EXECUTION.json", execution)
        except BaseException as execution_error:
            report_error(finalization_errors, "execution_record", execution_error)
        try:
            cap = 32 << 20 if plan is None else plan["archive_limit_bytes"]
            archive_record = preserve(root, root.parent/(root.name+".original.zip"), cap)
            for archive_error in archive_record["errors"]:
                finalization_errors.append({"stage": "preserve/"+archive_error["stage"],
                    "type": archive_error["type"], "message": archive_error["message"]})
        except BaseException as archive_error:
            report_error(finalization_errors, "preserve_unexpected", archive_error)
            archive_record = {"preservation_passed": False, "within_fixed_cap": False}
        passed = (science_passed and error is None and terminal and not finalization_errors
            and archive_record.get("preservation_passed", False)
            and archive_record.get("within_fixed_cap", False))
        receipt = {"passed": passed, "execution": execution, "archive": archive_record,
            "finalization_errors": list(finalization_errors),
            "claim_requires_authoritative_exit_code_zero": True,
            "total_wall_seconds": time.monotonic()-ENTERED}
        try:
            write(root.parent/(root.name+".RECEIPT.json"), receipt)
        except BaseException as receipt_error:
            report_error(finalization_errors, "receipt_record", receipt_error)
        passed = passed and not finalization_errors
        completion = {**receipt, "passed": passed,
            "finalization_errors": list(finalization_errors),
            "receipt_write_verified": not any(x["stage"] == "receipt_record" for x in finalization_errors)}
        try:
            write_all(1, (json.dumps(completion, sort_keys=True, allow_nan=False)+"\n").encode())
        except BaseException as output_error:
            report_error(finalization_errors, "completion_stdout", output_error)
            passed = False
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())

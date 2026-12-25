"""Own one fresh stage and close its OS children before publishing its artifact."""
import argparse
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time
import traceback

from common import HERE, PARENT, PLAN, SOURCES, THREADS, identity, read_json, read_plan, require, write_json
from identity import verify

sys.dont_write_bytecode = True
OWNER_SHA = "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"
QUALIFICATION_OPTIONS = ("qualification", "qualification-manifest-sha256", "qualification-terminal",
                        "qualification-terminal-sha256")
PUBLICATION_OPTIONS = ("plan", "freeze-sha256", "publication", "publication-receipt", "publication-receipt-sha256")
FORMAL_OPTIONS = (*QUALIFICATION_OPTIONS, "load-attestation", "load-attestation-sha256")


def options(args, names):
    return [item for name in names for item in ("--" + name, str(getattr(args, name.replace("-", "_"))))]


def manifest_gate(root, expected_sha=None):
    root = Path(root)
    actual_manifest = identity(root / "MANIFEST.json")
    require(expected_sha is None or actual_manifest["sha256"] == expected_sha, "Expected completed manifest")
    value = read_json(root / "MANIFEST.json")
    require(value["output_complete"] is True and "MANIFEST.json" not in value["files"], "Closed manifest excludes itself")
    observed = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "No linked artifact members")
        if path.is_file() and path != root / "MANIFEST.json":
            observed[path.relative_to(root).as_posix()] = identity(path)
        else:
            require(path.is_file() or path.is_dir(), "Only ordinary artifact files/directories")
    require(observed == value["files"], "Every artifact member and no extra bytes")
    return actual_manifest


def publication_gate(args):
    receipt = Path(args.publication_receipt)
    observed = identity(receipt)
    require(observed["sha256"] == args.publication_receipt_sha256, "Fixed parent publication receipt")
    value = read_json(receipt)
    require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication)
            and value["schema"] == "hepta.raw96.wholepath.publication.v1"
            and value["publication"] == args.publication
            and value["source_freeze_sha256"] == args.freeze_sha256
            and value["remote_content_and_git_blobs_verified"] is True, "Parent's exact source publication")
    names = (*SOURCES, "SOURCE_FREEZE.json")
    require(set(value["files"]) == set(names)
            and {name: identity(HERE / name) for name in names} == value["files"],
            "Published 17 sources/protocols and exact freeze bytes")
    return dict(receipt=observed, publication=args.publication,
                verification_scope="Parent Git evidence; this stage verifies receipt and all local published bytes")


def owned_stage(args, output, kind, command, wait_seconds):
    output = Path(output).absolute()
    require(all(not p.is_symlink() for p in (output, *output.parents)), "No linked requested output components")
    output = output.resolve()
    plan = read_plan(args.plan)
    protected = [HERE, PARENT, Path(plan["assets"]), Path(plan["audit_root"])]
    require(all(not output.is_relative_to(p.resolve()) and not p.resolve().is_relative_to(output) for p in protected),
            "New stage output must not overlap retained scientific source/input directories")
    require(all(not p.is_symlink() for p in (output, *output.parents)), "No linked output components")
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    started, owner, failed, wait_confirmed = time.monotonic(), None, True, False
    role = "qualification" if kind == "qualification" else "full"
    record = dict(schema="hepta.raw96.wholepath.owned-stage.v1", kind=kind, source_role=role,
        source_freeze_sha256=args.freeze_sha256, source_publication=args.publication, command=command,
        started_utc=datetime.now(timezone.utc).isoformat(), automatic_retry=False, output_complete=False,
        timed_out=False, wait_limit_seconds=wait_seconds, actual_popen_wait_return=None,
        wait_scope="Leader wait only; identity I/O and owned cleanup are separately observed",
        external_runtime_terminal_required=kind != "worker")
    write_json(output / "START.json", record)
    events, journal_errors, journal = [], [], None
    try:
        journal = (output / "events.jsonl").open("x", encoding="utf-8")
    except BaseException:
        journal_errors.append(traceback.format_exc())

    def emit(value):
        entry = dict(elapsed_seconds=time.monotonic() - started, **value)
        events.append(entry)
        if journal_errors:
            return
        try:
            journal.write(json.dumps(entry, sort_keys=True, allow_nan=False) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        except BaseException:
            journal_errors.append(traceback.format_exc())
    try:
        require(kind in ("qualification", "formal", "worker") and sys.flags.optimize == 0
                and sys.version_info[:3] == (3, 14, 4) and Path(sys.executable).resolve() == Path(plan["python"]).resolve()
                and all(os.environ.get(name) == "1" for name in THREADS), "Fixed nonoptimized isolated owner/child environment")
        require(not journal_errors, "Journal opened without an error")
        record["plan_identity"] = identity(args.plan)
        record["publication_binding"] = publication_gate(args)
        record["identity_before"] = verify(plan, args.freeze_sha256, role)
        require(shutil.disk_usage(output).free >= ((8 << 30) if kind == "formal" else (512 << 20)),
                "Predeclared actual output disk reserve")
        if kind == "formal":
            from timing_driver import qualification_gate
            record["qualification_gate_before"] = qualification_gate(args)
        helper = PARENT / "hia_wrapper_v2_20261221/ownership.py"
        require(identity(helper)["sha256"] == OWNER_SHA, "Previously reviewed ownership helper")
        spec = importlib.util.spec_from_file_location("wholepath_owned_stage", helper)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        owner = module.Owner(emit)
        owner.prepare()
        require(not journal_errors, "Journal healthy after ownership preparation")
        with (output / "stdout.txt").open("xb") as stdout, (output / "stderr.txt").open("xb") as stderr:
            owner.launch(command, stdout, stderr)
            require(not journal_errors, "Journal healthy after actual child creation")
            record["timed_out"] = owner.wait_leader(wait_seconds)
        failed = record["timed_out"]
    except BaseException:
        failed = True
        record["first_failure"] = traceback.format_exc()
        emit(dict(event="stage_failure", failure=record["first_failure"]))
    if owner is not None and owner.process is not None:
        try:
            owner.terminate_group_once()
        except BaseException:
            failed = True
            record["group_cleanup_failure"] = traceback.format_exc()
        terminal = None
        try:
            terminal, deadline = owner.observe_leader(), time.monotonic() + 5
            while terminal is None and time.monotonic() < deadline:
                time.sleep(0.01)
                terminal = owner.observe_leader()
        except BaseException:
            failed = True
            record["terminal_observation_failure"] = traceback.format_exc()
        finally:
            try:
                record["actual_popen_wait_return"] = owner.reap_leader()
                require(terminal is not None and terminal.si_pid == owner.process.pid
                        and terminal.si_code in (os.CLD_EXITED, os.CLD_KILLED, os.CLD_DUMPED),
                        "Kernel terminal is observed before actual Popen.wait")
                record["kernel_terminal"] = {k: getattr(terminal, k) for k in
                    ("si_pid", "si_uid", "si_signo", "si_status", "si_code")}
                expected = terminal.si_status if terminal.si_code == os.CLD_EXITED else -terminal.si_status
                record["kernel_expected_returncode"] = expected
                require(record["actual_popen_wait_return"] == expected, "OS terminal and actual wait return agree")
                wait_confirmed = True
            except BaseException:
                failed = True
                record["wait_failure"] = traceback.format_exc()
        try:
            record["descendant_cleanup"] = owner.drain_adopted()
        except BaseException:
            failed = True
            record["descendant_failure"] = traceback.format_exc()
    else:
        record["no_child_created"] = True
    cleanup = record.get("descendant_cleanup", {})
    closed = wait_confirmed and cleanup.get("complete") is True and cleanup.get("final_waitid") == "ECHILD" and cleanup.get("observed") == []
    failed |= not closed or record["actual_popen_wait_return"] != 0
    try:
        record["identity_after"] = verify(plan, args.freeze_sha256, role)
        require(record["identity_after"] == record["identity_before"]
                and identity(args.plan) == record["plan_identity"] and read_plan(args.plan) == plan
                and publication_gate(args) == record["publication_binding"], "Stage source/plan/publication unchanged")
        if kind == "formal":
            require(qualification_gate(args) == record["qualification_gate_before"], "Completed qualification unchanged")
        if not failed:
            record["child_manifest"] = manifest_gate(output / "inner")
            child = read_json(output / "inner/RESULT.json")
            schema_kind = {"worker": "worker", "qualification": "qualification", "formal": "timing-driver"}[kind]
            require(child["schema"] == "hepta.raw96.wholepath." + schema_kind + ".v1"
                    and child["passed"] is True and child["exit_code"] == 0
                    and child["source_freeze_sha256"] == args.freeze_sha256, "Complete successful child science/result")
            record["child_result"] = identity(output / "inner/RESULT.json")
    except BaseException:
        failed = True
        record["postflight_failure"] = traceback.format_exc()
    emit(dict(event="stage_finalization", process_outputs_closed=closed, gates_passed_before_journal_close=not failed))
    journal_closed = False
    try:
        if journal is not None:
            journal.close()
            require(journal.closed, "Journal close confirmed")
            journal_closed = True
    except BaseException:
        journal_errors.append(traceback.format_exc())
    failed |= bool(journal_errors) or not journal_closed
    complete = closed and journal_closed and not journal_errors
    record.update(passed=not failed, exit_code=int(failed), output_complete=complete, snapshot_only=not complete,
        process_outputs_closed=closed, wait_confirmed=wait_confirmed, journal_events=events,
        journal_errors=journal_errors, journal_close_confirmed=journal_closed, elapsed_seconds=time.monotonic() - started,
        ended_utc=datetime.now(timezone.utc).isoformat())
    write_json(output / "RESULT.json", record)
    files = {p.relative_to(output).as_posix(): identity(p) for p in sorted(output.rglob("*")) if p.is_file()}
    require("MANIFEST.json" not in files, "Outer manifest never includes itself")
    write_json(output / "MANIFEST.json", dict(output_complete=complete, files=files))
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*PUBLICATION_OPTIONS, "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--phase", choices=("qualification", "formal"), required=True)
    for name in FORMAL_OPTIONS:
        parser.add_argument("--" + name)
    args = parser.parse_args()
    if args.phase == "formal":
        require(all(getattr(args, name.replace("-", "_")) for name in FORMAL_OPTIONS), "Explicit completed qualification and load gate")
    for name in THREADS:
        os.environ[name] = "1"
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    plan, output = read_plan(args.plan), Path(args.output).absolute()
    script = "qualify.py" if args.phase == "qualification" else "timing_driver.py"
    names = ("plan", "freeze-sha256") if args.phase == "qualification" else (*PUBLICATION_OPTIONS, *FORMAL_OPTIONS)
    command = [plan["python"], "-B", str(HERE / script), *options(args, names), "--output", str(output / "inner")]
    limit = PLAN["qualification_wait_seconds"] if args.phase == "qualification" else PLAN["whole_driver_seconds"]
    result = owned_stage(args, output, args.phase, command, limit)
    print(json.dumps({key: result[key] for key in ("passed", "exit_code", "output_complete", "elapsed_seconds")}), flush=True)
    return result["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())

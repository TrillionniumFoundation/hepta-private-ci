"""Fresh owner for the one finite qualification; no model or Torch import here."""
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

from common import HERE, PLAN, THREADS, identity, manifest_gate, read_json, require, save_manifest, write_json
from identity import publication_gate, verify

sys.dont_write_bytecode = True
OPTIONS = ("freeze-sha256", "publication", "publication-receipt", "publication-receipt-sha256")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*OPTIONS, "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--phase", choices=("qualification",), required=True)
    args = parser.parse_args()
    for key in THREADS:
        os.environ[key] = "1"
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    output = Path(args.output).absolute()
    require(not any(p.is_symlink() for p in (output, *output.parents)), "No linked output path")
    require(not output.is_relative_to(HERE) and not HERE.is_relative_to(output), "New output outside source")
    binding = read_json(HERE / "ENVIRONMENT_BINDING.json")
    protected = [HERE, Path(binding["files"]["generation_source"]["path"]).parent,
        Path(binding["files"]["modeling_source"]["path"]).parent,
        Path(binding["files"]["owner"]["path"]).parent,
        Path(binding["files"]["python"]["path"]).parent.parent]
    require(all(not output.is_relative_to(p.resolve()) and not p.resolve().is_relative_to(output)
                for p in protected), "Reject retained-input/runtime overlap before any output write")
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    started, owner, failed, wait_confirmed = time.monotonic(), None, True, False
    record = dict(schema="hepta.omni.sampler.outer.v1", phase=args.phase, plan=PLAN,
        source_publication=args.publication, source_freeze_sha256=args.freeze_sha256,
        started_utc=datetime.now(timezone.utc).isoformat(), automatic_retry=False,
        passed=False, exit_code=1, output_complete=False, timed_out=False,
        actual_popen_wait_return=None, external_runtime_terminal_required=True,
        wait_scope="180s child leader wait; preflight I/O and owned cleanup separately observed")
    write_json(output / "START.json", record)
    events, journal_errors, journal = [], [], None
    try:
        journal = (output / "events.jsonl").open("x", encoding="utf-8")
    except BaseException:
        journal_errors.append(traceback.format_exc())

    def emit(value):
        item = dict(elapsed_seconds=time.monotonic() - started, **value)
        events.append(item)
        if journal_errors:
            return
        try:
            journal.write(json.dumps(item, sort_keys=True, allow_nan=False) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        except BaseException:
            journal_errors.append(traceback.format_exc())

    try:
        require(not journal_errors and sys.flags.optimize == 0 and sys.version_info[:3] == (3, 14, 4),
                "Fresh nonoptimized existing interpreter")
        require(not any(n == "torch" or n.startswith("torch.") or n == "numpy" or n.startswith("numpy.")
                        for n in sys.modules), "Outer never imports scientific packages")
        require(Path(sys.executable).resolve() == Path(binding["files"]["python"]["path"]), "Fixed interpreter path")
        require(shutil.disk_usage(output).free >= 512 << 20, "At least 512 MiB on the actual ROG output volume")
        record["publication_before"] = publication_gate(args.publication, args.publication_receipt,
            args.publication_receipt_sha256, args.freeze_sha256)
        record["identity_before"] = verify(args.freeze_sha256)
        helper = Path(binding["files"]["owner"]["path"])
        require(identity(helper)["sha256"] == "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372",
                "Unchanged previously reviewed Owner")
        spec = importlib.util.spec_from_file_location("omni_sampler_owned_child", helper)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        owner = module.Owner(emit)
        owner.prepare()
        require(not journal_errors, "Ownership preparation journal healthy")
        command = [binding["files"]["python"]["path"], "-B", str(HERE / "run_contract.py")]
        command += [item for name in OPTIONS for item in ("--" + name, getattr(args, name.replace("-", "_")))]
        command += ["--output", str(output / "inner")]
        record["command"] = command
        write_json(output / "COMMAND.json", command)
        with (output / "stdout.txt").open("xb") as stdout, (output / "stderr.txt").open("xb") as stderr:
            owner.launch(command, stdout, stderr)
            require(not journal_errors, "Actual child launch journal healthy")
            record["timed_out"] = owner.wait_leader(PLAN["inner_wait_seconds"])
        failed = record["timed_out"]
    except BaseException:
        failed = True
        record["first_failure"] = traceback.format_exc()
        emit(dict(event="outer_failure", failure=record["first_failure"]))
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
                        "Real WNOWAIT terminal before Popen.wait")
                record["kernel_terminal"] = {k: getattr(terminal, k) for k in
                    ("si_pid", "si_uid", "si_signo", "si_status", "si_code")}
                expected = terminal.si_status if terminal.si_code == os.CLD_EXITED else -terminal.si_status
                require(record["actual_popen_wait_return"] == expected, "Actual wait agrees with kernel terminal")
                record["kernel_expected_returncode"] = expected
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
        record["identity_after"] = verify(args.freeze_sha256)
        record["publication_after"] = publication_gate(args.publication, args.publication_receipt,
            args.publication_receipt_sha256, args.freeze_sha256)
        require(record["identity_after"] == record.get("identity_before") and record["publication_after"]
                == record.get("publication_before"), "Outer source/input/publication bytes unchanged")
        if not failed:
            record["child_manifest"] = manifest_gate(output / "inner")
            child = read_json(output / "inner/RESULT.json")
            require(child["schema"] == "hepta.omni.sampler.inner.v1" and child["passed"] is True
                    and child["exit_code"] == 0 and child["output_complete"] is True
                    and child["source_publication"] == args.publication
                    and child["source_freeze_sha256"] == args.freeze_sha256, "Closed successful fixed inner qualification")
            require(child["fraction"]["cases"] == 36 and child["fraction"]["atoms"] == 144
                    and child["torch"]["cases"] == 9 and child["torch"]["spy_forwards"] == 14,
                    "Observed finite budgets, including declared negative cases")
            record["child_result"] = identity(output / "inner/RESULT.json")
            record["observed"] = dict(fraction_cases=36, atoms=144, torch_cases=9, spy_forwards=14)
    except BaseException:
        failed = True
        record["postflight_failure"] = traceback.format_exc()
    emit(dict(event="outer_finalization", process_outputs_closed=closed, gates_passed_before_close=not failed))
    journal_closed = False
    try:
        if journal is not None:
            journal.close()
            journal_closed = journal.closed
    except BaseException:
        journal_errors.append(traceback.format_exc())
    failed |= bool(journal_errors) or not journal_closed
    complete = closed and journal_closed and not journal_errors
    record.update(passed=not failed, exit_code=int(failed), output_complete=complete, snapshot_only=not complete,
        process_outputs_closed=closed, wait_confirmed=wait_confirmed, journal_events=events,
        journal_errors=journal_errors, journal_close_confirmed=journal_closed,
        elapsed_seconds=time.monotonic() - started, ended_utc=datetime.now(timezone.utc).isoformat())
    write_json(output / "RESULT.json", record)
    save_manifest(output, complete)
    print(json.dumps({k: record[k] for k in ("passed", "exit_code", "output_complete", "elapsed_seconds")}), flush=True)
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())

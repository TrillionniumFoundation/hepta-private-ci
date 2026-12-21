"""One owned compiler/worker leader; journaling failure never suppresses cleanup."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
import traceback

from qualification_common import completed, identity, require, save, seal, verify


def run(args, plan, root, phase, owner_class, command, wait_seconds):
    output = Path(root) / phase
    output.mkdir(mode=0o700, exist_ok=False)
    record = dict(schema="hepta.ordered-f64-actor.owned-stage.v1", phase=phase,
        source_publication=args.publication, source_freeze_sha256=args.freeze_sha256,
        command=command, wait_seconds=wait_seconds, actual_popen_wait_return=None,
        timed_out=False, automatic_retry=False, passed=False, exit_code=1,
        output_complete=False, started_utc=datetime.now(timezone.utc).isoformat())
    save(output / "START.json", record)
    started, owner, journal, failed, waited = time.monotonic(), None, None, True, False
    events, journal_errors = [], []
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
        require(not journal_errors, "Journal opens before any child creation")
        _, _, record["identity_before"] = verify(args)
        owner = owner_class(emit)
        owner.prepare()
        require(not journal_errors, "Successful ownership journal before launch")
        with (output / "stdout.txt").open("xb") as stdout, (output / "stderr.txt").open("xb") as stderr:
            owner.launch(command, stdout, stderr)
            require(not journal_errors, "Any post-launch journal error still goes through cleanup")
            record["timed_out"] = owner.wait_leader(wait_seconds)
        failed = record["timed_out"]
    except BaseException:
        record["first_failure"] = traceback.format_exc()
        failed = True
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
                        "Kernel terminal observed before actual Popen.wait")
                expected = terminal.si_status if terminal.si_code == os.CLD_EXITED else -terminal.si_status
                record["kernel_expected_returncode"] = expected
                record["kernel_terminal"] = {key: getattr(terminal, key) for key in
                    ("si_pid", "si_uid", "si_signo", "si_status", "si_code")}
                require(record["actual_popen_wait_return"] == expected, "Actual wait matches original child terminal")
                waited = True
            except BaseException:
                failed = True
                record["wait_failure"] = traceback.format_exc()
        try:
            record["descendant_cleanup"] = owner.drain_adopted()
        except BaseException:
            failed = True
            record["descendant_cleanup_failure"] = traceback.format_exc()
    else:
        record["no_child_created"] = True
    cleanup = record.get("descendant_cleanup", {})
    closed = (waited and cleanup.get("complete") is True and cleanup.get("final_waitid") == "ECHILD"
              and cleanup.get("observed") == [])
    failed |= not closed or record["actual_popen_wait_return"] != 0
    try:
        _, _, record["identity_after"] = verify(args)
        require(record["identity_after"] == record["identity_before"], "Stage source/host/input closure unchanged")
        for name in ("stdout.txt", "stderr.txt"):
            if (output / name).is_file():
                with (output / name).open("rb") as stream:
                    os.fsync(stream.fileno())
        if not failed:
            child, child_manifest = completed(output / "inner")
            require(child["schema"] == "hepta.ordered-f64-actor." + phase + ".v1"
                    and child["source_freeze_sha256"] == args.freeze_sha256
                    and child["publication"] == args.publication, "Actual completed child has the fixed role and source")
            record["child_manifest"] = child_manifest
            record["child_result"] = identity(output / "inner/RESULT.json")
    except BaseException:
        failed = True
        record["postflight_failure"] = traceback.format_exc()
    emit(dict(event="stage_finalization", process_outputs_closed=closed, pre_journal_passed=not failed))
    journal_closed = False
    try:
        if journal is not None:
            journal.close()
            require(journal.closed, "Actual journal close")
            journal_closed = True
    except BaseException:
        journal_errors.append(traceback.format_exc())
    failed |= bool(journal_errors) or not journal_closed
    record.update(wait_confirmed=waited, process_outputs_closed=closed,
        descendant_cleanup=record.get("descendant_cleanup", {"complete": False, "final_waitid": "unknown"}),
        journal_events=events, journal_errors=journal_errors, journal_close_confirmed=journal_closed,
        passed=not failed, exit_code=int(failed), output_complete=closed and journal_closed and not journal_errors,
        elapsed_seconds=time.monotonic() - started, ended_utc=datetime.now(timezone.utc).isoformat())
    save(output / "RESULT.json", record)
    seal(output, record["output_complete"])
    return record


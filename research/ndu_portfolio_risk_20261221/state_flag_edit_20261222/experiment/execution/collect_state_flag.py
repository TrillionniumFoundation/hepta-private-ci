"""Run one fixed state-flag child with the retained, explicit owned lifecycle."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec); sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def main():
    parser = argparse.ArgumentParser()
    for name in ("root", "output", "receipt"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "publication", "receipt-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    assert sys.flags.no_site == 1 and sys.flags.isolated == 1 and not sys.flags.optimize
    assert args.output.is_absolute() and not args.output.is_relative_to(args.root)
    args.output.mkdir(exist_ok=False)
    started, owner, gate, before = time.monotonic(), None, None, None
    events, io_errors, errors, streams = [], [], [], []
    record = dict(passed=False, actual_child_exit=None, timed_out=None,
                  child_wait_seconds=600, outer_supervisor_seconds=660, automatic_retry=False)
    journal = (args.output / "events.jsonl").open("x", encoding="utf-8")
    def emit(row):
        events.append(row)
        try:
            journal.write(json.dumps(row, sort_keys=True) + "\n")
            journal.flush(); os.fsync(journal.fileno())
        except BaseException:
            io_errors.append(traceback.format_exc())
    def terminated(signum, frame):
        raise RuntimeError("outer termination requested")
    old_term = signal.signal(signal.SIGTERM, terminated)
    try:
        gate = load("state_flag_gate", args.root / "execution/state_flag_gate.py")
        before = gate.snapshot(args.root, args.freeze_sha256, args.publication, args.receipt, args.receipt_sha256)
        owner = load("state_flag_owner", args.root / "execution/ownership.py").Owner(emit)
        owner.prepare()
        gate.need(not io_errors and time.monotonic() < started + 30, "launch reserve")
        command = [sys.executable, "-I", "-B", str(args.root / "execution/run_state_flag.py"),
                   "--root", str(args.root), "--output", str(args.output / "science"),
                   "--receipt", str(args.receipt), "--receipt-sha256", args.receipt_sha256,
                   "--publication", args.publication, "--freeze-sha256", args.freeze_sha256]
        gate.save(args.output / "CHILD_REQUEST.json", dict(argv=command))
        streams = [(args.output / name).open("xb") for name in ("stdout.bin", "stderr.bin")]
        owner.launch(command, *streams)
        gate.need(not io_errors, "launch journal")
        record["timed_out"] = owner.wait_leader(600)
    except BaseException:
        errors.append(traceback.format_exc())
    finally:
        if owner is not None and owner.process is not None:
            for name, action in (("group", owner.terminate_group_once), ("wait", owner.reap_leader),
                                 ("adopted", owner.drain_adopted)):
                try:
                    value = action()
                    if name == "wait": record["actual_child_exit"] = value
                    if name == "adopted": record["descendant_cleanup"] = value
                except BaseException:
                    errors.append(traceback.format_exc())
        for stream in streams:
            for action in (stream.flush, lambda s=stream: os.fsync(s.fileno()), stream.close):
                try: action()
                except BaseException: io_errors.append(traceback.format_exc())
        try:
            if gate is None or before is None:
                raise RuntimeError("initial gate incomplete")
            record["identity_after"] = gate.snapshot(args.root, args.freeze_sha256, args.publication,
                                                     args.receipt, args.receipt_sha256)
            gate.need(record["identity_after"] == before, "source/runtime changed")
            inner = args.output / "science"
            actual = gate.inventory(inner)
            manifest = json.loads((inner / "MANIFEST.json").read_text())
            gate.need(manifest == {n: row for n, row in actual.items() if n != "MANIFEST.json"}, "child manifest")
            result = json.loads((inner / "RESULT.json").read_text())
            gate.need(result["passed"] is True and result["seeds"] == [7103, 8207, 9301]
                      and result["grid"] == list(range(-32, 33, 2))
                      and result["backward_calls"] == result["optimizer_updates"] == 0
                      and sum(result["returned_forward_macs"].values()) == 4443389952,
                      "complete declared search")
            record["science"] = dict(result=actual["RESULT.json"], manifest=actual["MANIFEST.json"],
                                     members=len(actual), forward_macs=result["returned_forward_macs"])
        except BaseException:
            errors.append(traceback.format_exc())
        emit(dict(event="collector_finishing", actual_child_exit=record["actual_child_exit"]))
        for action in (journal.flush, lambda: os.fsync(journal.fileno()), journal.close):
            try: action()
            except BaseException: io_errors.append(traceback.format_exc())
        signal.signal(signal.SIGTERM, old_term)
        cleanup = record.get("descendant_cleanup", {})
        complete = (record["actual_child_exit"] is not None and cleanup.get("complete") is True
                    and cleanup.get("final_waitid") == "ECHILD" and cleanup.get("observed") == [] and not io_errors)
        record.update(identity_before=before, events=events, errors=errors, io_errors=io_errors,
                      output_complete=complete, elapsed_before_final_artifacts_seconds=time.monotonic() - started)
        record["passed"] = complete and not errors and record["actual_child_exit"] == 0 and record["timed_out"] is False
        if gate is not None:
            gate.save(args.output / "RESULT.json", record)
            gate.save(args.output / "MANIFEST.json", gate.inventory(args.output))
        else:
            with (args.output / "FAILED_SETUP.json").open("x", encoding="utf-8") as stream:
                json.dump(record, stream, sort_keys=True)
                stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({k: record[k] for k in ("passed", "actual_child_exit", "timed_out", "output_complete")}), flush=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

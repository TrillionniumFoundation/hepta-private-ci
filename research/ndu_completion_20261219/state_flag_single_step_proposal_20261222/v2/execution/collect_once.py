"""Run one fixed scalar-c child with the retained, explicit owned lifecycle."""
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
                  child_wait_seconds=900, outer_supervisor_seconds=960, automatic_retry=False)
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
        load("legacy_gate", args.root / "execution/legacy_gate.py")
        gate = load("scalar_gate", args.root / "execution/scalar_gate.py")
        before = gate.snapshot(args.root, args.freeze_sha256, args.publication, args.receipt, args.receipt_sha256)
        locations = json.loads((args.root / "SOURCE_FREEZE.json").read_text())["locations"]
        gate.need(args.output == Path(locations["outer_output"]), "fixed outer output")
        owner = load("state_flag_owner", args.root / "execution/ownership.py").Owner(emit)
        owner.prepare()
        gate.need(not io_errors and time.monotonic() < started + 30, "launch reserve")
        command = [sys.executable, "-I", "-B", str(args.root / "execution/run_once.py"),
                   "--root", str(args.root), "--output", str(args.output / "science"),
                   "--receipt", str(args.receipt), "--receipt-sha256", args.receipt_sha256,
                   "--publication", args.publication, "--freeze-sha256", args.freeze_sha256]
        gate.save(args.output / "CHILD_REQUEST.json", dict(argv=command))
        streams = [(args.output / name).open("xb") for name in ("stdout.bin", "stderr.bin")]
        launch_clock = time.monotonic(); science_deadline = launch_clock + 900
        record.update(science_launch_clock=launch_clock, science_deadline=science_deadline)
        owner.launch(command, *streams)
        gate.need(not io_errors, "launch journal")
        owner_timeout = owner.wait_leader(max(0.0, science_deadline - time.monotonic()))
        wait_return = time.monotonic()
        record.update(owner_wait_timed_out=owner_timeout, wait_return_clock=wait_return,
                      deadline_overrun_at_wait_return=wait_return >= science_deadline,
                      timed_out=owner_timeout or wait_return >= science_deadline)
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
            driver = json.loads((inner / "DRIVER_RESULT.json").read_text())
            gate.need(driver["passed"] is True and driver["science_called"] is True
                      and driver["boundary"]["passed"] is True
                      and (driver["boundary"]["cases"], driver["boundary"]["checks"]) == (31, 71),
                      "complete boundary and driver")
            gate.need(result["passed"] is True and result["plan"]["seeds"] == [7103, 8207, 9301]
                      and result["backward_calls"] == result["optimizer_updates"] == result["rng_calls"] == 0
                      and sum(result["returned_forward_MAC"].values()) == 1152172032
                      and result["completed_work"]["metric_rows"] == 6144
                      and len(result["results"]) == 3
                      and all(r["passed"] and r["complete_inputs"] == 512 for r in result["results"]),
                      "complete declared scalar validation; gains may be negative")
            record["science"] = dict(result=actual["RESULT.json"], manifest=actual["MANIFEST.json"],
                                     driver=actual["DRIVER_RESULT.json"], members=len(actual),
                                     forward_macs=result["returned_forward_MAC"])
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

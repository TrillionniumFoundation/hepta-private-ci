"""One owned child; pass requires actual wait, ECHILD, source identity and saved-output closure."""
import argparse
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback

BOOTSTRAP_SHA = "d720b2e635b16c253481bcb08beab6cf8459c1f82c107b6779e4d7d5531f4242"


def main():
    started, wall, cpu = time.monotonic(), time.perf_counter_ns(), time.process_time_ns()
    parser = argparse.ArgumentParser()
    for name in ("root", "output", "receipt", "cache"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "publication", "receipt-sha256"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--phase", choices=("science",), required=True)
    a = parser.parse_args()
    LIMITS, plan, locations = None, None, None
    owner, boot, gate, before, journal, old_term = None, None, None, None, None, None
    events, io_errors, errors, streams = [], [], [], []
    record = dict(passed=False, actual_child_exit=None, timed_out=None, output_complete=False,
                  limits=None, phase=a.phase, first_error=None, automatic_retry=False, tool_terminal_observed_here=False)
    made = False

    def emit(row):
        events.append(dict(clock=time.monotonic(), **row))
        try:
            journal.write(json.dumps(events[-1], sort_keys=True) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        except BaseException:
            io_errors.append(traceback.format_exc())

    def failure():
        text = traceback.format_exc()
        errors.append(text)
        if record["first_error"] is None:
            record["first_error"] = text

    def terminate(signum, frame):
        record["timed_out"] = True
        raise TimeoutError("collector_received_SIGTERM")

    try:
        if not a.output.is_absolute() or a.output.is_relative_to(a.root):
            raise ValueError("outer_output_location")
        a.output.mkdir(exist_ok=False)
        made = True
        journal = (a.output / "events.jsonl").open("x", encoding="utf-8")
        old_term = signal.signal(signal.SIGTERM, terminate)
        path = a.root / "execution/bootstrap.py"
        if hashlib.sha256(path.read_bytes()).hexdigest() != BOOTSTRAP_SHA:
            raise ValueError("bootstrap_before_import")
        spec = importlib.util.spec_from_file_location("bootstrap", path)
        boot = importlib.util.module_from_spec(spec)
        sys.modules["bootstrap"] = boot
        spec.loader.exec_module(boot)
        boot.initialize_cache(a.cache)
        f, _ = boot.frozen(a.root, a.freeze_sha256, a.publication, a.receipt, a.receipt_sha256)
        for name in ("legacy_gate", "runtime_extra", "contract", "upstream", "gate"):
            boot.load(name, a.root / "execution" / (name + ".py"))
        gate = sys.modules["gate"]
        plan, LIMITS, locations = sys.modules["contract"].select(f, a.phase)
        record["limits"] = LIMITS
        boot.need(a.output == Path(locations["outer_output"]) and a.cache == Path(locations["outer_cache"]),
                  "fixed_outer_contract")
        before, _, _ = gate.snapshot(a.root, a.freeze_sha256, a.publication, a.receipt, a.receipt_sha256, a.cache, a.phase)
        disk = os.statvfs(a.output)
        boot.need(disk.f_bavail * disk.f_frsize >= LIMITS["start_free_bytes"], "initial_disk_reserve")
        owner = boot.load("root_law_bias_owner", a.root / "execution/ownership.py").Owner(emit)
        owner.prepare()
        boot.need(not io_errors and time.monotonic() < started + LIMITS["prelaunch_seconds"], "prelaunch_deadline_and_journal")
        child_cache = Path(locations["child_cache"])
        boot.need(not child_cache.exists() and not child_cache.is_symlink(), "child_cache_absent_before_Popen")
        launch = time.monotonic()
        command = [sys.executable, "-I", "-S", "-B", "-X", "pycache_prefix=" + locations["child_cache"],
                   str(a.root / "execution/run_once.py"), "--root", str(a.root), "--output", str(a.output / "science"),
                   "--receipt", str(a.receipt), "--receipt-sha256", a.receipt_sha256,
                   "--freeze-sha256", a.freeze_sha256, "--publication", a.publication,
                   "--cache", locations["child_cache"], "--phase", a.phase,
                   "--deadline", repr(launch + LIMITS["child_cooperative_seconds"])]
        boot.save(a.output / "CHILD_REQUEST.json", dict(argv=command, launch_clock=launch))
        for name in ("stdout.bin", "stderr.bin"):
            streams.append((a.output / name).open("xb"))
        owner.launch(command, *streams)
        boot.need(not io_errors, "launch_journal")
        timeout = owner.wait_leader(max(0.0, started + LIMITS["owner_wait_seconds"] - time.monotonic()))
        record["timed_out"] = timeout or time.monotonic() >= started + LIMITS["owner_wait_seconds"]
    except BaseException:
        failure()
    finally:
        if owner is not None and owner.process is not None:
            for name, action in (("group", owner.terminate_group_once), ("wait", owner.reap_leader), ("adopted", owner.drain_adopted)):
                try:
                    value = action()
                    if name == "wait":
                        record["actual_child_exit"] = value
                    if name == "adopted":
                        record["descendant_cleanup"] = value
                except BaseException:
                    failure()
        for stream in streams:
            for action in (stream.flush, lambda s=stream: os.fsync(s.fileno()), stream.close):
                try:
                    action()
                except BaseException:
                    io_errors.append(traceback.format_exc())
        try:
            if gate is None or before is None:
                raise RuntimeError("initial_gate_incomplete")
            after, _, f = gate.snapshot(a.root, a.freeze_sha256, a.publication, a.receipt, a.receipt_sha256, a.cache, a.phase)
            record["identity_after"] = after
            boot.need(before == after, "outer_source_runtime_input_identity")
            closed = boot.load("root_law_saved_outputs", a.root / "execution/saved_outputs.py")
            def saved_checkpoint():
                boot.need(time.monotonic()<started+LIMITS["final_return_seconds"],"saved_refold_deadline")
                disk=os.statvfs(a.output)
                boot.need(disk.f_bavail*disk.f_frsize>=LIMITS["keep_free_bytes"],"saved_refold_keep_free")
            boot.checkpoint=saved_checkpoint
            parent_paths=list(sys.path)
            try:
                sys.path.insert(0,str(a.root/"source"))
                record["science"] = closed.check(boot, a.output, plan, a.phase, a.root)
            finally:
                sys.path[:]=parent_paths
            final_identity,_,_=gate.snapshot(a.root,a.freeze_sha256,a.publication,a.receipt,
                a.receipt_sha256,a.cache,a.phase)
            boot.need(final_identity==before,"source_runtime_inputs_after_all_saved_refold")
            record["saved_module_locations"]=gate.check_modules(a.root,a.phase,False)
            boot.need(time.monotonic() < started + LIMITS["final_return_seconds"], "final_observation_deadline")
        except BaseException:
            failure()
        if journal is not None:
            emit(dict(event="collector_finishing", actual_child_exit=record["actual_child_exit"]))
            for action in (journal.flush, lambda: os.fsync(journal.fileno()), journal.close):
                try:
                    action()
                except BaseException:
                    io_errors.append(traceback.format_exc())
        if old_term is not None:
            signal.signal(signal.SIGTERM, old_term)
        cleanup = record.get("descendant_cleanup", {})
        complete = (record["actual_child_exit"] is not None and cleanup.get("complete") is True
                    and cleanup.get("final_waitid") == "ECHILD" and cleanup.get("observed") == [] and not io_errors)
        record.update(output_complete=complete, identity_before=before, errors=errors, io_errors=io_errors, events=events,
                      before_final_artifacts_wall_ns=time.perf_counter_ns() - wall,
                      before_final_artifacts_cpu_ns=time.process_time_ns() - cpu)
        record["passed"] = complete and not errors and record["actual_child_exit"] == 0 and record["timed_out"] is False
        if made:
            if boot is not None:
                boot.save(a.output / "RESULT.json", record)
                boot.save(a.output / "MANIFEST.json", boot.inventory(a.output))
            else:
                with (a.output / "FAILED_SETUP.json").open("x") as stream:
                    json.dump(record, stream, sort_keys=True)
                    stream.flush()
                    os.fsync(stream.fileno())
        closed = None
        if boot is not None and made and LIMITS is not None:
            actual_files = boot.inventory(a.output)
            if record["passed"]:
                expected_count = (len(record["science"]["files"]) + 10
                                  if a.phase == "science" and plan["schema"] == "hepta.root-law-bias.finite-backtrack-work.v1"
                                  else 127 if a.phase == "science" else 12)
                expected = {"science/" + n for n in record["science"]["files"]} | {
                    "CHILD_REQUEST.json", "events.jsonl", "stdout.bin", "stderr.bin", "RESULT.json", "MANIFEST.json"}
                expected |= set(record["science"]["extra_parent_files"])
                boot.need(set(actual_files) == expected and len(actual_files) == expected_count, "exact_closed_outer_output_set")
            actual_bytes = sum(p["bytes"] for p in actual_files.values())
            closed = dict(files=len(actual_files), bytes=actual_bytes,
                          wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu,
                          scope="Collector entry through completed RESULT/MANIFEST writes and final hash inventory; stdout and H terminal follow.")
            boot.need(actual_bytes <= LIMITS["output_limit_bytes"]
                      and time.monotonic() < started + LIMITS["final_return_seconds"], "closed_output_size_and_deadline")
        print(json.dumps({k: record[k] for k in ("passed", "actual_child_exit", "timed_out", "output_complete", "first_error")}
                         | {"closed_artifacts": closed, "proposal_acceptance": record.get("science", {}).get("acceptance"),
                            "actual_registered_work": record.get("science", {}).get("folded_work")}), flush=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

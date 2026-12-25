"""Own one frozen shared-input batch; retain actual wait and final ECHILD."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
SOURCES = {"collect_once.py", "ownership.py", "EXECUTION_PROTOCOL_ZH.md"}
OWNER_SHA = "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"


def need(ok, label):
    if not ok:
        raise ValueError(label)


def identity(path):
    path = Path(path)
    data = path.read_bytes()
    return dict(path=str(path), resolved_path=str(path.resolve(strict=True)),
                bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def checked(row):
    got = identity(row["path"])
    need(all(got[k] == row[k] for k in ("resolved_path", "bytes", "sha256")), "fixed_identity")
    return got


def dump(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def inventory(root):
    rows = []
    for path in sorted(Path(root).rglob("*")):
        need(not path.is_symlink(), "output_symlink")
        if path.is_dir():
            continue
        need(path.is_file(), "output_regular")
        row = identity(path)
        rows.append(dict(path=str(path.relative_to(root)), bytes=row["bytes"], sha256=row["sha256"]))
    return rows


def snapshot(args):
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and sys.flags.optimize == 0 and __debug__, "I_S_B_no_O")
    need(sys.pycache_prefix is not None, "explicit_cache")
    cache = Path(sys.pycache_prefix)
    need(cache.is_dir() and not cache.is_symlink() and not any(cache.iterdir()), "empty_outer_cache")
    need({p.name for p in HERE.iterdir()} == SOURCES | {"EXECUTION_FREEZE.json"}, "closed_execution")
    need(all(p.is_file() and not p.is_symlink() for p in HERE.iterdir()), "ordinary_execution")
    ef = identity(HERE / "EXECUTION_FREEZE.json")
    need(ef["sha256"] == args.execution_freeze_sha256, "execution_freeze")
    frozen = json.loads((HERE / "EXECUTION_FREEZE.json").read_text())
    need(frozen["schema"] == "hepta.shared-input-joint-step.execution-freeze.v1"
         and set(frozen["sources"]) == SOURCES, "execution_schema")
    ids = [ef]
    for name, row in sorted(frozen["sources"].items()):
        got = identity(HERE / name)
        need(all(got[k] == row[k] for k in ("bytes", "sha256")), "execution_source:" + name)
        ids.append(got)
    need(frozen["sources"]["ownership.py"]["sha256"] == OWNER_SHA, "original_owner")
    loc = frozen["locations"]
    need(str(HERE) == loc["execution"] and str(args.output) == loc["output"]
         and str(cache) == loc["outer_cache"], "fixed_execution_locations")
    sf = checked(frozen["science_freeze"])
    need(sf["path"] == str(Path(loc["science"]) / "SOURCE_FREEZE.json"), "science_location")
    science = json.loads(Path(sf["path"]).read_text())
    gate_path = Path(loc["science"]) / "gate.py"
    gate_id = identity(gate_path)
    need(all(gate_id[k] == science["sources"]["gate.py"][k] for k in ("bytes", "sha256")), "frozen_gate")
    pub = checked(frozen["science_publication"])
    ep = identity(args.execution_publication)
    need(ep["sha256"] == args.execution_publication_sha256, "execution_publication_identity")
    epdata = json.loads(Path(ep["path"]).read_text())
    need(epdata["schema"] == "hepta.shared-input-joint-step.execution-publication.v1"
         and epdata["execution_freeze_sha256"] == ef["sha256"]
         and epdata["all_source_readbacks_equal"] is True and epdata["git_ref_exit_code"] == 0
         and epdata["git_ref_matches_commit"] is True, "actual_execution_publication")
    ids.extend((pub, ep))
    if "gate" not in sys.modules:
        sys.path.insert(0, loc["science"])
        import gate
    else:
        gate = sys.modules["gate"]
    need(str(Path(gate.__file__).resolve()) == str(gate_path.resolve()), "actual_frozen_gate_module")
    inner_args = SimpleNamespace(freeze_sha256=sf["sha256"], publication=pub["path"],
                                 publication_sha256=pub["sha256"])
    inner, _ = gate.snapshot(inner_args, extra_sources=ids)
    return dict(identities=inner["identities"], locations=loc), frozen, science


def load_owner():
    spec = importlib.util.spec_from_file_location("shared_batch_owned_process", HERE / "ownership.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.Owner


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    for name in ("execution-freeze-sha256", "execution-publication", "execution-publication-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    before, frozen, science = snapshot(args)
    output = args.output
    need(output.is_absolute() and not output.is_relative_to(HERE)
         and not HERE.is_relative_to(output), "output_outside_execution")
    output.mkdir(exist_ok=False)
    dump(output / "IDENTITIES_BEFORE.json", before)
    journal = (output / "events.jsonl").open("x", encoding="utf-8")
    events, errors, io_errors, streams = [], [], [], []
    owner, after = None, None
    record = dict(schema="hepta.shared-input-joint-step.execution-result.v1", passed=False,
                  actual_child_exit=None, timed_out=None, science_called=False,
                  child_absolute_seconds=120, supervisor_seconds=180, retry=False)
    def emit(value):
        events.append(value)
        try:
            journal.write(json.dumps(value, allow_nan=False, separators=(",", ":")) + "\n")
            journal.flush(); os.fsync(journal.fileno())
        except BaseException:
            io_errors.append(traceback.format_exc())
    def terminate(signum, frame):
        raise RuntimeError("outer_received_signal_" + str(signum))
    old_term = signal.signal(signal.SIGTERM, terminate)
    try:
        owner = load_owner()(emit); owner.prepare()
        loc = frozen["locations"]
        child_cache = Path(loc["child_cache"])
        need(not child_cache.exists() and not child_cache.is_symlink(), "fresh_child_cache_absent")
        child_cache.mkdir()
        need(not io_errors and time.monotonic() < started + 30, "launch_preparation_30s")
        command = [science["python"]["path"], "-I", "-S", "-B", "-X",
                   "pycache_prefix=" + str(child_cache), str(Path(loc["science"]) / "execute_batch.py"),
                   "--output", str(output / "science"), "--freeze-sha256", frozen["science_freeze"]["sha256"],
                   "--publication", frozen["science_publication"]["path"],
                   "--publication-sha256", frozen["science_publication"]["sha256"]]
        dump(output / "CHILD_REQUEST.json", dict(argv=command, source_freeze_sha256=frozen["science_freeze"]["sha256"]))
        streams = [(output / name).open("xb") for name in ("stdout.bin", "stderr.bin")]
        launch_clock = time.monotonic(); deadline = launch_clock + 120
        need(launch_clock < started + 30, "launch_deadline_after_preparation")
        record.update(science_launch_clock=launch_clock, science_deadline=deadline)
        owner.launch(command, *streams); record["science_called"] = True
        need(not io_errors, "launch_log_failure")
        timed = owner.wait_leader(max(0.0, deadline - time.monotonic()))
        record.update(timed_out=timed or time.monotonic() >= deadline,
                      owner_wait_timed_out=timed, wait_return_clock=time.monotonic())
    except BaseException:
        errors.append(traceback.format_exc())
    finally:
        if owner is not None and owner.process is not None:
            for phase, action in (("group", owner.terminate_group_once), ("wait", owner.reap_leader),
                                  ("adopted", owner.drain_adopted)):
                try:
                    value = action()
                    if phase == "wait": record["actual_child_exit"] = value
                    if phase == "adopted": record["cleanup"] = value
                except BaseException:
                    errors.append(phase + ": " + traceback.format_exc())
        for stream in streams:
            for action in (stream.flush, lambda s=stream: os.fsync(s.fileno()), stream.close):
                try: action()
                except BaseException: io_errors.append(traceback.format_exc())
        try:
            after, _, _ = snapshot(args)
            need(before == after, "fixed_sources_runtime_changed")
            dump(output / "IDENTITIES_AFTER.json", after)
            inner = output / "science"
            rows = inventory(inner)
            manifest = json.loads((inner / "MANIFEST.json").read_text())
            need(manifest == {"files": [r for r in rows if r["path"] != "MANIFEST.json"]}, "complete_child_manifest")
            result = json.loads((inner / "RESULT.json").read_text())
            plan = json.loads((Path(frozen["locations"]["science"]) / "WORK_PLAN.json").read_text())
            need(result["schema"] == "hepta.shared-input-joint-step.science-result.v1"
                 and result["passed"] is True and result["source_input_runtime_before_after_equal"] is True
                 and result["error"] is None and result["io_errors"] == [], "child_result_contract")
            need(result["source_freeze_sha256"] == frozen["science_freeze"]["sha256"]
                 and result["publication_sha256"] == frozen["science_publication"]["sha256"], "child_origin")
            with (inner / "records.jsonl").open() as stream:
                entries = [json.loads(line) for line in stream]
            need(entries == result["artifacts"] and len(entries) == result["artifact_count"],
                 "complete_artifact_ledger")
            for row in entries:
                need(Path(row["name"]).name == row["name"] and row["kind"] == "artifact",
                     "fixed_phase_name")
                got = identity(inner / "phases" / row["name"])
                need(all(got[k] == row[k] for k in ("bytes", "sha256")), "phase_artifact_bytes")
            batch_path = inner / "phases/BATCH_RESULT.json"
            need(identity(batch_path) == result["batch_result"], "saved_batch_result")
            batch = json.loads(batch_path.read_text())
            work = sys.modules["gate"].batch_contract(batch, plan, entries)
            need(result["work"] == work
                 and result["attempted_iterations"] == batch["attempted_iterations"]
                 and result["accepted_iterations"] == batch["accepted_iterations"], "saved_batch_summary")
            record["science_summary"] = {k: result[k] for k in
                ("attempted_iterations", "accepted_iterations", "artifact_count", "work",
                 "status", "cumulative_margin", "independent_final_minus_initial")}
            record["child_manifest"] = identity(inner / "MANIFEST.json")
        except BaseException:
            errors.append(traceback.format_exc())
        emit(dict(event="collector_finishing", actual_child_exit=record["actual_child_exit"]))
        for action in (journal.flush, lambda: os.fsync(journal.fileno()), journal.close):
            try: action()
            except BaseException: io_errors.append(traceback.format_exc())
        signal.signal(signal.SIGTERM, old_term)
        cleanup = record.get("cleanup", {})
        complete = cleanup.get("complete") is True and cleanup.get("final_waitid") == "ECHILD" and cleanup.get("observed") == []
        record.update(events=events, errors=errors, io_errors=io_errors, source_before_after_equal=before == after,
                      child_logs_closed=all(s.closed for s in streams), cleanup_complete=complete,
                      elapsed_before_final_artifacts=time.monotonic() - started)
        record["passed"] = (record["actual_child_exit"] == 0 and record["timed_out"] is False
                            and complete and before == after and not errors and not io_errors
                            and time.monotonic() < started + 175)
        dump(output / "RESULT.json", record)
        dump(output / "MANIFEST.json", dict(files=inventory(output)))
    need(time.monotonic() < started + 175, "deadline_before_stdout")
    print(json.dumps({k: record[k] for k in ("passed", "actual_child_exit", "timed_out", "cleanup_complete")}), flush=True)
    need(time.monotonic() < started + 175, "deadline_after_stdout")
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())



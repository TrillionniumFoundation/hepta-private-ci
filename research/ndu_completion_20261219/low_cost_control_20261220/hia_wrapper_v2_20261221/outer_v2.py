"""Confirm normal completion with ECHILD; no universal descendant-termination claim."""
import argparse
import datetime
import hashlib
import json
import os
import sys
import time
import traceback
from pathlib import Path

OLD_NAMES = ("kernel_spec.py", "native_worker.py", "run_qualification.py", "PROTOCOL.md", "SOURCE_FREEZE.json")
NEW_NAMES = ("ownership.py", "outer_v2.py", "PROTOCOL.md", "SOURCE_FREEZE.json")
OLD_FREEZE = "9b905ea69c4f8e9b6f3af5898c613259bda1670cb3b2a69b37b8770c3a925174"


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def dump(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def snapshot(base, names):
    return {name: identity(base / name) for name in names}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", type=Path, required=True)
    parser.add_argument("--hepta-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    driver, source, output = args.driver.resolve(), args.hepta_source.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    base, started = Path(__file__).resolve().parent, time.monotonic()
    record = {"schema": "hepta.ndu.qualification-outer.v2", "publication": args.publication,
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "timeout_seconds": 180, "leader_reap_grace_seconds": 5, "adopted_wait_grace_seconds": 5,
              "automatic_retry": False, "all_timeout_descendants_termination_guaranteed": False}
    journal = (output / "events.jsonl").open("x", encoding="utf-8")
    def emit(event):
        journal.write(json.dumps({"elapsed_seconds": time.monotonic()-started, **event}, sort_keys=True)+"\n")
        journal.flush()
        os.fsync(journal.fileno())
    owner, failed = None, False
    try:
        if sys.flags.optimize:
            raise RuntimeError("enabled Python assertions required")
        if driver.name != "run_qualification.py":
            raise ValueError("the launched driver must be the frozen run_qualification.py")
        record["old_before"], record["new_before"] = snapshot(driver.parent, OLD_NAMES), snapshot(base, NEW_NAMES)
        assert record["old_before"]["SOURCE_FREEZE.json"]["sha256"] == OLD_FREEZE
        record["launched_driver_identity"] = identity(driver)
        assert record["launched_driver_identity"] == record["old_before"]["run_qualification.py"]
        for directory, names, data in ((driver.parent, OLD_NAMES, record["old_before"]), (base, NEW_NAMES, record["new_before"])):
            freeze = json.loads((directory / "SOURCE_FREEZE.json").read_text())
            assert freeze["files"] == {name: data[name] for name in names[:-1]}
        (output / "v2_sources").mkdir()
        for name in NEW_NAMES:
            (output / "v2_sources" / name).write_bytes((base / name).read_bytes())
        from ownership import Owner
        owner = Owner(emit)
        owner.prepare()
        command = [sys.executable, "-B", str(driver), "--hepta-source", str(source),
                   "--output", str(output / "qualification"), "--linker", "/usr/bin/x86_64-linux-gnu-ld.bfd"]
        record["command"] = command
        dump(output / "START.json", record)
        with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
            owner.launch(command, stdout, stderr)
            record["timed_out"] = owner.wait_leader(180)
    except BaseException:
        failed = True
        record["failure"] = traceback.format_exc()
        emit({"event": "execution_failure", "failure": record["failure"]})
    if owner is not None and owner.process is not None:
        for stage, action in (("group_termination", owner.terminate_group_once),
                              ("driver_exit_code", owner.reap_leader), ("descendant_cleanup", owner.drain_adopted)):
            try:
                record[stage] = action()
            except BaseException:
                failed = True
                record[stage + "_failure"] = traceback.format_exc()
                emit({"event": stage + "_failure", "failure": record[stage + "_failure"]})
        cleanup = record.get("descendant_cleanup", {})
        record["output_complete"] = owner.reaped and cleanup.get("complete") is True
        record["cleanup_incomplete"] = not record["output_complete"]
        failed |= record.get("driver_exit_code") != 0 or record.get("timed_out") is not False
        failed |= not record["output_complete"] or bool(cleanup.get("observed"))
    else:
        failed = True
        record["no_new_leader_created"] = True
        record["output_complete"] = False
    for label, directory, names in (("old", driver.parent, OLD_NAMES), ("new", base, NEW_NAMES)):
        try:
            record[label + "_after"] = snapshot(directory, names)
            assert record[label + "_after"] == record[label + "_before"]
        except BaseException:
            failed = True
            record[label + "_identity_failure"] = traceback.format_exc()
    record["streams"] = {name: identity(output / (name + ".log")) for name in ("stdout", "stderr")
                         if (output / (name + ".log")).exists()}
    record.update(passed=not failed, exit_code=int(failed), elapsed_seconds=time.monotonic()-started,
                  ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    emit({"event": "outer_final", "passed": not failed, "output_complete": record["output_complete"]})
    journal.close()
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", {"output_complete": record["output_complete"],
         "files": {str(p.relative_to(output)): identity(p) for p in sorted(output.rglob("*")) if p.is_file()}})
    print(json.dumps({"passed": not failed, "driver_exit_code": record.get("driver_exit_code"),
                      "output_complete": record["output_complete"], "timed_out": record.get("timed_out")}), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

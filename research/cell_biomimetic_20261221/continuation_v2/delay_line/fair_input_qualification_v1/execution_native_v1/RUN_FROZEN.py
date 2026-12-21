"""Run the approved frozen fair-input native qualification exactly once."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/hepta-cell-8250-delay-fair-input-v1")
SOURCE = ROOT / "source"
OUT = ROOT / "qualification"
RECORDS = ROOT / "execution_native_v1"
FREEZE = "f8fd32e8f2d300f259e7f03ad1deaf9b0215556130162d60e79e80e42975feed"
PINS = "1791b254698502993fb1b08b51682bb2d3366ecda583f05e846518afce6a2043"
ARGV = [
    "/usr/bin/python3", "-B", str(SOURCE / "qualify.py"),
    "--input-pins", str(SOURCE / "INPUT_PINS.json"),
    "--expected-input-pins-sha256", PINS,
    "--source-freeze", str(SOURCE / "SOURCE_FREEZE.json"),
    "--expected-source-freeze-sha256", FREEZE,
    "--output", str(OUT), "--run-native",
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(name, value):
    with (RECORDS / name).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    RECORDS.mkdir(exist_ok=False)
    own_bytes = Path(__file__).read_bytes()
    with (RECORDS / "RUN_FROZEN.py").open("xb") as stream:
        stream.write(own_bytes)
    started = time.perf_counter_ns()
    record = dict(schema="hepta.ring-delay.fair-input-execution.v1", status="FAIL",
                  wrapper_pid=os.getpid(), argv=ARGV, cwd=str(ROOT), python=sys.version,
                  source_commit="846058aec642a58f9057fba17d9d85576a67a9ff",
                  root_go_head="fe90cad5bf02ce591ff21c95d79d83d3b9adeaa5",
                  source_freeze_sha256=FREEZE, input_pins_sha256=PINS,
                  wrapper_sha256=sha(own_bytes), planned_native_calls=2048,
                  attempt=1, rerun=False, training=False, fresh_random_data=False)
    returncode = 1
    try:
        if OUT.exists():
            raise ValueError("qualification output already exists; never overwrite or rerun")
        raw = (SOURCE / "SOURCE_FREEZE.json").read_bytes()
        if sha(raw) != FREEZE:
            raise ValueError("frozen source manifest identity")
        for name, pin in json.loads(raw)["files"].items():
            path = SOURCE / name
            data = path.read_bytes()
            if path.is_symlink() or len(data) != pin["bytes"] or sha(data) != pin["sha256"]:
                raise ValueError("frozen source changed: " + name)
        if sha((SOURCE / "INPUT_PINS.json").read_bytes()) != PINS:
            raise ValueError("input pins changed")
        write("STARTED.json", record)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        with (RECORDS / "qualification.stdout").open("xb") as stdout, \
             (RECORDS / "qualification.stderr").open("xb") as stderr:
            child = subprocess.Popen(ARGV, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                     stdout=stdout, stderr=stderr)
            record["qualification_pid"] = child.pid
            write("CHILD_STARTED.json", dict(pid=child.pid, argv=ARGV, parent=os.getpid()))
            returncode = child.wait()
        record["returncode"] = returncode
        for name in ("qualification.stdout", "qualification.stderr"):
            data = (RECORDS / name).read_bytes()
            record[name] = dict(bytes=len(data), sha256=sha(data))
        result = OUT / "QUALIFICATION.json"
        if result.is_file():
            data = result.read_bytes()
            report = json.loads(data)
            record["qualification_result"] = dict(bytes=len(data), sha256=sha(data),
                                                  status=report.get("status"),
                                                  native_calls=report.get("native_calls"))
            if returncode == 0 and report.get("status") == "PASS" and report.get("native_calls") == 2048:
                record["status"] = "PASS"
            elif returncode == 0:
                returncode = 1
        elif returncode == 0:
            returncode = 1
    except BaseException:
        record["error"] = traceback.format_exc()
        returncode = 1
    finally:
        record["wrapper_returncode"] = returncode
        record["wall_ns"] = time.perf_counter_ns() - started
        write("EXECUTION.json", record)
        print(json.dumps(record, sort_keys=True))
    return returncode


if __name__ == "__main__":
    sys.exit(main())

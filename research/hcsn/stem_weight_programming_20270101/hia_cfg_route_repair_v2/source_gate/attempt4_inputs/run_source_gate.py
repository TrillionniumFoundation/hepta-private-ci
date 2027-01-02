#!/usr/bin/env python3
"""Run the frozen source controls once and retain every byte stream."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import signal
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parent
SOURCE = BASE / "source"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def snapshot(rows):
    result = []
    for row in rows:
        path = SOURCE / row["path"]
        assert path.is_file() and not path.is_symlink(), row["path"]
        item = identity(path.read_bytes())
        assert item["git_blob"] == row["sha"], row["path"]
        assert path.stat().st_mode & 0o777 == int(row["mode"], 8) & 0o777
        result.append({"path": row["path"], **item})
    return result


def main():
    out = BASE / "attempt4"
    out.mkdir()
    expected = json.loads((BASE / "EXPECTED_SOURCE.json").read_bytes())
    protocol = json.loads((BASE / "PROTOCOL.json").read_bytes())
    report = {"schema": "hepta.hia-cfg-source-gate.result.v1", "passed": False,
              "source_commit": expected["source_commit"], "source_tree": expected["source_tree"],
              "source_view": "fixed Git tree file projection; not a Git checkout",
              "actual_git_head": None, "python": sys.version, "executable": sys.executable,
              "platform": platform.platform(), "commands": [], "historical_qualification_transferred": False,
              "native_qualification_performed": False, "started_unix_ns": time.time_ns(),
              "predecessor": protocol["predecessor"],
              "runner": identity(Path(__file__).read_bytes()),
              "protocol": identity((BASE / "PROTOCOL.json").read_bytes()),
              "expected_source": identity((BASE / "EXPECTED_SOURCE.json").read_bytes())}
    start = time.monotonic()
    before = None
    try:
        assert not (SOURCE / ".git").exists()
        assert expected["source_commit"] == protocol["source_commit"]
        assert expected["source_tree"] == protocol["source_tree"]
        before = snapshot(expected["rows"])
        (out / "SOURCE_BEFORE.json").write_text(json.dumps(before, indent=2) + "\n")
        for index, declared in enumerate(protocol["commands"]):
            assert declared[:3] == ["python", "-I", "-B"] and len(declared) >= 4
            argv = [sys.executable, *declared[1:]]
            label = str(index + 1) + "-" + Path(declared[3]).stem
            then = time.monotonic()
            process = subprocess.Popen(argv, cwd=SOURCE, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, start_new_session=True)
            timed_out = False
            try:
                stdout, stderr = process.communicate(timeout=protocol["timeout_seconds_per_command"])
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, signal.SIGKILL)
                stdout, stderr = process.communicate()
            for suffix, raw in (("stdout", stdout), ("stderr", stderr)):
                (out / (label + "." + suffix)).write_bytes(raw)
            row = {"label": label, "argv": argv, "pid": process.pid, "exit": process.returncode,
                   "timeout": timed_out, "seconds": time.monotonic() - then,
                   "stdout": identity(stdout), "stderr": identity(stderr),
                   "unittest_counts": [int(n) for n in re.findall(rb"Ran ([0-9]+) tests? in ", stderr)]}
            report["commands"].append(row)
            print(json.dumps(row), flush=True)
            assert snapshot(expected["rows"]) == before
        report["passed"] = all(row["exit"] == 0 and not row["timeout"] for row in report["commands"])
    except BaseException as error:
        report["error"] = type(error).__name__ + ": " + str(error)
    finally:
        try:
            after = snapshot(expected["rows"])
            (out / "SOURCE_AFTER.json").write_text(json.dumps(after, indent=2) + "\n")
            report["inputs_unchanged"] = before == after
        except BaseException as error:
            report["inputs_unchanged"] = False
            report["recheck_error"] = type(error).__name__ + ": " + str(error)
        report["controls_unchanged"] = all(
            identity((BASE / name).read_bytes()) == report[field]
            for name, field in (("run_source_gate.py", "runner"),
                                ("PROTOCOL.json", "protocol"), ("EXPECTED_SOURCE.json", "expected_source")))
        report["passed"] = report["passed"] and report["inputs_unchanged"] and report["controls_unchanged"]
        report["finished_unix_ns"] = time.time_ns()
        report["seconds"] = time.monotonic() - start
        (out / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({"passed": report["passed"], "commands": len(report["commands"]),
                          "inputs_unchanged": report["inputs_unchanged"], "seconds": report["seconds"]}),
              flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

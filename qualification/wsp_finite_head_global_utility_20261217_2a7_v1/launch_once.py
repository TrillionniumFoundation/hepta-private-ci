#!/usr/bin/env python3
"""One launch of the frozen mathematical controls under the OS timeout."""
from pathlib import Path
import ast
import hashlib
import json
import os
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
EXPECTED_PROTOCOL = "9c2dcb20fc21cdf1fac3c7889abe66adc18bbc3535e2f24843e0e12cd51bbf70"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("xb") as stream:
        stream.write((json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
        stream.flush()
        os.fsync(stream.fileno())


def main():
    out = ROOT / "launch-v1"
    out.mkdir(mode=0o700)
    began = time.monotonic()
    record = {"status": "FAIL", "execution_started": False, "returncode": None}
    try:
        assert sha(ROOT / "PROTOCOL.json") == EXPECTED_PROTOCOL
        protocol = json.loads((ROOT / "PROTOCOL.json").read_bytes())
        assert sha(ROOT / "run_control.py") == protocol["source_sha256"]
        assert sha(ROOT / "FORMULATION_ZH.md") == protocol["formulation_sha256"]
        ast.parse((ROOT / "run_control.py").read_bytes())
        assert not (ROOT / "output-v1").exists()
        assert sha(Path(sys.executable)) == protocol["profile"]["python_sha256"]
        command = ["/usr/bin/timeout", "--signal=TERM", "--kill-after=2s", "45s",
                   sys.executable, "-I", "-B", str(ROOT / "run_control.py"), EXPECTED_PROTOCOL]
        binding = {
            "command": command, "source_sha256": protocol["source_sha256"],
            "formulation_sha256_verified": protocol["formulation_sha256"],
            "protocol_sha256": EXPECTED_PROTOCOL,
            "launcher_sha256": sha(Path(__file__)),
            "timeout_sha256_observed": sha(Path("/usr/bin/timeout")),
            "timeout_identity_note": "Observed existing OS utility, not a prior byte pin.",
            "workdir": str(ROOT), "attempt": 1,
        }
        write(out / "START.json", binding)
        record["execution_started"] = True
        with (out / "STDOUT.txt").open("xb") as stdout, (out / "STDERR.txt").open("xb") as stderr:
            run = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                 stdout=stdout, stderr=stderr, check=False)
        record["returncode"] = run.returncode
        result_path = ROOT / "output-v1" / "RESULT.json"
        if result_path.is_file():
            result = json.loads(result_path.read_bytes())
            record["result_sha256"] = sha(result_path)
            record["scientific_status"] = result["status"]
            record["counts"] = result.get("counts")
            record["science_wall_seconds"] = result.get("wall_seconds")
            record["passed"] = (run.returncode == 0 and
                                result["status"] == "PASS_TWO_FIXED_MATHEMATICAL_CONTROLS")
        else:
            record["passed"] = False
        if record["passed"]:
            record["status"] = "PASS_COMPLETE_EXIT_ZERO_AND_NUMERIC_ORACLE_AGREEMENT"
    except BaseException as error:
        record["error"] = repr(error)
        record["passed"] = False
    record["outer_wall_seconds"] = time.monotonic() - began
    write(out / "RESULT.json", record)
    print(json.dumps(record, sort_keys=True, allow_nan=False), flush=True)
    return 0 if record.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Single local metadata-fixture run, not a norm qualification."""
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    here = Path(__file__).resolve().parent
    freeze_raw = (here / "FIXTURE_FREEZE.json").read_bytes()
    freeze = json.loads(freeze_raw)
    for name, expected in freeze["files"].items():
        if pin((here / name).read_bytes()) != expected:
            raise ValueError("fixture source mismatch: " + name)
    out = here / "fixtures_q1"
    out.mkdir(mode=0o700, exist_ok=False)
    command = [sys.executable, "-I", "-S", "-B", str(here / "test_final_artifact_gate.py")]
    started = time.monotonic()
    with (out / "stdout.bin").open("xb") as stdout, (out / "stderr.bin").open("xb") as stderr:
        proc = subprocess.run(command, cwd=here, stdout=stdout, stderr=stderr, timeout=30,
                              check=False)
    after = {name: pin((here / name).read_bytes()) for name in freeze["files"]}
    result = {"schema": "hepta.norm159.final-artifact-metadata-fixture-result.v1",
              "passed": proc.returncode == 0 and after == freeze["files"],
              "returncode": proc.returncode, "wall_seconds": time.monotonic() - started,
              "interpreter": {"path": sys.executable, "version": sys.version},
              "command": command, "freeze": pin(freeze_raw), "source_pins_after": after,
              "unittest_methods_planned": 11, "producer_records_are_simulated_fixtures": True,
              "new_norm_HIA_oracle_Core_native_model_calls": 0,
              "logs": {name: pin((out / name).read_bytes()) for name in ("stdout.bin", "stderr.bin")}}
    with (out / "RESULT.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"passed": result["passed"], "result": pin((out / "RESULT.json").read_bytes()),
                      "wall_seconds": result["wall_seconds"]}))
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
    raise SystemExit(main())

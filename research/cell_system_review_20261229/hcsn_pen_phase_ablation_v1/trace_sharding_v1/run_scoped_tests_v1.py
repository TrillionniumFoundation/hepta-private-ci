from pathlib import Path
import datetime
import hashlib
import json
import os
import subprocess
import time
import zipfile

root = Path("/var/tmp/hepta-rsi-1596-recovery/pen-phase-ablation-22e2")
evidence = Path("/var/tmp/hepta-rsi-1596-recovery/pen-trace-sharding-evidence-v1")
out = evidence / "scoped_tests_v1"
out.mkdir(exist_ok=False)
paths = [
    "codex-rs/hepta-neuron/examples/hcsn_pen_phase_ablation.rs",
    "codex-rs/hepta-neuron/examples/hcsn_pen_phase_ablation/model.rs",
    "codex-rs/hepta-neuron/examples/hcsn_pen_phase_ablation/ablation_tests.rs",
    "codex-rs/hepta-neuron/examples/hcsn_pen_phase_ablation/trace_parts.rs",
    "codex-rs/hepta-neuron/examples/hcsn_pen_phase_ablation/trace_parts_tests.rs",
    "codex-rs/hepta-neuron/src/hcsn_pen_phase.rs",
    "codex-rs/hepta-neuron/src/lib.rs",
    "codex-rs/hepta-neuron/tests/hcsn_pen_phase.rs",
    "codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.bin",
    "codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1-rows.bin",
]
def pin(path, relative):
    data = path.read_bytes()
    return {"path": relative, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}
records = [pin(root / path, path) for path in paths]
with zipfile.ZipFile(out / "TESTED_SOURCE.zip", "x", zipfile.ZIP_DEFLATED) as archive:
    for path in paths:
        archive.write(root / path, path)
settings = {"RUSTUP_TOOLCHAIN": "1.96.0", "CARGO_BUILD_JOBS": "2",
            "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_PROFILE_TEST_DEBUG": "0",
            "CARGO_TARGET_DIR": "/var/tmp/hepta-rsi-1596-recovery/production-handoff-4cafa-validation/target"}
env = os.environ.copy()
env.update(settings)
env["PATH"] = str(Path.home() / ".cargo/bin") + ":" + env.get("PATH", "")
command = ["just", "test", "-p", "codex-hepta-neuron", "--example",
           "hcsn_pen_phase_ablation", "--success-output", "immediate"]
result = {"schema": "hepta.hcsn-pen-trace-sharding.actual-scoped-test.v1",
          "base_commit": "22e2aa9fac5d6c4aa230210d52a49c5645db86cc",
          "base_final_receipt_sha256": "ab33a87f1b0806452a181160df5d54c94df6347c5d82a42480b4626ded2cd7d2",
          "host": "rog", "cwd": str(root / "codex-rs"), "command": command,
          "settings": settings, "source_records": records,
          "started_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
          "formal_3498_sample_scientific_run": False,
          "synthetic_3498_storage_boundary_test": True}
(out / "STARTED.json").write_text(json.dumps(result, indent=2) + "\n")
start = time.perf_counter_ns()
with (out / "stdout.txt").open("wb") as stdout, (out / "stderr.txt").open("wb") as stderr:
    completed = subprocess.run(command, cwd=root / "codex-rs", env=env,
                               stdout=stdout, stderr=stderr, check=False)
result.update({"return_code": completed.returncode, "elapsed_ns": time.perf_counter_ns() - start,
               "finished_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()})
for record in records:
    assert pin(root / record["path"], record["path"]) == record
for name in ["stdout.txt", "stderr.txt", "TESTED_SOURCE.zip"]:
    result[name] = pin(out / name, name)
(out / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
print((out / "stderr.txt").read_text()[-12000:])
raise SystemExit(completed.returncode)

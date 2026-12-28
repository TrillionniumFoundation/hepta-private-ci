"""Complete v2 in isolated fixture storage; preserve the earlier rejected invocation."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import time

ROOT = Path("/tmp/pft_ed55cd_same_hidden_v2")
OLD = Path("/tmp/pft_ed55cd_same_hidden_v1")


def identity(path):
    payload = Path(path).read_bytes()
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def dump(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def main():
    previous = ROOT / "execution_v2_incomplete_attempt1"
    assert not previous.exists()
    assert not (ROOT / "execution_v2/RUST_REPORT.json").exists()
    (ROOT / "execution_v2").rename(previous)
    for name in ["SOURCE_FREEZE.json", "EXTERNAL_TYPE_BOUNDARY.json", "run_v2.py"]:
        shutil.copy2(ROOT / name, previous / name)
    incomplete = {"exit_code": 1,
                  "error": (previous / "native.stderr").read_text().strip(),
                  "reason": "Legacy rejection fixture create_new encountered existing malformed fixtures in the v1 prepared directory.",
                  "numerical_outputs_before_rejection": {p.name: identity(p) for p in sorted(previous.glob("rust_*.bin"))},
                  "complete_qualification": False,
                  "scientific_rows_must_not_be_counted_as_additional_independent_data": True}
    dump(previous / "INCOMPLETE_ATTEMPT.json", incomplete)
    input_freeze = json.loads((ROOT / "INPUT_FREEZE.json").read_text())
    inputs = ROOT / "inputs"
    prepare_started = time.monotonic()
    inputs.mkdir(exist_ok=False)
    for relative, expected in input_freeze["files"].items():
        source = OLD / relative
        assert identity(source) == expected, relative
        target = inputs / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        assert identity(target) == expected, relative
    preparation_seconds = time.monotonic() - prepare_started
    freeze = json.loads((ROOT / "SOURCE_FREEZE.json").read_text())
    for relative, expected in freeze["files"].items():
        assert identity(ROOT / "source" / relative) == expected, relative
    binary = ROOT / "target/release/codex-pft-typed-consumer-qualification"
    assert identity(binary)["sha256"] == freeze["binary_sha256"]
    assert identity(ROOT / "compare_same_hidden.py")["sha256"] == freeze["compare_sha256"]
    assert identity(ROOT / "EXTERNAL_TYPE_BOUNDARY.json") == freeze["external_boundary_receipt"]
    freeze["completed_invocation_runner"] = identity(ROOT / "resume_v2.py")
    freeze["incomplete_attempt_manifest"] = identity(previous / "INCOMPLETE_ATTEMPT.json")
    freeze["input_directory_isolated_for_create_new_rejection_fixtures"] = True
    dump(ROOT / "SOURCE_FREEZE.json", freeze)
    env = os.environ.copy()
    env.update(RUSTUP_TOOLCHAIN="stable", OPENBLAS_NUM_THREADS="1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    started = time.monotonic()
    out = ROOT / "execution_v2"
    out.mkdir(exist_ok=False)
    operations = []
    arguments = [str(inputs / "profile"), str(inputs / "prepared"),
                 str(inputs / "parent_head.f32le.bin"), str(out)]
    for label, command in [
        ("native", [str(binary)] + arguments),
        ("independent", ["/usr/bin/python3", str(ROOT / "compare_same_hidden.py")] + arguments),
    ]:
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        t = time.monotonic()
        result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=90)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        (out / (label + ".stdout")).write_text(result.stdout)
        (out / (label + ".stderr")).write_text(result.stderr)
        operations.append({"label": label, "exit_code": result.returncode,
                           "wall_seconds": time.monotonic() - t,
                           "children_cpu_seconds_delta": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
                           "maximum_child_rss_kib_to_date": after.ru_maxrss})
        assert result.returncode == 0, (label, result.stderr)
    output_equality = {p.name: {"v1": identity(OLD / "execution_v1" / p.name), "v2": identity(p)}
                       for p in sorted(out.glob("rust_*.bin"))}
    assert set(output_equality) == {"rust_base.f64le.bin", "rust_hidden_logits.f64le.bin",
                                   "rust_phi.f64le.bin", "rust_fixture_phi.f64le.bin"}
    assert all(x["v1"] == x["v2"] for x in output_equality.values())
    for relative, expected in input_freeze["files"].items():
        assert identity(inputs / relative) == expected, relative
        assert identity(OLD / relative) == expected, relative
    receipt = {"schema": "pft.same-hidden.execution-receipt.v2",
               "source_freeze_sha256": identity(ROOT / "SOURCE_FREEZE.json")["sha256"],
               "input_freeze_sha256": identity(ROOT / "INPUT_FREEZE.json")["sha256"],
               "external_boundary_sha256": identity(ROOT / "EXTERNAL_TYPE_BOUNDARY.json")["sha256"],
               "operations": operations, "pre_receipt_wall_seconds": time.monotonic() - started,
               "input_copy_and_verification_seconds": preparation_seconds,
               "same_96_rows_as_v1": True, "output_bytes_identical_to_v1": output_equality,
               "completed_native_executions": 1, "earlier_incomplete_native_invocations": 1,
               "new_training": False, "new_validation_data": False,
               "full_agentd_crate_build": False}
    dump(out / "EXECUTION_RECEIPT.json", receipt)
    print(json.dumps({"external_boundary_pass": True,
                      "source_freeze": identity(ROOT / "SOURCE_FREEZE.json"),
                      "binary_sha256": freeze["binary_sha256"], "execution": receipt}, allow_nan=False))


if __name__ == "__main__":
    main()

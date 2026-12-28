"""Check the public type boundary, freeze v2, then repeat the fixed 96-row qualification."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import time

ROOT = Path("/tmp/pft_ed55cd_same_hidden_v2")
OLD = Path("/tmp/pft_ed55cd_same_hidden_v1")
RUSTC = "/home/qian-qi/.cargo/bin/rustc"


def identity(path):
    payload = Path(path).read_bytes()
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def dump(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def main():
    env = os.environ.copy()
    env.update(RUSTUP_TOOLCHAIN="stable", OPENBLAS_NUM_THREADS="1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    original_freeze_path = OLD / "SOURCE_FREEZE.json"
    assert identity(original_freeze_path)["sha256"] == "68f5f94587792b617059c7fc1e7ee6ac114779d2c1b28d5f00b72a4277a6e143"
    original = json.loads(original_freeze_path.read_text())
    changed = []
    sources = {}
    for relative, expected in original["files"].items():
        assert identity(OLD / "source" / relative) == expected, relative
        sources[relative] = identity(ROOT / "source" / relative)
        if sources[relative] != expected:
            changed.append(relative)
    assert sorted(changed) == [
        "hepta-agentd/src/pft_vocabulary_same_hidden_adapter.rs",
        "typed-consumer-qualification/src/main.rs",
    ], changed
    deps = ROOT / "target/release"
    dependency_dirs = sorted({str(p.parent) for pattern in ["*.rlib", "*.so"]
                              for p in deps.rglob(pattern)})
    dependency_args = [item for folder in dependency_dirs
                       for item in ["-L", "dependency=" + folder]]
    externs = {}
    for name in ["codex_hepta_neuron", "codex_hepta_learning_artifacts",
                 "codex_hepta_types", "thiserror"]:
        matches = list(deps.rglob("lib" + name + "-*.rlib"))
        assert len(matches) == 1, (name, matches)
        externs[name] = matches[0]
    shim = ROOT / "boundary_lib.rs"
    shim.write_text('''#![allow(dead_code)]
#[path = "source/hepta-agentd/src/pft_vocabulary_shard_adapter.rs"]
mod pft_vocabulary_shard_adapter;
#[path = "source/hepta-agentd/src/pft_vocabulary_feature_adapter.rs"]
mod pft_vocabulary_feature_adapter;
#[path = "source/hepta-agentd/src/pft_vocabulary_same_hidden_adapter.rs"]
mod pft_vocabulary_same_hidden_adapter;
pub use pft_vocabulary_feature_adapter::PftVocabularyFeaturePredictionV1;
pub use pft_vocabulary_same_hidden_adapter::PftVocabularySameHiddenPredictionV1;
''')
    library = ROOT / "libpft_same_hidden_boundary.rlib"
    command = [RUSTC, "--edition=2024", "--crate-type=lib",
               "--crate-name=pft_same_hidden_boundary", str(shim), "-o", str(library)] + dependency_args
    for name, path in externs.items():
        command.extend(["--extern", name + "=" + str(path)])
    receipts = []
    def compile_one(label, command):
        started = time.monotonic()
        result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
        (ROOT / (label + ".stdout")).write_text(result.stdout)
        (ROOT / (label + ".stderr")).write_text(result.stderr)
        receipts.append({"label": label, "command": command, "exit_code": result.returncode,
                         "wall_seconds": time.monotonic() - started,
                         "stdout": identity(ROOT / (label + ".stdout")),
                         "stderr": identity(ROOT / (label + ".stderr"))})
        return result
    result = compile_one("boundary_library", command)
    assert result.returncode == 0, result.stderr
    common = [RUSTC, "--edition=2024", "--crate-type=lib", "--error-format=json",
              "--extern", "pft_same_hidden_boundary=" + str(library),
              "--extern", "codex_hepta_neuron=" + str(externs["codex_hepta_neuron"])] + dependency_args
    positive = compile_one("external_positive", common + [
        str(ROOT / "external_positive.rs"), "-o", str(ROOT / "external_positive.rlib")])
    assert positive.returncode == 0, positive.stderr
    negative = compile_one("external_negative", common + [
        str(ROOT / "external_negative.rs"), "-o", str(ROOT / "external_negative.rlib")])
    diagnostics = [json.loads(line) for line in negative.stderr.splitlines() if line.startswith("{")]
    codes = [d["code"]["code"] for d in diagnostics
             if d.get("level") == "error" and d.get("code")]
    assert negative.returncode != 0 and codes and set(codes) == {"E0451"}, negative.stderr
    assert "base" in negative.stderr and "corrected" in negative.stderr and "private" in negative.stderr
    boundary = {"schema": "pft.same-hidden.external-type-boundary.v2",
                "positive_read_only_accessors_compile": True,
                "external_mixed_row_constructor_rejected": True,
                "negative_error_codes": codes,
                "real_agentd_modules": True, "full_agentd_crate_build": False,
                "operations": receipts,
                "source_files": {name: identity(ROOT / name) for name in [
                    "boundary_lib.rs", "external_positive.rs", "external_negative.rs"]}}
    dump(ROOT / "EXTERNAL_TYPE_BOUNDARY.json", boundary)
    binary = ROOT / "target/release/codex-pft-typed-consumer-qualification"
    freeze = {"schema": "pft.same-hidden.source-freeze.v2",
              "base_commit": original["base_commit"],
              "previous_v1_source_freeze_sha256": identity(original_freeze_path)["sha256"],
              "files": sources, "changed_since_v1": changed,
              "binary_sha256": identity(binary)["sha256"],
              "compare_sha256": identity(ROOT / "compare_same_hidden.py")["sha256"],
              "external_boundary_receipt": identity(ROOT / "EXTERNAL_TYPE_BOUNDARY.json"),
              "external_source_files": boundary["source_files"],
              "runner": identity(ROOT / "run_v2.py"),
              "reference_tolerances": original["reference_tolerances"],
              "new_validation": False, "new_training": False,
              "numerical_equations_changed": False}
    dump(ROOT / "SOURCE_FREEZE.json", freeze)
    started = time.monotonic()
    input_freeze = json.loads((ROOT / "INPUT_FREEZE.json").read_text())
    for relative, expected in input_freeze["files"].items():
        assert identity(OLD / relative) == expected, relative
    assert identity(ROOT / "INPUT_FREEZE.json") == identity(OLD / "INPUT_FREEZE.json")
    out = ROOT / "execution_v2"
    out.mkdir(exist_ok=False)
    operations = []
    arguments = [str(OLD / "profile"), str(OLD / "prepared"),
                 str(OLD / "parent_head.f32le.bin"), str(out)]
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
    assert len(output_equality) == 3
    assert all(x["v1"] == x["v2"] for x in output_equality.values())
    receipt = {"schema": "pft.same-hidden.execution-receipt.v2",
               "source_freeze_sha256": identity(ROOT / "SOURCE_FREEZE.json")["sha256"],
               "input_freeze_sha256": identity(ROOT / "INPUT_FREEZE.json")["sha256"],
               "external_boundary_sha256": identity(ROOT / "EXTERNAL_TYPE_BOUNDARY.json")["sha256"],
               "operations": operations, "pre_receipt_wall_seconds": time.monotonic() - started,
               "same_96_rows_as_v1": True, "output_bytes_identical_to_v1": output_equality,
               "one_native_execution": True, "new_training": False, "new_validation_data": False,
               "full_agentd_crate_build": False}
    dump(out / "EXECUTION_RECEIPT.json", receipt)
    print(json.dumps({"external_boundary_pass": True,
                      "source_freeze": identity(ROOT / "SOURCE_FREEZE.json"),
                      "binary_sha256": freeze["binary_sha256"], "execution": receipt}, allow_nan=False))


if __name__ == "__main__":
    main()

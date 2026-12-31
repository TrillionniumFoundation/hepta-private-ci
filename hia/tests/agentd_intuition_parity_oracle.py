"""Build and run the real Agentd Cargo example containing the frozen oracle."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
EXAMPLE = "agentd_intuition_parity_oracle"
PACKAGE = "codex-hepta-agentd"
FIXTURES = HERE / "fixtures/agentd_intuition_parity"
CLOSURE = (1955, "8d827c80336b87d57bc978316582571621c042496859724dea44bc055ec59c0d")
TRACE = (2635, "479d5290ff55b8d120f2a1f705cef7389847219850dbaadd3cb653c466d1e745")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def capture(path, report, *, expected=None, size=None):
    path = Path(path).resolve(strict=True)
    value = sha(path)
    previous = report["inputs"].setdefault(str(path), value)
    assert previous == value, f"input changed before reuse: {path}"
    assert expected is None or value == expected, f"input identity mismatch: {path}"
    assert size is None or path.stat().st_size == size, f"input size mismatch: {path}"
    return value


def require_frozen_fixtures(report):
    original = FIXTURES / "original_parity_closure.rs"
    trace = FIXTURES / "parity_trace_oracle.rs"
    capture(original, report, expected=CLOSURE[1], size=CLOSURE[0])
    capture(trace, report, expected=TRACE[1], size=TRACE[0])
    derivation = FIXTURES / "trace-derivation.json"
    capture(derivation, report,
            expected="b9545020f291f0e2ed00b3839201125f62664f7e34256d37ad1425a5f5dc0afd",
            size=1607)
    mapping = json.loads(derivation.read_bytes())
    before, traced = original.read_text(), trace.read_text()
    transformed = before
    for row in mapping["substitutions"]:
        assert transformed.count(row["from"]) == row["occurrences"]
        transformed = transformed.replace(row["from"], row["to"])
    assert transformed == traced[traced.index("fn require_outcome_parity_trace("):]
    for row in reversed(mapping["substitutions"]):
        assert transformed.count(row["to"]) == row["occurrences"]
        transformed = transformed.replace(row["to"], row["from"])
    assert transformed == before
    contract_path = HERE.parent / "agentd_intuition_parity.buffer_contract.json"
    capture(contract_path, report)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.agentd-intuition-parity.buffer-contract.v1"
    reference = contract["semantic_reference"]
    assert reference["revision"] == "21829f5ae97d0557294bb3d3725b4b9a20fe09a9"
    assert (reference["closure_bytes"], reference["closure_sha256"]) == CLOSURE
    assert (reference["trace_bytes"], reference["trace_sha256"]) == TRACE
    for row in contract["qualification_sources"]:
        capture(ROOT / row["path"], report, expected=row["sha256"], size=row["bytes"])
    serving = (ROOT / reference["path"]).read_text()
    split = before.index("\nfn require_decision_parity(")
    for text in (before[:split], before[split + 1:]):
        assert serving.count(text.rstrip("\n")) == 1
    for row in contract["preserved_original_tests"]:
        raw = (ROOT / row["path"]).read_bytes()
        capture(ROOT / row["path"], report)
        if row["kind"] == "complete-file":
            assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
        else:
            original_tests = raw[raw.index(b"#[cfg(test)]\nmod tests {"):]
            assert hashlib.sha256(original_tests[:row["bytes"]]).hexdigest() == row["sha256"]
    report["frozen_fixture_verification"] = {
        "closure_bytes": CLOSURE[0], "closure_sha256": CLOSURE[1],
        "trace_bytes": TRACE[0], "trace_sha256": TRACE[1],
        "six_forward_and_reverse_trace_substitutions_exact": True,
        "current_original_function_bodies_exact": True,
        "original_nine_plus_eight_tests_preserved": True,
    }


def command_record(command, cwd, environment, work, label, timeout, report, *, request=None):
    stdout, stderr = work / f"{label}.stdout", work / f"{label}.stderr"
    record = {"command": [str(value) for value in command], "cwd": str(cwd),
              "stdout": str(stdout), "stderr": str(stderr), "timeout_seconds": timeout,
              "returncode": None}
    report.setdefault("oracle_commands", []).append(record)
    try:
        with stdout.open("xb") as out, stderr.open("xb") as err:
            if request is None:
                result = subprocess.run(command, cwd=cwd, env=environment, stdin=subprocess.DEVNULL,
                                        stdout=out, stderr=err, timeout=timeout)
            else:
                with request.open("rb") as inp:
                    result = subprocess.run(command, cwd=cwd, env=environment, stdin=inp,
                                            stdout=out, stderr=err, timeout=timeout)
        record["returncode"] = result.returncode
        return result.returncode, stdout
    except BaseException as error:
        record["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        for label_name, path in (("stdout", stdout), ("stderr", stderr)):
            if path.is_file():
                record[label_name + "_sha256"] = sha(path)
                record[label_name + "_bytes"] = path.stat().st_size


def compile_original(work, cargo, rustc, report):
    cargo, rustc = cargo.resolve(strict=True), rustc.resolve(strict=True)
    assert cargo.parent == rustc.parent, "Cargo and rustc must belong to the same admitted toolchain"
    capture(cargo, report)
    capture(rustc, report)
    require_frozen_fixtures(report)
    workspace = ROOT / "codex-rs"
    manifest = (workspace / "hepta-agentd/Cargo.toml").resolve(strict=True)
    source = (workspace / f"hepta-agentd/examples/{EXAMPLE}.rs").resolve(strict=True)
    for path in (workspace / "Cargo.lock", workspace / "Cargo.toml", manifest, source, Path(__file__)):
        capture(path, report)
    target = work / "cargo-target"
    target.mkdir(exist_ok=False)
    environment = {**os.environ, "RUSTC": str(rustc), "CARGO_TARGET_DIR": str(target),
                   "CARGO_NET_OFFLINE": "true"}
    code, metadata_path = command_record(
        [str(cargo), "metadata", "--locked", "--offline", "--no-deps", "--format-version", "1"],
        workspace, environment, work, "metadata", 60, report)
    assert code == 0, "real current workspace metadata failed"
    metadata = json.loads(metadata_path.read_bytes())
    selected = [item for item in metadata["packages"]
                if item["name"] == PACKAGE and Path(item["manifest_path"]).resolve() == manifest]
    assert len(selected) == 1
    package = selected[0]
    targets = [item for item in package["targets"] if item["name"] == EXAMPLE
               and item["kind"] == ["example"] and Path(item["src_path"]).resolve() == source]
    assert len(targets) == 1, "actual Agentd example missing from Cargo's target inventory"
    for package_row in metadata["packages"]:
        capture(Path(package_row["manifest_path"]), report)
    command = [str(cargo), "build", "--locked", "--offline", "--package", PACKAGE,
               "--example", EXAMPLE, "--message-format=json", "--target-dir", str(target)]
    code, log = command_record(command, workspace, environment, work, "compile", 900, report)
    assert code == 0, "the real typed original Cargo oracle failed to build"
    messages = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    assert any(item.get("reason") == "build-finished" and item.get("success") is True
               for item in messages)
    matches = [item for item in messages if item.get("reason") == "compiler-artifact"
               and item.get("package_id") == package["id"]
               and item.get("target", {}).get("name") == EXAMPLE
               and item["target"]["kind"] == ["example"]
               and Path(item["target"]["src_path"]).resolve() == source]
    assert len(matches) == 1, "exactly one real example artifact is required"
    artifact = matches[0]
    assert artifact.get("fresh") is False and artifact.get("profile", {}).get("test") is False
    for item in messages:
        if item.get("reason") == "compiler-artifact":
            assert "hia-native" not in item.get("features", []), "original lane activated native code"
    executable = Path(artifact["executable"])
    assert executable.is_file() and not executable.is_symlink()
    executable = executable.resolve(strict=True)
    assert executable.is_relative_to(target.resolve(strict=True))
    assert str(executable) in [str(Path(value).resolve()) for value in artifact["filenames"]]
    report["original_compile"] = {
        "package_id": package["id"], "manifest": str(manifest), "example_source": str(source),
        "artifact": artifact, "binary": str(executable), "binary_sha256": capture(executable, report),
        "cargo_lock_sha256": sha(workspace / "Cargo.lock"),
        "actual_agentd_crate_types": True, "replacement_business_types": False,
        "private_new_target": str(target), "original_lane_no_native_features": True,
    }
    return executable, environment


def run_original(binary, environment, cases, work, report):
    request = work / "typed-original-request.jsonl"
    with request.open("x") as stream:
        for case in cases:
            stream.write(json.dumps(case, sort_keys=True) + "\n")
    code, output = command_record([str(binary)], ROOT, environment, work, "oracle", 60, report,
                                  request=request)
    assert code == 0, "real typed original/trace execution failed"
    answers = [json.loads(line) for line in output.read_text().splitlines()]
    assert len(answers) == len(cases)
    assert [row["case_id"] for row in answers] == [row["case_id"] for row in cases]
    assert all(row["original_and_trace_equal"] is True for row in answers)
    report["original_execution"] = {
        "cases": len(cases), "request": str(request), "request_sha256": sha(request),
        "output": str(output), "output_sha256": sha(output),
        "frozen_closure_executed": True, "frozen_trace_executed": True,
        "actual_signed_host_owner_executed_by_raw_gate": False,
    }
    return answers

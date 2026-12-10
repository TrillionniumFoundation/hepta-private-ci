#!/usr/bin/env python3
"""Bounded, isolated execution of the already-frozen native24 crate gates."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tarfile
import time
import xml.etree.ElementTree as ET
import zipfile


PREFIX = "qualification/pft-native24-cyclic-ci-20261210"
WORKFLOW = ".github/workflows/pft-native24-cyclic.yml"
EXPECTED_PARENT = "aef6c29b165e386301b618b3a0df3ef1755888ad"
MANIFEST_SHA = "0dc7b2f268bb55184ad122e97ac843fc0804a212fcc9643c3bb663a8a365ce45"
SCIENCE_FILES = {
    "codex-rs/hepta-neuron/src/lib.rs",
    "codex-rs/hepta-neuron/src/hcsn_native24_cyclic.rs",
    "codex-rs/hepta-neuron/src/hcsn_native24_cyclic_tests.rs",
    "codex-rs/hepta-neuron/examples/native24_cyclic_cold.rs",
}
NEW_TESTS = {
    "half_cell_boundaries_match_zero_drift_harmonic_solution",
    "physical_final_parameters_preserve_all_three_fixed_boundary_targets",
    "rejects_stale_hash_profile_provenance_and_invalid_scalar_domain",
}
TOOLS = [
    ("just", "https://github.com/casey/just/releases/download/1.51.0/"
     "just-1.51.0-x86_64-unknown-linux-musl.tar.gz",
     "c8f085ca3e885723c341d06243fc291b5abfdc8bbe3b2c076b117de490387b59"),
    ("cargo-nextest", "https://github.com/nextest-rs/nextest/releases/download/"
     "cargo-nextest-0.9.124/cargo-nextest-0.9.124-x86_64-unknown-linux-gnu.tar.gz",
     "cf3694155011e6e19a7306448b7984e5d0d781417a31478996a9018b7ec78e25"),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def checked(path, expected):
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError(f"SHA-256 mismatch: {path}")
    return data


class PreparationFinished(Exception):
    """A local reconstruction check ends before any compiler or network use."""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    checkout = Path(args.checkout).resolve()
    package = Path(args.work_dir).resolve()
    out = Path(args.out).resolve()
    package.mkdir(parents=True, exist_ok=False)
    out.mkdir(parents=True, exist_ok=True)
    logs = out / "commands"
    logs.mkdir(exist_ok=False)
    started = time.monotonic()
    deadline = started + 840  # Fourteen minutes, including tools and dependencies.
    record = {"schema": "hepta.native24-cyclic.github-ci.v1", "success": False,
              "prepare_only": args.prepare_only, "commands": [],
              "started_unix_ns": time.time_ns(), "budget_seconds": 840,
              "production_adoption": False, "new_inverse_solves": 0}
    env = os.environ.copy()
    env.update({"RUSTUP_TOOLCHAIN": "1.96.0", "CARGO_BUILD_JOBS": "2",
                "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0",
                "CARGO_PROFILE_TEST_DEBUG": "0", "CARGO_TERM_COLOR": "never",
                "CARGO_TARGET_DIR": str(package / "target"),
                "PYTHONDONTWRITEBYTECODE": "1"})
    freeze = None

    def run(label, argv, cwd=checkout, limit=90):
        remaining = deadline - time.monotonic()
        if remaining <= 5:
            raise TimeoutError("total execution budget exhausted")
        entry = {"label": label, "argv": [str(x) for x in argv],
                 "timeout_seconds": min(limit, remaining - 5)}
        record["commands"].append(entry)
        t0 = time.monotonic()
        with (logs / (label + ".stdout")).open("wb") as stdout, \
             (logs / (label + ".stderr")).open("wb") as stderr:
            process = subprocess.Popen(entry["argv"], cwd=cwd, env=env,
                                       stdout=stdout, stderr=stderr,
                                       start_new_session=True)
            try:
                entry["exit_code"] = process.wait(timeout=entry["timeout_seconds"])
            except BaseException:
                entry["interrupted_or_timed_out"] = True
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=3)
                entry["exit_code"] = process.returncode
                raise
            finally:
                entry["wall_seconds"] = time.monotonic() - t0
                stdout.flush()
                stderr.flush()
                for stream in ("stdout", "stderr"):
                    data = (logs / (label + "." + stream)).read_bytes()
                    entry[stream] = {"bytes": len(data), "sha256": sha(data)}
                save(out / "CI_PARTIAL.json", record)
        if entry["exit_code"]:
            raise RuntimeError(f"{label} exited {entry['exit_code']}")
        return (logs / (label + ".stdout")).read_bytes()

    def verify_source():
        changes = []
        for member in freeze["members"]:
            path = package / member["path"]
            data = path.read_bytes()
            if len(data) != member["bytes"] or sha(data) != member["sha256"]:
                changes.append({"path": member["path"], "actual_sha256": sha(data),
                                "expected_sha256": member["sha256"]})
        return changes

    try:
        ci = checkout / PREFIX
        manifest = json.loads(checked(ci / "CI_INPUTS.json", MANIFEST_SHA))
        record["input_manifest_sha256"] = MANIFEST_SHA
        record["base_commit"] = manifest["base_commit"]
        record["source_freeze_sha256"] = manifest["science_freeze_sha256"]
        for member in manifest["members"]:
            relative = Path(member["path"])
            assert not relative.is_absolute() and ".." not in relative.parts
            data = checked(ci / "inputs" / relative, member["sha256"])
            assert len(data) == member["bytes"]
            target = package / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        freeze = json.loads(checked(package / "FORMATTED_SOURCE_FREEZE.json",
                                    manifest["science_freeze_sha256"]))
        assert len(freeze["members"]) == 153
        assert freeze["base_commit"] == manifest["base_commit"]
        for member in freeze["members"]:
            relative = Path(member["path"])
            assert not relative.is_absolute() and ".." not in relative.parts
            target = package / relative
            source = None
            if member["path"] == "base_snapshot/codex-rs/Cargo.toml":
                source = package / "isolated_Cargo.toml"
            elif member["path"].startswith("base_snapshot/"):
                source = checkout / str(relative).removeprefix("base_snapshot/")
            elif member["path"] == "UPSTREAM_Cargo.lock":
                source = checkout / "codex-rs/Cargo.lock"
            elif member["path"] == "UPSTREAM_WORKSPACE_Cargo.toml":
                source = checkout / "codex-rs/Cargo.toml"
            if source is not None:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(checked(source, member["sha256"]))
        assert not verify_source()
        workspace = package / "base_snapshot"
        cargo_dir = workspace / "codex-rs"
        shutil.copyfile(package / "seed_Cargo.lock", cargo_dir / "Cargo.lock")
        oracle_dir = package / "oracle"
        oracle_dir.mkdir()
        with zipfile.ZipFile(package / "cold_oracles.zip") as archive:
            assert set(archive.namelist()) == {x["path"] for x in manifest["oracle_members"]}
            for member in manifest["oracle_members"]:
                assert "/" not in member["path"] and "\\" not in member["path"]
                data = archive.read(member["path"])
                assert len(data) == member["bytes"] and sha(data) == member["sha256"]
                (oracle_dir / member["path"]).write_bytes(data)
        record["source_members_verified"] = 153
        record["reconstructed_source_bytes"] = sum(x["bytes"] for x in freeze["members"])
        if args.prepare_only:
            record["success"] = True
            record["executed_rust_tests"] = False
            record["new_native_upper_calls"] = 0
            raise PreparationFinished
        assert env.get("GITHUB_ACTIONS") == "true"
        assert env.get("GITHUB_EVENT_NAME") == "push"
        assert env.get("GITHUB_REF") == "refs/heads/" + manifest["branch"]
        head = run("git_head", ["git", "rev-parse", "HEAD"]).decode().strip()
        assert head == env["GITHUB_SHA"]
        parents = run("git_parents", ["git", "show", "-s", "--format=%P", "HEAD"]).decode().split()
        assert parents == [EXPECTED_PARENT]
        changed = set(run("git_changed", ["git", "diff", "--name-only", "--no-renames",
                                          manifest["base_commit"], head]).decode().splitlines())
        assert SCIENCE_FILES <= changed
        assert all(p in SCIENCE_FILES or p == WORKFLOW or p.startswith(PREFIX + "/") for p in changed)
        record["github"] = {key: env.get(key) for key in
                            ("GITHUB_SHA", "GITHUB_REF", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_REPOSITORY")}
        record["changed_paths"] = sorted(changed)
        run("source_clean", ["git", "diff", "--exit-code"])
        run("index_clean", ["git", "diff", "--cached", "--exit-code"])
        run("isolated_git_init", ["git", "init"], workspace)
        run("isolated_git_add", ["git", "add", "."], workspace)
        run("isolated_git_commit", ["git", "-c", "user.name=PFT isolated CI",
            "-c", "user.email=pft-ci@invalid", "commit", "-m", "Frozen native24 validation input"], workspace)
        toolbin = package / "tooling/bin"
        toolbin.mkdir(parents=True)
        env["PATH"] = str(toolbin) + os.pathsep + env["PATH"]
        record["tools"] = []
        for name, url, expected in TOOLS:
            archive_path = package / "tooling" / (name + ".tar.gz")
            run("download_" + name, ["curl", "--fail", "--location", "--connect-timeout", "10",
                "--max-time", "45", "--output", archive_path, url], limit=50)
            checked(archive_path, expected)
            with tarfile.open(archive_path, "r:gz") as archive:
                candidates = [m for m in archive.getmembers() if Path(m.name).name == name and m.isfile()]
                assert len(candidates) == 1 and candidates[0].size < 64 * 1024 * 1024
                data = archive.extractfile(candidates[0]).read()
            (toolbin / name).write_bytes(data)
            (toolbin / name).chmod(0o755)
            record["tools"].append({"name": name, "url": url,
                                     "archive_sha256": expected, "binary_sha256": sha(data)})
        run("rustup_install", ["rustup", "toolchain", "install", "1.96.0", "--profile", "minimal",
            "--component", "rustfmt", "--component", "clippy", "--no-self-update"], limit=180)
        assert run("rustc_version", ["rustc", "-Vv"]).decode().startswith("rustc 1.96.0 ")
        assert run("just_version", ["just", "--version"]).decode().strip() == "just 1.51.0"
        assert "0.9.124" in run("nextest_version", ["cargo", "nextest", "--version"]).decode()
        compiler = Path(run("rustc_path", ["rustup", "which", "rustc"]).decode().strip())
        record["rustc_binary_sha256"] = sha(compiler.read_bytes())
        run("original_formatter", ["just", "fmt", "--base", manifest["base_commit"]])
        run("source_clean_after_format", ["git", "diff", "--exit-code"])
        run("cargo_metadata", ["cargo", "metadata", "--format-version=1"], cargo_dir, 180)
        run("validate_lock", [sys.executable, package / "validate_resolved_lock.py", "--lock",
            cargo_dir / "Cargo.lock", "--upstream", package / "UPSTREAM_Cargo.lock"])
        checked(cargo_dir / "Cargo.lock", manifest["resolved_lock_sha256"])
        record["resolved_lock_sha256"] = manifest["resolved_lock_sha256"]
        run("cargo_fetch", ["cargo", "fetch", "--locked"], cargo_dir, 90)
        assert not verify_source()
        run("original_build_runner", [sys.executable, package / "run_build_v2.py", package], limit=600)
        build = json.loads((package / "BUILD_RECEIPT_V2.json").read_text())
        assert build["success"] and not verify_source()
        junit_paths = sorted((cargo_dir / "target/nextest").rglob("junit.xml"))
        assert junit_paths, "nextest JUnit evidence is required"
        cases = [case for path in junit_paths for case in ET.parse(path).iter("testcase")]
        found = {case.attrib.get("name", "").split("::")[-1] for case in cases}
        assert NEW_TESTS <= found
        assert not any(list(case.iter("failure")) or list(case.iter("error")) for case in cases)
        assert not any(list(case.iter("skipped")) for case in cases
                       if case.attrib.get("name", "").split("::")[-1] in NEW_TESTS)
        record["junit_testcase_elements"] = len(cases)
        record["new_test_names_present"] = sorted(NEW_TESTS)
        executable = Path(build["executable"]["path"])
        export = package / "artifacts/ARTIFACT_EXPORT.json"
        run("cold_consumer", [sys.executable, package / "run_native24_cold.py", "--package-root", package,
            "--source-freeze", package / "FORMATTED_SOURCE_FREEZE.json", "--expected-source-freeze",
            manifest["science_freeze_sha256"], "--executable", executable, "--expected-executable",
            build["executable"]["sha256"], "--export", export, "--expected-export", sha(export.read_bytes()),
            "--out", package / "cold"], limit=45)
        run("independent_verifier", [sys.executable, package / "verify_native24.py", "--export", export,
            "--result-dir", package / "cold", "--owner0", oracle_dir / "owner0_RESULT.json",
            "--owner1", oracle_dir / "owner1_RESULT.json", "--research-result", oracle_dir / "research_COLD_RESULT.json",
            "--expected-source-freeze", manifest["science_freeze_sha256"], "--out", package / "INDEPENDENT_RESULT.json"], limit=30)
        independent = json.loads((package / "INDEPENDENT_RESULT.json").read_text())
        assert independent["passed"] and not verify_source()
        checked(cargo_dir / "Cargo.lock", manifest["resolved_lock_sha256"])
        checked(executable, build["executable"]["sha256"])
        shutil.copyfile(executable, out / "native24_cyclic_cold")
        record["cold_native_upper_calls"] = 30
        record["cold_cyclic_outputs"] = 15
        record["cold_negative_controls"] = 3
        record["success"] = True
    except PreparationFinished:
        pass
    except BaseException as error:
        record["failure"] = f"{type(error).__name__}: {error}"
    finally:
        for name in ["BUILD_RECEIPT.json", "BUILD_RECEIPT_V2.json", "BUILD_PARTIAL_V2.json",
                     "FORMATTED_SOURCE_FREEZE.json", "nextest_three_crate.toml", "NEXTEST_CONFIG_EQUIVALENCE.json",
                     "LOCK_RECEIPT.json", "PREPARE_RECEIPT.json", "INDEPENDENT_RESULT.json"]:
            if (package / name).is_file():
                shutil.copyfile(package / name, out / name)
        for name in ["build_logs_v2", "cold", "base_snapshot/codex-rs/target/nextest"]:
            if (package / name).is_dir():
                shutil.copytree(package / name, out / name, dirs_exist_ok=True)
        lock = package / "base_snapshot/codex-rs/Cargo.lock"
        if lock.is_file():
            shutil.copyfile(lock, out / "EXECUTED_Cargo.lock")
        if freeze is not None:
            try:
                record["source_changes_after_run"] = verify_source()
                with zipfile.ZipFile(out / "EXECUTED_SOURCE.zip", "w", zipfile.ZIP_DEFLATED) as archive:
                    for member in freeze["members"]:
                        path = package / member["path"]
                        if path.is_file():
                            archive.write(path, member["path"])
            except BaseException as error:
                record["source_collection_failure"] = f"{type(error).__name__}: {error}"
                record["success"] = False
        record["elapsed_seconds"] = time.monotonic() - started
        record["finished_unix_ns"] = time.time_ns()
        save(out / "CI_RESULT.json", record)
        save(out / "OUTPUT_SHA256.json", [{"path": str(p.relative_to(out)), "bytes": p.stat().st_size,
             "sha256": sha(p.read_bytes())} for p in sorted(out.rglob("*")) if p.is_file() and p.name != "OUTPUT_SHA256.json"])
        print(json.dumps({k: v for k, v in record.items() if k != "commands"}, indent=2))
    if not record["success"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

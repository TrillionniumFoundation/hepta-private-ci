#!/usr/bin/env python3
"""Run source-bound Matrix migration checks and retain original failures."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import tomllib
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT / "codex-rs"
QUALIFICATION = Path(__file__).resolve().parent


def snapshot():
    roots = [
        "codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "MODULE.bazel", "MODULE.bazel.lock",
        "patches/zstd-sys_windows_msvc_include_dirs.patch",
        "codex-rs/rust-toolchain.toml", "codex-rs/.config/nextest.toml",
        "justfile", "scripts/run-nextest.py", "scripts/check-module-bazel-lock.sh",
        "codex-rs/hepta-matrix-sdk", "codex-rs/hepta-matrix-store",
        "codex-rs/hepta-matrix-protocol", "codex-rs/hepta-matrixd",
        "codex-rs/state", "codex-rs/execpolicy",
        "codex-rs/keyring-store", "codex-rs/third_party/keyring-3.6.3",
        "codex-rs/third_party/dbus-secret-service-4.1.0", "third_party/dbus",
        "qualification/keyring-sync-provider/build_pinned_client.py",
        "codex-rs/third_party/secret-service-6.0.0",
        "codex-rs/third_party/zbus-secret-service-keyring-store-1.0.1",
        "codex-rs/third_party/matrix-sdk-sqlite-0.20.1",
        "codex-rs/third_party/sqlx-sqlite-0.9.0",
        "codex-rs/third_party/starlark-0.14.2-blake3-backport",
        "codex-rs/third_party/starlark_map-0.14.2-stable-hash",
        "codex-rs/third_party/starlark_syntax-0.14.2-maintained",
        "qualification/matrix-sdk-019-current/legacy-generator",
        "qualification/matrix-sdk-019-current/run_qualification.py",
        "qualification/matrix-sdk-019-current/run-crypto-migration.sh",
        ".github/workflows/hepta-matrix-security-qualification.yml",
    ]
    names = subprocess.check_output(
        ["git", "ls-files", "-z", "--", *roots], cwd=ROOT
    ).decode().split("\0")
    return {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for name in names if name
    }


def execute(name, argv, output, commands, cwd=WORKSPACE):
    started = time.monotonic()
    path = output / f"{name}.log"
    with path.open("wb") as stream:
        result = subprocess.run(argv, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT)
    commands.append({
        "name": name, "argv": argv, "exit_code": result.returncode,
        "seconds": time.monotonic() - started,
        "log_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    })
    if result.returncode:
        raise RuntimeError(f"{name} exited {result.returncode}; see {path.name}")


def junit_path():
    target = Path(os.environ.get("CARGO_TARGET_DIR", WORKSPACE / "target"))
    if not target.is_absolute():
        target = WORKSPACE / target
    return target / "nextest/local/junit.xml"


def verify_junit(output, name, expected=None):
    path = junit_path()
    document = ET.parse(path)
    cases = document.findall(".//testcase")
    if not cases or (expected is not None and len(cases) != expected):
        raise RuntimeError(f"unexpected {name} test count: {len(cases)}")
    if any(child.tag in {"failure", "error", "skipped"} for case in cases for child in case):
        raise RuntimeError(f"{name} contains a failure, error or skipped test")
    if int(document.getroot().get("tests", "-1")) != len(cases):
        raise RuntimeError(f"{name} JUnit aggregate disagrees with actual cases")
    target = output / f"{name}.junit.xml"
    shutil.copyfile(path, target)
    return {"count": len(cases), "zero_skipped": True,
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "names": [case.get("name") for case in cases]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["owners", "sqlite-starlark", "crypto-migration", "synapse-protocol", "bazel"])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    before = snapshot()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    receipt = {"mode": args.mode, "source_commit": commit, "source_before": before,
               "commands": [], "status": "failed", "scope": "No paired-host admission or full-platform acceptance is implied."}
    (output / "source-commit.txt").write_text(commit + "\n")
    started = time.monotonic()
    try:
        if args.mode == "bazel":
            committed_lock = (ROOT / "MODULE.bazel.lock").read_bytes()
            execute("committed-lock-check", ["just", "bazel-lock-check"], output, receipt["commands"], ROOT)
            execute("original-lock-update", ["just", "bazel-lock-update"], output, receipt["commands"], ROOT)
            shutil.copyfile(ROOT / "MODULE.bazel.lock", output / "MODULE.bazel.lock")
            execute("original-lock-check", ["just", "bazel-lock-check"], output, receipt["commands"], ROOT)
            if (ROOT / "MODULE.bazel.lock").read_bytes() != committed_lock:
                raise RuntimeError("generated lock differs from the committed current-source lock")
            wrapper = str(ROOT / ".github/scripts/run_bazel_with_buildbuddy.py")
            execute("sqlite-dependency-graph", [wrapper, "query", 'filter("sqlx[-_]sqlite", deps(@crates//:sqlx))', "--output=label_kind"], output, receipt["commands"], ROOT)
            execute("production-dependencies", [wrapper, "build", "@crates//:matrix-sdk", "@crates//:sqlx", "@crates//:starlark"], output, receipt["commands"], ROOT)
            execute("matrix-regressions", [wrapper, "test", "//codex-rs/hepta-matrix-sdk:hepta-matrix-sdk-crypto_advisory-test", "//codex-rs/hepta-matrix-sdk:hepta-matrix-sdk-event_handler_context-test", "//codex-rs/hepta-matrix-sdk:hepta-matrix-sdk-sdk_store_upgrade-test"], output, receipt["commands"], ROOT)
        else:
            rustc = subprocess.check_output(["rustc", "--version", "--verbose"], text=True)
            (output / "rustc-version.txt").write_text(rustc)
            if not rustc.startswith("rustc 1.99.0 "):
                raise RuntimeError("the current source requires the selected Rust 1.99.0 toolchain")
            metadata = subprocess.run(["cargo", "metadata", "--locked", "--all-features", "--format-version", "1"], cwd=WORKSPACE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            (output / "metadata.stderr").write_bytes(metadata.stderr)
            (output / "metadata.json.gz").write_bytes(gzip.compress(metadata.stdout, mtime=0))
            if metadata.returncode:
                raise RuntimeError("locked production metadata failed")
            graph = json.loads(metadata.stdout)
            packages = graph["packages"]
            if any(p["name"] in {"anymap2"} for p in packages):
                raise RuntimeError("abandoned typemap remains in the product graph")
            for name, version in [("matrix-sdk", "0.20.1"), ("matrix-sdk-crypto", "0.20.1"), ("matrix-sdk-sqlite", "0.20.1"), ("anymap3", "1.1.0"), ("libsqlite3-sys", "0.39.1")]:
                if [p["version"] for p in packages if p["name"] == name] != [version]:
                    raise RuntimeError(f"unexpected {name} version selection")
            nodes = {node["id"]: node for node in graph["resolve"]["nodes"]}
            registry_sources = {
                "matrix-sdk": {
                    "version": "0.20.1",
                    "source": "registry+https://github.com/rust-lang/crates.io-index",
                    "checksum": "8add8c4b01e59af741ae931d31831f16f1bcadcde120b6b268b06a25de184902"
                },
                "matrix-sdk-crypto": {
                    "version": "0.20.1",
                    "source": "registry+https://github.com/rust-lang/crates.io-index",
                    "checksum": "483296628813b33f61493e73ff80d9b8ea163fc1da04533b66d46664d16ae8de"
                },
                "anymap3": {
                    "version": "1.1.0",
                    "source": "registry+https://github.com/rust-lang/crates.io-index",
                    "checksum": "fb5dfbc6d8d2675589ccbe4d0fd61df2419075625f8c1a62325e718e2b0049f9"
                },
                "libsqlite3-sys": {
                    "version": "0.39.1",
                    "source": "registry+https://github.com/rust-lang/crates.io-index",
                    "checksum": "14a5f01b87b92705d07b433c06f96cbc764637d81a0bffb5734ce17cf0f9a2b3"
                }
            }
            locked_packages = tomllib.loads((WORKSPACE / "Cargo.lock").read_text())["package"]
            for name, identity in registry_sources.items():
                selected = [p for p in packages if p["name"] == name]
                if len(selected) != 1 or selected[0]["source"] != identity["source"]:
                    raise RuntimeError(f"reviewed {name} registry source is not selected")
                locked = [p for p in locked_packages if p["name"] == name and p["version"] == identity["version"]]
                if len(locked) != 1 or any(locked[0].get(key) != value for key, value in identity.items()):
                    raise RuntimeError(f"reviewed {name} registry identity changed")
            path_sources = {
                "matrix-sdk-sqlite": "third_party/matrix-sdk-sqlite-0.20.1",
                "sqlx-sqlite": "third_party/sqlx-sqlite-0.9.0",
                "starlark": "third_party/starlark-0.14.2-blake3-backport",
            }
            for name, relative_path in path_sources.items():
                selected = [p for p in packages if p["name"] == name]
                expected_manifest = (WORKSPACE / relative_path / "Cargo.toml").resolve()
                if len(selected) != 1 or selected[0]["source"] is not None or Path(selected[0]["manifest_path"]).resolve() != expected_manifest:
                    raise RuntimeError(f"reviewed {name} path package is not selected")
            if any("high_entropy_passphrase" in node["features"] for node in nodes.values()):
                raise RuntimeError("passphrase format must not change during this migration")
            junit_path().unlink(missing_ok=True)
            expected = None
            if args.mode == "owners":
                native = output.parent / "matrix-pinned-dbus-client"
                execute("pinned-dbus-client", [sys.executable, str(ROOT / "qualification/keyring-sync-provider/build_pinned_client.py"), "--output", str(native)], output, receipt["commands"])
                shutil.copyfile(native / "receipt.json", output / "pinned-dbus-receipt.json")
                os.environ["PKG_CONFIG_PATH"] = str(native / "lib/pkgconfig")
                command = ["just", "test", "--locked", "--no-tests=fail", "--retries", "0", "-p", "codex-hepta-matrix-protocol", "-p", "codex-hepta-matrix-sdk", "-p", "codex-hepta-matrix-store", "-p", "codex-hepta-matrixd"]
            elif args.mode == "sqlite-starlark":
                command = ["just", "test", "--locked", "--no-tests=fail", "--retries", "0", "-p", "codex-state", "-p", "codex-execpolicy", "--lib"]
            elif args.mode == "crypto-migration":
                command = ["bash", str(QUALIFICATION / "run-crypto-migration.sh")]
                expected = 1
            else:
                command = ["bash", str(WORKSPACE / "hepta-matrix-sdk/tests/support/run-synapse-sdk.sh")]
                expected = 1
            execute(args.mode, command, output, receipt["commands"])
            receipt["tests"] = verify_junit(output, args.mode, expected)
            if args.mode == "owners":
                execute("scoped-clippy-fix", ["just", "fix", "-p", "codex-hepta-matrix-sdk", "-p", "codex-hepta-matrix-store", "-p", "codex-hepta-matrix-protocol", "--locked", "--no-deps"], output, receipt["commands"])
        receipt["source_after"] = snapshot()
        if receipt["source_after"] != before:
            raise RuntimeError("tracked production or qualification inputs changed")
        receipt["status"] = "passed"
    finally:
        if "source_after" not in receipt:
            try:
                receipt["source_after"] = snapshot()
            except OSError as error:
                receipt["source_after_error"] = str(error)
        receipt["source_inputs_unchanged"] = receipt.get("source_after") == before
        if not receipt["source_inputs_unchanged"]:
            difference = subprocess.run(["git", "diff", "--binary"], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            (output / "source-changes.patch").write_bytes(difference.stdout)
            (output / "source-changes.stderr").write_bytes(difference.stderr)
        receipt["seconds"] = time.monotonic() - started
        receipt["resource_environment"] = {k: os.environ.get(k) for k in ["CARGO_BUILD_JOBS", "CARGO_INCREMENTAL", "CARGO_PROFILE_DEV_DEBUG", "CARGO_PROFILE_TEST_DEBUG"]}
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()

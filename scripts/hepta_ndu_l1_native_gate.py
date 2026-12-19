#!/usr/bin/env python3
"""One fixed-L1 native validation; original repository commands and limits."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

SOURCE = "956a8b507ccd01921ff3516f84fb9bd109b0afe5"
TREE = "6b3d2efc467b69d602d74ffb401e3d174f4cf056"
FORMAT_BASE = "09c83d7406bae8e0b063f4b094f0c233a5d60326"
PACKAGES = (
    "codex-hepta-infer-core",
    "codex-hepta-infer-worker-host",
    "codex-hepta-neuron",
    "codex-hepta-agentd",
)


def write_json(path, value):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as stream:
        pending = Path(stream.name)
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    try:
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    output = args.output.resolve()
    if output.is_relative_to(source):
        parser.error("evidence must be outside the source checkout")
    output.mkdir(parents=True, exist_ok=True)
    receipt_path = output / "NATIVE_GATE_RECEIPT.json"
    with receipt_path.open("x", encoding="utf-8") as stream:
        json.dump({"status": "initializing", "source": SOURCE}, stream)
    receipt = {
        "schema": 1,
        "status": "running",
        "source_sha": SOURCE,
        "source_tree": TREE,
        "format_base": FORMAT_BASE,
        "packages": list(PACKAGES),
        "started_at": datetime.now(timezone.utc).isoformat(),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "workflow_sha": os.environ.get("HEPTA_L1_WORKFLOW_SHA"),
        "driver_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "phases": {},
    }
    write_json(receipt_path, receipt)
    exit_code = 1
    try:
        os.chdir(source / "codex-rs")
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(source / "scripts"))
        import hepta_ci_exec as execution
        import hepta_ci_runtime_binaries as binaries

        os.environ.update(SOURCE_SHA=SOURCE, TESTED_SHA=SOURCE, BASE_SHA=FORMAT_BASE, HEPTA_CI_LANE="source-head")
        before = execution.identity()
        receipt["before"] = before
        if before["commit"] != SOURCE or before["tree"] != TREE or before["dirty"]:
            raise ValueError("checkout must be the complete clean fixed L1 tree")
        resolved_base = subprocess.check_output(
            ["git", "rev-parse", "--verify", "--end-of-options", f"{FORMAT_BASE}^{{commit}}"], text=True
        ).strip()
        if resolved_base != FORMAT_BASE:
            raise ValueError("format comparison identity differs from the fixed base")
        changed = subprocess.check_output(["git", "diff", "--name-only", FORMAT_BASE, SOURCE], text=True).splitlines()
        if not any(path.endswith(".rs") for path in changed):
            raise ValueError("format comparison has no Rust inputs")
        receipt["format_changed_paths"] = changed
        required = subprocess.check_output(
            ["git", "ls-files", "-z", "--", "docs/modules/MODULES.json", "codex-rs/tui/frames"], cwd=source
        ).decode().split("\0")
        required = [path for path in required if path]
        if "docs/modules/MODULES.json" not in required or not any("/tui/frames/" in path for path in required):
            raise ValueError("fixed CLI embedded source inventory is missing")
        if any(not (source / path).is_file() for path in required):
            raise ValueError("source checkout omitted required CLI embedded files")
        receipt["embedded_source_inventory"] = required
        receipt["input_sha256"] = {
            path: hashlib.sha256((source / path).read_bytes()).hexdigest()
            for path in ("AGENTS.md", "justfile", "codex-rs/Cargo.lock", "codex-rs/rust-toolchain.toml",
                "codex-rs/.config/nextest.toml", "scripts/run-nextest.py",
                "scripts/hepta_ci_exec.py", "scripts/hepta_ci_runtime_binaries.py")
        }
        if receipt["input_sha256"]["codex-rs/Cargo.lock"] != "7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a":
            raise ValueError("actual L1 lockfile differs from the independently read fixed source")
        receipt["versions"] = {}
        for name, command in (
            ("rustc", ["rustc", "-vV"]),
            ("cargo", ["cargo", "--version"]),
            ("just", ["just", "--version"]),
            ("nextest", ["cargo", "nextest", "--version"]),
        ):
            receipt["versions"][name] = subprocess.check_output(command, text=True)
        if not receipt["versions"]["rustc"].startswith("rustc 1.96.0 "):
            raise ValueError("fixed source toolchain is Rust 1.96.0")
        target = Path(os.environ["CARGO_TARGET_DIR"]).resolve(strict=True)
        runner_temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
        temporary = Path(os.environ["TMPDIR"]).resolve(strict=True)
        cargo_home = Path(os.environ["CARGO_HOME"]).resolve(strict=True)
        if not cargo_home.is_relative_to(runner_temp) or cargo_home.is_relative_to(source):
            raise ValueError("Cargo home must remain private to this runner task")
        if not target.is_relative_to(runner_temp) or target.is_relative_to(source):
            raise ValueError("Cargo target must remain in this runner's private temporary root")
        if temporary.parent != Path("/tmp") or not temporary.name.startswith("hn.") or len(str(temporary)) > 24:
            raise ValueError("a task-owned short /tmp/hn.* directory is required")
        receipt["target_directory"] = str(target)
        receipt["tmpdir"] = str(temporary)
        receipt["cargo_home"] = str(cargo_home)
        receipt["control_commit"] = subprocess.check_output(
            ["git", "-C", str(Path(__file__).resolve().parents[1]), "rev-parse", "HEAD"], text=True
        ).strip()
        selectors = [arg for package in PACKAGES for arg in ("-p", package)]
        write_json(receipt_path, receipt)

        def run_phase(name, command, minimum_tests=0):
            receipt["phases"][name] = {"status": "running", "command": command}
            write_json(receipt_path, receipt)
            code = execution.run(output / f"{name}.json", command, minimum_tests=minimum_tests)
            receipt["phases"][name] = {"status": "passed" if code == 0 else "failed", "exit_code": code, "record": f"{name}.json"}
            write_json(receipt_path, receipt)
            if code in (124, 130):
                raise RuntimeError(f"{name} reached the original timeout or interruption boundary")
            if execution.identity() != before and name != "fix":
                raise RuntimeError(f"{name} changed fixed source identity")
            return code

        run_phase("fmt", ["just", "fmt", "--base", FORMAT_BASE, "--check"])
        if run_phase("metadata", ["cargo", "metadata", "--locked", "--no-deps", "--format-version=1"]):
            raise RuntimeError("Cargo metadata prerequisite failed")
        receipt["phases"]["cli"] = {"status": "running", "record": "cli.runtime-build-0"}
        write_json(receipt_path, receipt)
        artifacts = binaries.build_binaries(source / "codex-rs", binaries.binary_plan(PACKAGES), output / "cli")
        if {item["target"] for item in artifacts} != {"codex"}:
            raise ValueError("required same-source CLI compiler artifact was not returned")
        if any(Path(item["target_directory"]) != target for item in artifacts):
            raise ValueError("actual compiler artifact target differs from this job's requested target")
        for item in artifacts:
            item["bytes"] = Path(item["path"]).stat().st_size
        receipt["runtime_binary_artifacts"] = artifacts
        write_json(output / "cli-artifacts.json", artifacts)
        receipt["phases"]["cli"] = {"status": "passed", "exit_code": 0, "record": "cli.runtime-build-0"}
        environment = binaries.test_environment(artifacts, PACKAGES, os.environ)
        for key in ("HEPTA_COGNITIVE_TEST_CODEX_EXE", "CARGO_BIN_EXE_codex"):
            os.environ[key] = environment[key]
        receipt["cli_environment"] = {key: os.environ[key] for key in ("HEPTA_COGNITIVE_TEST_CODEX_EXE", "CARGO_BIN_EXE_codex")}
        write_json(receipt_path, receipt)
        run_phase("test", ["just", "test", "--locked", *selectors], minimum_tests=1)
        binaries.test_environment(artifacts, PACKAGES, os.environ)
        receipt["cli_unchanged_after_tests"] = True
        run_phase("fix", ["just", "fix", "--locked", *selectors])
        binaries.test_environment(artifacts, PACKAGES, os.environ)
        receipt["cli_unchanged_after_fix"] = True
        receipt["after"] = execution.identity()
        passed = all(receipt["phases"][name]["exit_code"] == 0 for name in ("fmt", "metadata", "cli", "test", "fix"))
        passed = passed and receipt["after"] == before
        receipt["status"] = "passed" if passed else "failed"
        exit_code = 0 if passed else 1
    except (Exception, SystemExit) as error:
        receipt["status"] = "failed"
        receipt["error"] = f"{type(error).__name__}: {error}"
        if isinstance(error, SystemExit) and isinstance(error.code, int):
            receipt["underlying_exit_code"] = error.code
            if error.code == 130:
                receipt["status"] = "interrupted"
                exit_code = 130
    except KeyboardInterrupt:
        receipt["status"] = "interrupted"
        receipt["error"] = "KeyboardInterrupt"
        exit_code = 130
    finally:
        for name in ("fmt", "metadata", "cli", "test", "fix"):
            phase = receipt["phases"].setdefault(name, {"status": "not_dispatched", "reason": "earlier prerequisite failed"})
            if phase["status"] == "running":
                phase["status"] = "interrupted" if receipt["status"] == "interrupted" else "failed"
                phase["error"] = receipt.get("error", "phase ended without a terminal result")
                if "underlying_exit_code" in receipt:
                    phase["underlying_exit_code"] = receipt["underlying_exit_code"]
        receipt["collection_errors"] = []
        receipt["final_path_presence"] = {
            name: {"path": os.environ.get(name), "exists": Path(os.environ[name]).is_dir() if name in os.environ else False}
            for name in ("CARGO_HOME", "CARGO_TARGET_DIR", "TMPDIR")
        }
        try:
            receipt["final_git_status"] = subprocess.check_output(
                ["git", "-C", str(source), "status", "--porcelain", "--untracked-files=normal"], text=True
            )
            with (output / "source_changes.patch").open("xb") as stream:
                subprocess.run(["git", "-C", str(source), "diff", "--binary", "HEAD", "--"], stdout=stream, check=True)
        except (OSError, subprocess.SubprocessError) as error:
            receipt["collection_errors"].append(f"source changes: {error}")
        try:
            receipt["final_lock_sha256"] = hashlib.sha256((source / "codex-rs/Cargo.lock").read_bytes()).hexdigest()
        except OSError as error:
            receipt["collection_errors"].append(f"lockfile: {error}")
        receipt["junit"] = []
        for index, base in enumerate((Path(os.environ.get("CARGO_TARGET_DIR", "/nonexistent")), source / "codex-rs/target")):
            try:
                path = base / "nextest/local/junit.xml"
                if path.is_file():
                    target = output / f"junit-{index}.xml"
                    shutil.copyfile(path, target)
                    receipt["junit"].append({"original_path": str(path), "file": target.name,
                        "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
            except OSError as error:
                receipt["collection_errors"].append(f"JUnit at {base}: {error}")
        if receipt["phases"]["test"].get("exit_code") == 0 and not receipt["junit"]:
            receipt["collection_errors"].append("successful nextest execution lacks its configured JUnit evidence")
        if receipt["collection_errors"]:
            receipt["status"] = "failed"
            exit_code = 1
        receipt["finished_at"] = datetime.now(timezone.utc).isoformat()
        receipt["exit_code"] = exit_code
        write_json(receipt_path, receipt)
        print(json.dumps(receipt, sort_keys=True), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

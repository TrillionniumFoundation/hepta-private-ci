#!/usr/bin/env python3
"""Qualify the current maintained dependencies without editing production sources."""

import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import time
import tomllib

from hepta_cargo_policy_checks import FEATURES, ROOT, VENDORS, source_hashes, write_json
from hepta_ci_exec import identity


EVIDENCE = Path(os.environ["CARGO_POLICY_EVIDENCE_DIR"]).resolve()
SCRIPT = ROOT / "scripts/hepta_cargo_policy_proposal.py"
CHECKS = ROOT / "scripts/hepta_cargo_policy_checks.py"
SERVICE_COMMANDS = {
    "vendor-tests",
    "vendor-doctests",
    "keyring-tests",
    "secrets-tests",
    "login-tests",
}
SOURCE_FILES = {
    "codex-rs/Cargo.toml",
    "codex-rs/Cargo.lock",
    "codex-rs/rust-toolchain.toml",
    "codex-rs/deny.toml",
    "codex-rs/.config/nextest.toml",
    "MODULE.bazel",
    "MODULE.bazel.lock",
    "defs.bzl",
    "justfile",
    ".github/workflows/hepta-cargo-policy-proposal.yml",
    "scripts/hepta_cargo_policy_proposal.py",
    "scripts/hepta_cargo_policy_checks.py",
    "scripts/hepta_cargo_policy_inventory.json",
    "scripts/tests/test_hepta_cargo_policy.py",
    "scripts/hepta_ci_exec.py",
    "scripts/format.py",
    "scripts/run-nextest.py",
    "scripts/hepta_ci_v8.py",
}
SOURCE_ROOTS = tuple(
    "codex-rs/third_party/" + vendor["directory"] + "/" for vendor in VENDORS.values()
) + ("codex-rs/keyring-store/", "codex-rs/secrets/", "codex-rs/login/")
PLAN_FIELDS = ("name", "argv", "cwd", "requires", "log", "stdout_artifact")


def state():
    files = {}
    for name in sorted(SOURCE_FILES):
        path = ROOT / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing or symlinked qualification input: {name}")
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    for prefix in SOURCE_ROOTS:
        for name, digest in source_hashes(ROOT / prefix).items():
            files[prefix + name] = digest
    encoded = json.dumps(files, sort_keys=True).encode()
    return {"sha256": hashlib.sha256(encoded).hexdigest(), "files": files}


def harness_state():
    harness = EVIDENCE / "vendor-harness"
    files = {}
    for name in (
        "Cargo.toml",
        "Cargo.lock",
        "rust-toolchain.toml",
        "justfile",
        ".config/nextest.toml",
    ):
        path = harness / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing or symlinked harness input: {name}")
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    for vendor in VENDORS.values():
        prefix = vendor["directory"] + "/"
        for name, digest in source_hashes(harness / vendor["directory"]).items():
            files[prefix + name] = digest
    return files


def commands():
    return json.loads((EVIDENCE / "commands.json").read_text())


def save(records):
    write_json(EVIDENCE / "commands.json", records)


def initialize():
    if EVIDENCE == ROOT or ROOT in EVIDENCE.parents:
        raise ValueError("Evidence and the copied harness must be outside the checkout")
    expected = os.environ["SOURCE_SHA"]
    if re.fullmatch(r"[0-9a-f]{40}", expected) is None:
        raise ValueError("SOURCE_SHA must be an immutable full Git commit")
    actual = identity(repository=ROOT)
    if actual["dirty"] or actual["commit"] != expected:
        raise ValueError("Qualification source is not the clean immutable event head")
    EVIDENCE.mkdir()
    toolchain = tomllib.loads((ROOT / "codex-rs/rust-toolchain.toml").read_text())[
        "toolchain"
    ]
    harness = EVIDENCE / "vendor-harness"
    manifest = str(harness / "Cargo.toml")
    plan = []

    def add(name, argv, cwd=ROOT, requires=(), stdout_artifact=None):
        plan.append(
            {
                "name": name,
                "argv": list(map(str, argv)),
                "cwd": str(cwd),
                "requires": list(requires),
                "status": "not_started",
                "exit_code": None,
                "log": name + ".log",
                "stdout_artifact": stdout_artifact,
            }
        )

    add("v8", ["python3", "scripts/hepta_ci_v8.py"])
    add(
        "metadata",
        ["cargo", "metadata", "--locked", "--format-version", "1"],
        ROOT / "codex-rs",
        stdout_artifact="metadata.json",
    )
    add("lock-packages", ["python3", CHECKS, "lock-packages"], requires=["metadata"])
    add(
        "prepare-harness",
        ["python3", CHECKS, "prepare-harness"],
        requires=["metadata", "lock-packages"],
    )
    # Resolution may prune the copied seed lock; it never writes the production lock.
    # The following graph check rejects normal/build identities or checksums absent
    # from the production graph. Every later harness command is locked.
    add(
        "harness-metadata",
        ["cargo", "metadata", "--format-version", "1", "--features", FEATURES],
        harness,
        ["prepare-harness"],
        "harness-metadata.json",
    )
    add(
        "normal-graph",
        ["python3", CHECKS, "normal-graph"],
        requires=["metadata", "harness-metadata"],
    )
    add(
        "vendor-test-list",
        [
            "cargo",
            "nextest",
            "list",
            "--manifest-path",
            manifest,
            "--workspace",
            "--features",
            FEATURES,
            "--locked",
            "--message-format",
            "json",
        ],
        ROOT / "codex-rs",
        ["normal-graph"],
        "vendor-test-list.json",
    )
    add(
        "vendor-test-inventory",
        ["python3", CHECKS, "test-list"],
        requires=["vendor-test-list"],
    )
    add(
        "private-service",
        ["dbus-run-session", "--", "python3", SCRIPT, "service"],
        requires=["metadata"],
    )
    add(
        "vendor-tests",
        [
            "just",
            "test",
            "--manifest-path",
            manifest,
            "--workspace",
            "--features",
            FEATURES,
            "--locked",
            "--test-threads",
            "1",
            "--config-file",
            harness / ".config/nextest.toml",
        ],
        ROOT / "codex-rs",
        ["vendor-test-inventory", "normal-graph"],
    )
    add(
        "vendor-doctests",
        ["just", "--justfile", harness / "justfile", "test-doc"],
        harness,
        ["normal-graph"],
    )
    for name in ("keyring", "secrets", "login"):
        package = "codex-keyring-store" if name == "keyring" else "codex-" + name
        add(
            name + "-tests",
            ["just", "test", "--locked", "-p", package, "--test-threads", "1"],
            ROOT / "codex-rs",
            ["metadata"] + (["v8"] if name == "login" else []),
        )
    add(
        "vendor-test-results",
        ["python3", CHECKS, "test-results"],
        requires=["vendor-tests"],
    )
    add(
        "vendor-clippy",
        ["just", "--justfile", harness / "justfile", "clippy"],
        harness,
        ["vendor-test-results", "vendor-doctests"],
    )
    add(
        "consumer-clippy",
        [
            "just",
            "clippy",
            "--locked",
            "-p",
            "codex-keyring-store",
            "-p",
            "codex-secrets",
            "-p",
            "codex-login",
            "--",
            "-D",
            "warnings",
        ],
        ROOT / "codex-rs",
        ["keyring-tests", "secrets-tests", "login-tests"],
    )
    add(
        "qualification-helper-tests",
        ["python3", "-B", "-m", "unittest", "scripts.tests.test_hepta_cargo_policy"],
    )
    add(
        "tracked-rustsec-policy",
        [
            "python3",
            "-B",
            "scripts/check_hepta_rustsec_advisories.py",
            "--repo-root",
            ".",
        ],
    )
    add(
        "tracked-rustsec-tests",
        ["python3", "-B", "-m", "unittest", "scripts.tests.test_hepta_rustsec_guard"],
    )
    add(
        "cargo-deny-diagnostic-tests",
        [
            "python3",
            "-B",
            "-m",
            "unittest",
            "scripts.tests.test_cargo_deny_diagnostics",
        ],
    )
    add(
        "cargo-deny",
        [
            "cargo",
            "deny",
            "--log-level",
            "warn",
            "--manifest-path",
            "./codex-rs/Cargo.toml",
            "--locked",
            "--all-features",
            "check",
            "--config",
            "./codex-rs/deny.toml",
        ],
        requires=[
            "metadata",
            "tracked-rustsec-policy",
            "tracked-rustsec-tests",
            "cargo-deny-diagnostic-tests",
        ],
    )
    add("format-check", ["just", "fmt-check"], ROOT / "codex-rs")
    add("lock-check", ["just", "bazel-lock-check"], requires=["metadata"])
    roots = (
        "set("
        + " ".join("@crates//:" + vendor["directory"] for vendor in VENDORS.values())
        + ")"
    )
    query = f"{roots} union labels(actual, {roots}) union labels(actual, labels(actual, {roots}))"
    add(
        "bazel-vendor-query",
        ["bazel", "query", "--lockfile_mode=error", "--output=xml", query],
        requires=["lock-check"],
        stdout_artifact="bazel-vendor-libraries.xml",
    )
    add(
        "bazel-generated-check",
        ["python3", CHECKS, "bazel-generated"],
        requires=["bazel-vendor-query", "metadata"],
    )
    add(
        "bazel-vendor-build",
        [
            "bazel",
            "build",
            "--lockfile_mode=error",
            "--keep_going",
            *["@crates//:" + vendor["directory"] for vendor in VENDORS.values()],
        ],
        requires=["bazel-generated-check"],
    )
    save(plan)
    write_json(
        EVIDENCE / "source.json",
        {
            "source_identity": actual,
            "run_id": os.environ["GITHUB_RUN_ID"],
            "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
            "toolchain": toolchain,
            "input_files": state(),
            "command_plan": [
                {key: record[key] for key in PLAN_FIELDS} for record in plan
            ],
            "scope": "Current Linux vendor, consumer and policy qualification; original cross-platform and repository gates remain mandatory",
            "production_sources_and_locks_are_read_only": True,
        },
    )
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print(f"toolchain={toolchain['channel']}", file=output)
        print(f"components={','.join(toolchain['components'])}", file=output)


def execute(name, extra_env=None):
    records = commands()
    record = next(item for item in records if item["name"] == name)
    if record["status"] != "not_started":
        raise ValueError(
            f"A command may run only once in this evidence directory: {name}"
        )
    by_name = {item["name"]: item for item in records}
    blocked = [
        dependency
        for dependency in record["requires"]
        if by_name[dependency]["status"] != "passed"
    ]
    if blocked:
        record.update(status="blocked", blocked_by=blocked)
        save(records)
        return False
    expected = json.loads((EVIDENCE / "source.json").read_text())["input_files"]
    before = state()
    frozen = EVIDENCE / "harness-frozen-inputs.json"
    if before != expected or (
        frozen.is_file() and harness_state() != json.loads(frozen.read_text())
    ):
        record.update(
            status="failed",
            error="Production or frozen harness inputs changed before command execution",
        )
        save(records)
        return False
    junit = None
    metadata_path = None
    if name in SERVICE_COMMANDS and name != "vendor-doctests":
        metadata_path = EVIDENCE / (
            "harness-metadata.json" if name == "vendor-tests" else "metadata.json"
        )
        workspace = Path(json.loads(metadata_path.read_text())["workspace_root"])
        expected_workspace = (
            EVIDENCE / "vendor-harness" if name == "vendor-tests" else ROOT / "codex-rs"
        )
        if workspace != expected_workspace:
            raise ValueError("Unexpected workspace root for native JUnit collection")
        # nextest 0.9.103 store.dir is relative to its workspace, not CARGO_TARGET_DIR.
        junit = workspace / "target/nextest/local/junit.xml"
        if junit.is_symlink() or not junit.parent.resolve().is_relative_to(
            workspace.resolve()
        ):
            raise ValueError("JUnit output may not escape its actual workspace")
        if junit.exists():
            record["previous_junit_sha256"] = hashlib.sha256(
                junit.read_bytes()
            ).hexdigest()
            junit.unlink()
    record.update(status="running", started_unix_ns=time.time_ns(), input_state=before)
    save(records)
    print("Running " + shlex.join(record["argv"]), flush=True)
    result_code = None
    error_message = None
    with (EVIDENCE / record["log"]).open("wb") as log:
        output_path = (
            EVIDENCE / record["stdout_artifact"] if record["stdout_artifact"] else None
        )
        stdout = output_path.open("wb") if output_path else log
        try:
            result_code = subprocess.run(
                record["argv"],
                cwd=record["cwd"],
                env={**os.environ, **(extra_env or {})},
                stdout=stdout,
                stderr=log if output_path else subprocess.STDOUT,
                check=False,
            ).returncode
        except OSError as error:
            error_message = str(error)
            log.write((error_message + "\n").encode())
        finally:
            if output_path:
                stdout.close()
    # The private service executes child commands into the same ledger.
    records = commands()
    record = next(item for item in records if item["name"] == name)
    after = state()
    record.update(
        status="passed" if result_code == 0 else "failed",
        exit_code=result_code,
        finished_unix_ns=time.time_ns(),
        output_state=after,
    )
    if after != expected:
        record.update(
            status="failed", error="Production inputs changed during the command"
        )
    if name == "harness-metadata" and result_code == 0:
        write_json(frozen, harness_state())
    elif frozen.is_file() and harness_state() != json.loads(frozen.read_text()):
        record.update(
            status="failed", error="Frozen harness inputs changed during the command"
        )
    if junit is not None:
        report = {
            "source_path": str(junit),
            "workspace_metadata": metadata_path.name,
            "workspace_metadata_sha256": hashlib.sha256(
                metadata_path.read_bytes()
            ).hexdigest(),
            "exists": junit.is_file(),
            "fresh": False,
            "copied": False,
        }
        if junit.is_file() and not junit.is_symlink():
            report.update(
                bytes=junit.stat().st_size,
                modified_unix_ns=junit.stat().st_mtime_ns,
                sha256=hashlib.sha256(junit.read_bytes()).hexdigest(),
            )
            report["fresh"] = (
                report["modified_unix_ns"] >= record["started_unix_ns"]
                and report["bytes"] > 0
            )
        if report["fresh"]:
            shutil.copyfile(junit, EVIDENCE / (name + ".junit.xml"))
            record["junit"] = name + ".junit.xml"
            report["copied"] = True
        elif result_code == 0:
            record.update(
                status="failed",
                error=f"Expected fresh native Nextest JUnit was not produced: {junit}",
            )
        record["junit_collection"] = report
    if error_message:
        record["error"] = error_message
    save(records)
    print(f"{name}: {record['status']}, exit {result_code}", flush=True)
    if record["status"] != "passed":
        if record.get("error"):
            print(record["error"], flush=True)
        print(
            "\n".join(
                (EVIDENCE / record["log"])
                .read_text(errors="replace")
                .splitlines()[-50:]
            ),
            flush=True,
        )
    return record["status"] == "passed"


def private_service():
    if (
        not os.environ.get("DBUS_SESSION_BUS_ADDRESS")
        or os.environ.get("GITHUB_ACTIONS") != "true"
    ):
        raise ValueError(
            "The original environment guards and private dbus-run-session are required"
        )
    private = EVIDENCE / "private-keyring"
    private.mkdir(mode=0o700)
    environment = {}
    for name in (
        "XDG_RUNTIME_DIR",
        "XDG_DATA_HOME",
        "XDG_CONFIG_HOME",
        "GNOME_KEYRING_CONTROL",
    ):
        directory = private / name.lower()
        directory.mkdir(mode=0o700)
        environment[name] = str(directory)
    daemon_argv = [
        "gnome-keyring-daemon",
        "--foreground",
        "--components=secrets",
        "--control-directory=" + environment["GNOME_KEYRING_CONTROL"],
        "--unlock",
    ]
    service_steps = []
    daemon = None
    try:
        with (EVIDENCE / "gnome-keyring-daemon.log").open("wb") as log:
            daemon = subprocess.Popen(
                daemon_argv,
                env={**os.environ, **environment},
                stdin=subprocess.PIPE,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            service_steps.append(
                {
                    "argv": daemon_argv,
                    "pid": daemon.pid,
                    "status": "started",
                    "log": "gnome-keyring-daemon.log",
                }
            )
            daemon.stdin.write(b"hepta-ci-ephemeral-keyring\n")
            daemon.stdin.close()
            probes = [
                [
                    "gdbus",
                    "wait",
                    "--session",
                    "--timeout",
                    "30",
                    "org.freedesktop.secrets",
                ],
                [
                    "gdbus",
                    "call",
                    "--session",
                    "--dest",
                    "org.freedesktop.secrets",
                    "--object-path",
                    "/org/freedesktop/secrets",
                    "--method",
                    "org.freedesktop.Secret.Service.ReadAlias",
                    "default",
                ],
            ]
            for index, argv in enumerate(probes):
                result = subprocess.run(
                    argv,
                    env={**os.environ, **environment},
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    timeout=40,
                    check=False,
                )
                path = EVIDENCE / f"private-service-probe-{index}.log"
                path.write_bytes(result.stdout)
                service_steps.append(
                    {"argv": argv, "exit_code": result.returncode, "log": path.name}
                )
                write_json(EVIDENCE / "private-service-commands.json", service_steps)
                if result.returncode or (
                    index == 1
                    and b"objectpath '/org/freedesktop/secrets/collection/"
                    not in result.stdout
                ):
                    raise ValueError(
                        "Private real Secret Service did not expose an unlocked default collection; see complete probe logs"
                    )
            collection = (
                re.search(rb"objectpath '([^']+)'", result.stdout).group(1).decode()
            )
            argv = [
                "gdbus",
                "call",
                "--session",
                "--dest",
                "org.freedesktop.secrets",
                "--object-path",
                collection,
                "--method",
                "org.freedesktop.DBus.Properties.Get",
                "org.freedesktop.Secret.Collection",
                "Locked",
            ]
            result = subprocess.run(
                argv,
                env={**os.environ, **environment},
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=40,
                check=False,
            )
            (EVIDENCE / "private-service-unlocked.log").write_bytes(result.stdout)
            service_steps.append(
                {
                    "argv": argv,
                    "exit_code": result.returncode,
                    "log": "private-service-unlocked.log",
                }
            )
            write_json(EVIDENCE / "private-service-commands.json", service_steps)
            if (
                result.returncode
                or b"<false>" not in result.stdout
                or daemon.poll() is not None
            ):
                raise ValueError(
                    "The private Secret Service default collection is not unlocked"
                )
            for record in commands():
                if record["name"] in SERVICE_COMMANDS:
                    execute(record["name"], environment)
            if daemon.poll() is not None:
                raise ValueError(
                    "The private Secret Service daemon exited before all suites completed"
                )
    finally:
        if daemon is not None:
            daemon.terminate()
            try:
                daemon.wait(timeout=10)
            except subprocess.TimeoutExpired:
                daemon.kill()
                daemon.wait(timeout=10)
            service_steps[0]["cleanup_exit_code"] = daemon.returncode
        write_json(EVIDENCE / "private-service-commands.json", service_steps)
    return all(
        record["status"] == "passed"
        for record in commands()
        if record["name"] in SERVICE_COMMANDS
    )


def collect():
    source = json.loads((EVIDENCE / "source.json").read_text())
    actual = None
    identity_error = None
    try:
        actual = identity(repository=ROOT)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        identity_error = str(error)
    records = commands()
    plan_unchanged = [
        {key: record[key] for key in PLAN_FIELDS} for record in records
    ] == source["command_plan"] and len({record["name"] for record in records}) == len(
        records
    )
    for record in records:
        if record["status"] in ("not_started", "running"):
            record.update(
                status="not_completed",
                reason="Setup or command execution did not complete",
            )
    save(records)
    final_inputs = state()
    frozen = EVIDENCE / "harness-frozen-inputs.json"
    harness_unchanged = frozen.is_file() and harness_state() == json.loads(
        frozen.read_text()
    )
    source_unchanged = (
        actual == source["source_identity"]
        and actual is not None
        and not actual["dirty"]
    )
    commands_passed = bool(records) and all(
        record["status"] == "passed" for record in records
    )
    write_json(
        EVIDENCE / "setup-outcomes.json",
        json.loads(os.environ.get("SETUP_OUTCOMES", "{}")),
    )
    write_json(
        EVIDENCE / "qualification.json",
        {
            "source": source,
            "actual_source_identity": actual,
            "identity_error": identity_error,
            "source_identity_unchanged": source_unchanged,
            "input_files_unchanged": final_inputs == source["input_files"],
            "final_input_files": final_inputs,
            "harness_frozen_inputs_unchanged": harness_unchanged,
            "command_plan_unchanged": plan_unchanged,
            "all_commands_passed": commands_passed,
            "scoped_current_source_qualified": (
                source_unchanged
                and final_inputs == source["input_files"]
                and harness_unchanged
                and plan_unchanged
                and commands_passed
            ),
            "scope": source["scope"],
            "repository_all_gates_qualified": False,
            "required_followup": "Original repository security and cross-platform consumer gates remain mandatory on this same source",
        },
    )
    artifact = {}
    for path in EVIDENCE.rglob("*"):
        relative = path.relative_to(EVIDENCE)
        if (
            "target" in relative.parts
            or "private-keyring" in relative.parts
            or relative.as_posix() == "artifact-sha256.json"
        ):
            continue
        if path.is_symlink():
            raise ValueError(f"Refusing to export evidence symlink: {path}")
        if path.is_file():
            artifact[relative.as_posix()] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    write_json(EVIDENCE / "artifact-sha256.json", artifact)


def main():
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("GITHUB_REPOSITORY")
        != "TrillionniumFoundation/hepta-private-ci"
    ):
        raise SystemExit(
            "This qualification runs only in the project's GitHub Actions environment"
        )
    operation = sys.argv[1]
    if operation == "initialize":
        initialize()
    elif operation == "v8":
        raise SystemExit(0 if execute("v8") else 1)
    elif operation == "run":
        for record in commands():
            if record["name"] != "v8" and record["name"] not in SERVICE_COMMANDS:
                execute(record["name"])
        raise SystemExit(
            0 if all(record["status"] == "passed" for record in commands()) else 1
        )
    elif operation == "service":
        raise SystemExit(0 if private_service() else 1)
    elif operation == "collect":
        collect()
    elif operation == "verdict":
        result = json.loads((EVIDENCE / "qualification.json").read_text())
        print(
            "Current Linux dependency qualification passed; original repository and cross-platform gates remain required"
            if result["scoped_current_source_qualified"]
            else "Current dependency qualification is blocked; inspect the full command ledger and native evidence"
        )
        raise SystemExit(0 if result["scoped_current_source_qualified"] else 1)
    else:
        raise ValueError(f"Unknown qualification operation: {operation}")


if __name__ == "__main__":
    main()

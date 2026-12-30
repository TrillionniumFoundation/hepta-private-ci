#!/usr/bin/env python3
"""Run the frozen 17-file candidate through the repository's standard gate."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import stat
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET


BASE = "9f1ae4287ce04762858634d5551618aa94c6cfb4"
BRANCH = "refs/heads/work/cell-invocation-222d"
PATCH_NAME = "patch-runtimefix-3bbfb27ed261.patch"
PATCH_SHA = "3bbfb27ed2617242f9e89b468f1a9a12e11c1aeaa1c533067aa2117dd9e0781c"
INPUTS = {
    PATCH_NAME: (75606, PATCH_SHA),
    "RUNTIMEFIX_SOURCE_IDENTITY.json": (
        5536,
        "36d5f686e7b77bbc87c83be190caf44ac40b83340f90c56c71a2d3d9d53cc0b3",
    ),
    "SOURCE_TEST_BINDING.json": (
        4682,
        "e380db030d595e2a58d11a0832fe0421b2c7c710573fd6231ef8f0020bde590a",
    ),
    "THIRD_GATE_OBSERVATIONS.json": (
        7911,
        "c8f1be2a9efd6c9824bc2b56648d278af87b03f50d49f25a4e0e6880239988da",
    ),
}
CONTROL_SHARED = (
    ".github/actions/setup-rusty-v8/action.yml",
    ".github/scripts/rusty_v8_bazel.py",
    ".github/scripts/run_bazel_with_buildbuddy.py",
    ".github/scripts/rusty_v8_module_bazel.py",
    "codex-rs/Cargo.lock",
    "MODULE.bazel",
)
TEST_COMMAND = [
    "just",
    "test",
    "-p",
    "codex-hepta-agentd",
    "--locked",
    "--retries",
    "0",
    "--cargo-profile",
    "dev-small",
]
CLI_COMMAND = [
    "cargo",
    "build",
    "--locked",
    "--profile",
    "dev-small",
    "-p",
    "codex-cli",
    "--bin",
    "codex",
]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity(path):
    require(path.is_file() and not path.is_symlink(), f"not a regular file: {path}")
    size = path.stat().st_size
    sha = hashlib.sha256()
    blob = hashlib.sha1(b"blob " + str(size).encode() + b"\0")
    count = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
            blob.update(block)
            count += len(block)
    require(count == size, f"file size changed during read: {path}")
    return {"bytes": size, "sha256": sha.hexdigest(), "git_blob_sha": blob.hexdigest()}


def write_json(path, value):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def git(source, *args):
    return subprocess.check_output(["git", *args], cwd=source, stderr=subprocess.PIPE)


def protected_inventory(source):
    names = git(source, "ls-files", "-z").decode().split("\0")
    basenames = {
        "Cargo.toml",
        "Cargo.lock",
        "MODULE.bazel",
        "MODULE.bazel.lock",
        "rust-toolchain",
        "rust-toolchain.toml",
        "rustfmt.toml",
        ".rustfmt.toml",
        "justfile",
    }
    prefixes = (
        "scripts/",
        ".cargo/",
        ".config/",
        "codex-rs/.cargo/",
        "codex-rs/.config/",
        ".github/scripts/",
        ".github/actions/setup-rusty-v8/",
    )
    selected = [
        n for n in names if n and (Path(n).name in basenames or n.startswith(prefixes))
    ]
    require(
        "codex-rs/Cargo.lock" in selected and "justfile" in selected,
        "incomplete workspace: protected build inputs are missing",
    )
    return {name: identity(source / name) for name in sorted(selected)}


def junit_observation(path, required, ignored):
    cases = ET.parse(path).getroot().findall(".//testcase")
    bad = [
        c.attrib
        for c in cases
        if any(c.find(tag) is not None for tag in ("failure", "error", "skipped"))
    ]
    rows = []
    for name in required:
        matches = [c for c in cases if c.get("name", "").rsplit("::", 1)[-1] == name]
        rows.append(
            {
                "name": name,
                "matches": len(matches),
                "passed": len(matches) == 1
                and all(
                    matches[0].find(tag) is None
                    for tag in ("failure", "error", "skipped")
                ),
            }
        )
    ignored_present = [
        name
        for name in ignored
        if any(c.get("name", "").rsplit("::", 1)[-1] == name for c in cases)
    ]
    unique = len({(c.get("classname", ""), c.get("name", "")) for c in cases})
    valid = (
        len(cases) == 331
        and unique == 331
        and not bad
        and len(rows) == 9
        and all(row["passed"] for row in rows)
        and not ignored_present
    )
    return {
        "identity": identity(path),
        "testcases": len(cases),
        "unique_testcases": unique,
        "failures": sum(c.find("failure") is not None for c in cases),
        "errors": sum(c.find("error") is not None for c in cases),
        "skipped_nodes": sum(c.find("skipped") is not None for c in cases),
        "required": rows,
        "ignored_present": ignored_present,
        "valid": valid,
    }


class Gate:
    def __init__(self, args):
        for name in ("control", "subject", "candidate", "output", "target"):
            path = getattr(args, name)
            require(path.is_absolute(), f"{name} must be absolute")
            setattr(self, name, path.resolve())
        require(self.subject != self.control, "control and subject must be separate")
        require(
            not self.output.is_relative_to(self.subject),
            "evidence must be outside subject",
        )
        require(
            not self.target.is_relative_to(self.subject),
            "target must be outside subject",
        )
        self.report = {}
        self.inputs = {}
        self.env = dict(os.environ)
        self.may_write = False
        self.owner = {
            "driver": identity(Path(__file__)),
            "base_commit": BASE,
            "patch_sha256": PATCH_SHA,
            "paths": {
                n: str(getattr(self, n))
                for n in ("control", "subject", "candidate", "output", "target")
            },
            "github": {
                n: os.environ.get(n)
                for n in (
                    "GITHUB_RUN_ID",
                    "GITHUB_RUN_ATTEMPT",
                    "GITHUB_SHA",
                    "GITHUB_REF",
                )
            },
        }

    def admit_existing(self):
        owner = self.output / "OWNER.json"
        require(
            owner.is_file() and not owner.is_symlink(), "output has no admitted owner"
        )
        require(
            json.loads(owner.read_text()) == self.owner,
            "output belongs to another invocation",
        )
        result = self.output / "RESULT.json"
        require(result.is_file() and not result.is_symlink(), "owned result is missing")
        self.report = json.loads(result.read_text())

    def save(self):
        require(self.may_write, "this phase has no evidence write ownership")
        write_json(self.output / "RESULT.json", self.report)

    def load_inputs(self):
        for name, (size, sha) in INPUTS.items():
            actual = identity(self.candidate / name)
            require(
                actual["bytes"] == size and actual["sha256"] == sha,
                f"frozen input differs: {name}",
            )
            self.inputs[name] = actual
        self.candidate_identity = json.loads(
            (self.candidate / "RUNTIMEFIX_SOURCE_IDENTITY.json").read_text()
        )
        binding = json.loads((self.candidate / "SOURCE_TEST_BINDING.json").read_text())
        prior = json.loads(
            (self.candidate / "THIRD_GATE_OBSERVATIONS.json").read_text()
        )
        self.files = self.candidate_identity["files"]
        self.required = binding["standard_gate"]["required_test_names"]
        self.ignored = prior["original_ignored"]
        require(
            self.candidate_identity["base_commit"] == BASE, "candidate baseline differs"
        )
        require(
            self.candidate_identity["patch_sha256"] == PATCH_SHA,
            "patch binding differs",
        )
        require(
            len(self.files) == 17
            and all(
                n.startswith("codex-rs/hepta-agentd/src/")
                and n.endswith(".rs")
                and ".." not in Path(n).parts
                for n in self.files
            ),
            "candidate is not the frozen 17-file source scope",
        )
        require(
            len(self.required) == len(set(self.required)) == 9, "required tests differ"
        )
        require(len({row["name"] for row in self.ignored}) == 6, "ignored list differs")

    def stage(self, name, command, cwd=None):
        cwd = cwd or self.subject
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        start = time.monotonic()
        row = {"name": name, "command": command, "cwd": str(cwd), "status": "running"}
        self.report["stages"].append(row)
        self.save()
        print(
            json.dumps({"stage": name, "event": "started", "command": command}),
            flush=True,
        )
        try:
            with (self.output / f"{name}.stdout.log").open("xb") as stdout:
                with (self.output / f"{name}.stderr.log").open("xb") as stderr:
                    process = subprocess.run(
                        command, cwd=cwd, env=self.env, stdout=stdout, stderr=stderr
                    )
            row.update(status="finished", exit_code=process.returncode)
        except Exception as error:
            row.update(
                status="execution_error", error=f"{type(error).__name__}: {error}"
            )
            raise
        finally:
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            row.update(
                wall_seconds=time.monotonic() - start,
                child_user_cpu_seconds=after.ru_utime - before.ru_utime,
                child_system_cpu_seconds=after.ru_stime - before.ru_stime,
                children_cumulative_maxrss_kib=after.ru_maxrss,
            )
            self.save()
            print(json.dumps({"stage": name, **row}), flush=True)
        return row["exit_code"]

    def checked(self, name, command, cwd=None):
        require(self.stage(name, command, cwd) == 0, f"stage failed: {name}")

    def source_state(self):
        paths = (
            git(self.subject, "diff", "--name-only", "--no-renames", "HEAD")
            .decode()
            .splitlines()
        )
        untracked = git(
            self.subject, "ls-files", "--others", "--exclude-standard", "-z"
        ).decode()
        patch = git(
            self.subject,
            "diff",
            "--binary",
            "--no-ext-diff",
            "--no-color",
            "--abbrev=10",
            "HEAD",
        )
        files = {name: identity(self.subject / name) for name in self.files}
        return files, paths, untracked, patch

    def require_exact_source(self):
        require(
            git(self.subject, "rev-parse", "HEAD").decode().strip() == BASE,
            "subject HEAD changed from the frozen baseline",
        )
        files, paths, untracked, patch = self.source_state()
        require(
            set(paths) == set(self.files) and len(paths) == 17,
            "changed paths differ from the frozen 17 files",
        )
        require(not untracked, "unexpected non-ignored untracked source files")
        require(files == self.files, "candidate file bytes differ")
        require(
            hashlib.sha256(patch).hexdigest() == PATCH_SHA, "whole source diff differs"
        )
        return files

    def junit_paths(self):
        return [
            self.target / "nextest/local/junit.xml",
            self.subject / "codex-rs/target/nextest/local/junit.xml",
            self.subject / "target/nextest/local/junit.xml",
        ]

    def capture_junit(self):
        found = [path for path in self.junit_paths() if path.is_file()]
        reports = []
        for index, path in enumerate(found):
            destination = self.output / f"test-{index}.junit.xml"
            shutil.copyfile(path, destination)
            reports.append(
                {
                    "original_path": str(path),
                    "copy": destination.name,
                    **junit_observation(
                        destination, self.required, [r["name"] for r in self.ignored]
                    ),
                }
            )
        self.report["junit_reports"] = reports
        self.save()
        return reports

    def prepare(self):
        self.output.mkdir(mode=0o700)
        self.may_write = True
        write_json(self.output / "OWNER.json", self.owner)
        self.report = {
            "schema": "hepta-cell-invocation-ci-v1",
            "status": "preparing",
            "base_commit": BASE,
            "patch_sha256": PATCH_SHA,
            "stages": [],
            "errors": [],
            "test_command_started": False,
            "driver_identity": identity(Path(__file__)),
            "paths": {
                n: str(getattr(self, n))
                for n in ("control", "subject", "candidate", "output", "target")
            },
        }
        self.save()
        self.load_inputs()
        control_head = git(self.control, "rev-parse", "HEAD").decode().strip()
        if os.environ.get("GITHUB_ACTIONS") == "true":
            require(os.environ.get("GITHUB_REF") == BRANCH, "wrong task branch")
            require(
                control_head == os.environ.get("GITHUB_SHA"), "wrong workflow checkout"
            )
        self.report.update(
            control_commit=control_head,
            inputs=self.inputs,
            required_tests=self.required,
            original_default_ignored=self.ignored,
        )
        require(
            git(self.subject, "rev-parse", "HEAD").decode().strip() == BASE,
            "subject checkout is not the frozen baseline",
        )
        require(
            not git(self.subject, "status", "--porcelain", "--untracked-files=all"),
            "subject must start clean",
        )
        before = protected_inventory(self.subject)
        write_json(self.output / "PROTECTED_BEFORE.json", before)
        self.report["control_action_inputs"] = {}
        for name in CONTROL_SHARED:
            original, control = (
                identity(self.subject / name),
                identity(self.control / name),
            )
            require(original == control, f"control V8 action input drifted: {name}")
            self.report["control_action_inputs"][name] = control
        for row in self.ignored:
            text = (self.subject / row["path"]).read_text()
            require(f"fn {row['name']}(" in text, "original ignored testcase missing")
        self.target.mkdir(mode=0o700)
        require(
            not any(path.exists() for path in self.junit_paths()), "stale JUnit exists"
        )
        short_tmp = Path(tempfile.mkdtemp(prefix="hc-", dir="/tmp"))
        require(
            stat.S_IMODE(short_tmp.stat().st_mode) == 0o700, "TMPDIR is not private"
        )
        self.report["short_tmpdir"] = str(short_tmp)
        self.checked(
            "patch-check", ["git", "apply", "--check", str(self.candidate / PATCH_NAME)]
        )
        self.checked("patch-apply", ["git", "apply", str(self.candidate / PATCH_NAME)])
        self.checked("track-new-files", ["git", "add", "--intent-to-add", "--all"])
        prepared = self.require_exact_source()
        require(
            protected_inventory(self.subject) == before,
            "patch changed protected inputs",
        )
        self.checked("prepared-diff-check", ["git", "diff", "--check"])
        write_json(self.output / "PREPARED_SOURCE_IDENTITY.json", prepared)
        for name in INPUTS:
            shutil.copyfile(self.candidate / name, self.output / name)
        self.report["status"] = "prepared_not_executed"
        self.save()

    def run(self):
        self.admit_existing()
        require(
            self.report["status"] == "prepared_not_executed",
            "run is not fresh and prepared",
        )
        self.load_inputs()
        require(
            self.report["driver_identity"] == identity(Path(__file__)), "driver changed"
        )
        require(
            self.report["paths"]
            == {n: str(getattr(self, n)) for n in self.report["paths"]},
            "prepared paths changed",
        )
        require(
            git(self.control, "rev-parse", "HEAD").decode().strip()
            == self.report["control_commit"],
            "control checkout changed",
        )
        require(
            git(self.subject, "rev-parse", "HEAD").decode().strip() == BASE,
            "subject baseline changed",
        )
        self.require_exact_source()
        require(
            not any(path.exists() for path in self.junit_paths()),
            "stale JUnit before test",
        )
        short_tmp = Path(self.report["short_tmpdir"])
        require(
            short_tmp.is_dir()
            and not short_tmp.is_symlink()
            and stat.S_IMODE(short_tmp.stat().st_mode) == 0o700,
            "TMPDIR changed",
        )
        with (self.output / "RUN_ADMITTED.json").open("x") as admitted:
            admitted.write(json.dumps(self.owner, sort_keys=True) + "\n")
        self.may_write = True
        self.env.update(
            RUSTUP_TOOLCHAIN="1.96.0",
            RUSTUP_AUTO_INSTALL="0",
            CARGO_TARGET_DIR=str(self.target),
            CARGO_BUILD_JOBS="1",
            CARGO_INCREMENTAL="0",
            TMPDIR=str(short_tmp),
        )
        allowed = (
            "RUSTUP_TOOLCHAIN",
            "CARGO_HOME",
            "CARGO_TARGET_DIR",
            "CARGO_BUILD_JOBS",
            "CARGO_INCREMENTAL",
            "CARGO_BUILD_TARGET",
            "TMPDIR",
            "CARGO_NET_OFFLINE",
            "RUSTFLAGS",
            "CODEX_SANDBOX_NETWORK_DISABLED",
            "CODEX_SANDBOX",
            "RUSTY_V8_ARCHIVE",
            "RUSTY_V8_SRC_BINDING_PATH",
        )
        self.report.update(
            status="running", environment={n: self.env.get(n) for n in allowed}
        )
        versions = [
            ("rustc", ["rustc", "--version"], "rustc 1.96.0 "),
            ("cargo", ["cargo", "--version"], "cargo 1.96.0 "),
            ("nextest", ["cargo", "nextest", "--version"], "cargo-nextest 0.9.154"),
            ("just", ["just", "--version"], "just 1.58.0"),
            ("clippy", ["cargo", "clippy", "--version"], "clippy "),
            ("rustfmt", ["rustfmt", "--version"], "rustfmt "),
        ]
        for name, command, prefix in versions:
            self.checked(f"version-{name}", command, self.subject / "codex-rs")
            actual = (self.output / f"version-{name}.stdout.log").read_text().strip()
            require(actual.startswith(prefix), f"unexpected {name} version: {actual}")
        write_json(
            self.output / "TESTED_SOURCE_IDENTITY.json", self.require_exact_source()
        )
        self.checked("build-codex-cli", CLI_COMMAND, self.subject / "codex-rs")
        binary = self.target / "dev-small/codex"
        self.report["real_cli_binary"] = {"path": str(binary), **identity(binary)}
        require(os.access(binary, os.X_OK), "real codex binary is not executable")
        self.report["test_command_started"] = True
        result = self.stage("test", TEST_COMMAND)
        reports = self.capture_junit()
        require(
            result == 0, "standard test command failed; preserved all available JUnit"
        )
        require(
            bool(reports) and all(r["valid"] for r in reports),
            "JUnit gate did not pass",
        )
        clean_log = re.sub(
            r"\x1b\[[0-9;]*[A-Za-z]",
            "",
            (self.output / "test.stderr.log").read_text(errors="replace"),
        )
        summary = [line for line in clean_log.splitlines() if "Summary" in line]
        require(
            bool(summary)
            and re.search(r"\b331 tests run:", summary[-1])
            and re.search(r"\b6 skipped\b", summary[-1]),
            "nextest summary counts differ",
        )
        self.report["nextest_summary"] = summary[-1]
        self.report["formatter_input_paths"] = sorted(self.require_exact_source())
        self.checked(
            "fix",
            [
                "just",
                "fix",
                "-p",
                "codex-hepta-agentd",
                "--locked",
                "--profile",
                "dev-small",
            ],
        )
        self.checked("fmt", ["just", "fmt"])
        require(
            "No changed files need formatting"
            not in (self.output / "fmt.stdout.log").read_text(),
            "formatter examined no files",
        )
        self.checked("final-diff-check", ["git", "diff", "--check"])
        self.require_exact_source()
        require(
            protected_inventory(self.subject)
            == json.loads((self.output / "PROTECTED_BEFORE.json").read_text()),
            "protected inputs changed",
        )
        self.report["status"] = "passed"
        self.save()

    def capture(self):
        require(self.may_write, "cannot capture into an output this phase does not own")
        if not self.report:
            result = self.output / "RESULT.json"
            self.report = (
                json.loads(result.read_text())
                if result.is_file()
                else {
                    "schema": "hepta-cell-invocation-ci-v1",
                    "status": "failed",
                    "errors": ["Preparation never completed"],
                    "stages": [],
                    "test_command_started": False,
                }
            )
        try:
            self.load_inputs()
            if (self.subject / ".git").exists():
                final = {}
                for name in self.files:
                    path = self.subject / name
                    if path.is_file() and not path.is_symlink():
                        final[name] = identity(path)
                        dest = self.output / "final-source" / name
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(path, dest)
                write_json(self.output / "FINAL_SOURCE_IDENTITY.json", final)
                protected = protected_inventory(self.subject)
                write_json(self.output / "PROTECTED_AFTER.json", protected)
                patch = git(
                    self.subject,
                    "diff",
                    "--binary",
                    "--no-ext-diff",
                    "--no-color",
                    "--abbrev=10",
                    "HEAD",
                )
                (self.output / "FINAL.patch").write_bytes(patch)
                self.report["final_patch_sha256"] = hashlib.sha256(patch).hexdigest()
                before = self.output / "PROTECTED_BEFORE.json"
                self.report["protected_unchanged"] = (
                    before.is_file() and protected == json.loads(before.read_text())
                )
                reports = self.capture_junit()
                if self.report["status"] == "passed":
                    require(
                        bool(reports) and all(r["valid"] for r in reports),
                        "final JUnit evidence did not establish the passing suite",
                    )
                    require(
                        len({r["identity"]["sha256"] for r in reports}) == 1,
                        "conflicting JUnit reports",
                    )
                    self.require_exact_source()
                    require(
                        self.report["protected_unchanged"], "protected inputs changed"
                    )
        except Exception as error:
            self.report["status"] = "failed"
            self.report.setdefault("errors", []).append(
                f"capture: {type(error).__name__}: {error}"
            )
        self.save()
        artifacts = {
            str(p.relative_to(self.output)): identity(p)
            for p in sorted(self.output.rglob("*"))
            if p.is_file() and p.name != "ARTIFACTS.json"
        }
        write_json(self.output / "ARTIFACTS.json", artifacts)

    def collect(self):
        if self.output.exists():
            self.admit_existing()
        else:
            self.output.mkdir(mode=0o700)
            write_json(self.output / "OWNER.json", self.owner)
            self.report = {
                "schema": "hepta-cell-invocation-ci-v1",
                "status": "failed",
                "errors": ["Preparation never completed"],
                "stages": [],
                "test_command_started": False,
            }
        self.may_write = True
        if self.report["status"] != "passed":
            self.report["status"] = "failed"
            self.report.setdefault("errors", []).append(
                "run did not complete a passing gate"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "run", "collect"))
    for name in ("control", "subject", "candidate", "output", "target"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    gate = Gate(args)
    started = time.monotonic()
    try:
        if args.mode == "prepare":
            gate.prepare()
        elif args.mode == "run":
            gate.run()
        else:
            gate.collect()
    except Exception as error:
        message = f"{args.mode}: {type(error).__name__}: {error}"
        if not gate.may_write:
            print(json.dumps({"status": "rejected_without_writes", "error": message}))
            return 1
        gate.report["status"] = "failed"
        gate.report.setdefault("errors", []).append(message)
    finally:
        if gate.may_write:
            gate.report[f"{args.mode}_wall_seconds"] = time.monotonic() - started
            gate.capture()
    good = gate.report["status"] == (
        "prepared_not_executed" if args.mode == "prepare" else "passed"
    )
    print(
        json.dumps(
            {
                "status": gate.report["status"],
                "output": str(gate.output),
                "test_command_started": gate.report.get("test_command_started", False),
            }
        )
    )
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())

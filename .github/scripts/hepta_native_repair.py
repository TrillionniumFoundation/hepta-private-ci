#!/usr/bin/env python3
"""Qualify two existing Rust PRs in private copies; never publish Git refs."""

import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import tomllib
import traceback
import xml.etree.ElementTree as ET

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
PR_BRANCHES = {
    8467: "integration/rust-neuron-source-reviewed-20261212-e6cc",
    8585: "integration/rust-neuron-source-next-20261212-e6cc",
}
CORE_PACKAGES = {
    "codex-state": "codex-rs/state",
    "codex-utils-path": "codex-rs/utils/path-utils",
    "codex-hepta-memory": "codex-rs/hepta-memory",
    "codex-hepta-learning-artifacts": "codex-rs/hepta-learning-artifacts",
}
DRAFT_PACKAGES = {
    "codex-hepta-agentd": "codex-rs/hepta-agentd",
    "codex-hepta-automation": "codex-rs/hepta-automation",
}
TEST_FIXTURE_BINARIES = {
    "test_stdio_server": ("codex-rmcp-client", "codex-rs/rmcp-client"),
    "codex-code-mode-host": ("codex-code-mode-host", "codex-rs/code-mode-host"),
    "bwrap": ("codex-bwrap", "codex-rs/bwrap"),
}
LOCK_PATHS = {"codex-rs/Cargo.lock", "MODULE.bazel.lock"}
CALLER_PYTHON = {
    "scripts/verify_hepta_callers.py",
    "scripts/hepta_typed_callers.py",
    "qa/b4-no-bypass/test_typed_receiver_context.py",
}
TOOL_PYTHON = {
    ".github/scripts/hepta_native_repair.py",
    ".github/scripts/test_hepta_native_repair.py",
}
FEATURE_CASE = (
    "production_writer_host::protected_host::tests::local_handoff::"
    "registered_attachment::qualification_writer_cannot_enter_registered_attachment"
)
CALLER_COMMANDS = (
    ("caller-self-test", ["scripts/verify_hepta_callers.py", "self-test"]),
    ("caller-closed-set", ["scripts/verify_hepta_callers.py", "verify"]),
    (
        "caller-b4-tests",
        ["-m", "unittest", "discover", "-s", "qa/b4-no-bypass", "-p", "test_*.py"],
    ),
    (
        "caller-fault-matrix",
        ["-m", "unittest", "discover", "-s", "qa/fault-matrix", "-p", "test_*.py"],
    ),
    (
        "caller-performance",
        ["-m", "unittest", "discover", "-s", "qa/performance", "-p", "test_*.py"],
    ),
    (
        "caller-vertical-slice",
        ["-m", "unittest", "discover", "-s", "qa/vertical-slice", "-p", "test_*.py"],
    ),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def write_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


def event_identity(event, environment):
    require(
        environment.get("GITHUB_EVENT_NAME") == "pull_request",
        "only pull_request events qualify",
    )
    require(
        environment.get("GITHUB_REPOSITORY") == REPOSITORY, "wrong workflow repository"
    )
    number = event.get("number")
    require(
        type(number) is int and number in PR_BRANCHES,
        "PR is outside the two ordinary lanes",
    )
    pr = event.get("pull_request", {})
    head = pr.get("head", {})
    base = pr.get("base", {})
    require(
        head.get("repo", {}).get("full_name") == REPOSITORY,
        "fork heads are outside this workflow",
    )
    require(
        base.get("repo", {}).get("full_name") == REPOSITORY, "wrong base repository"
    )
    require(
        head.get("ref") == PR_BRANCHES[number],
        "unexpected head branch; HIA is outside scope",
    )
    sha = head.get("sha", "")
    require(
        re.fullmatch("[0-9a-f]{40}", sha) is not None,
        "event head is not a full commit identity",
    )
    return {"pr": number, "branch": head["ref"], "head": sha, "base": base.get("sha")}


def external_dependencies(raw):
    packages = tomllib.loads(raw.decode("utf-8")).get("package")
    require(isinstance(packages, list), "Cargo.lock package inventory is absent")
    rows = []
    for package in packages:
        if "source" in package:
            require(
                all(
                    isinstance(package.get(key), str)
                    for key in ("name", "version", "source")
                ),
                "invalid external dependency coordinate",
            )
            checksum = package.get("checksum")
            require(
                checksum is None or isinstance(checksum, str),
                "invalid external checksum",
            )
            rows.append(
                (package["name"], package["version"], package["source"], checksum)
            )
    require(rows, "external dependency inventory must not be empty")
    return Counter(rows)


def inventory_cases(document, packages, feature=False):
    suites = document.get("rust-suites")
    require(isinstance(suites, dict) and suites, "nextest emitted no Rust suites")
    expected = Counter()
    ignored = []
    filtered = []
    seen_packages = set()
    rows = []
    total = 0
    for binary_id, suite in sorted(suites.items()):
        package = suite.get("package-name")
        require(
            package in packages, "nextest listed a package outside the requested scope"
        )
        require(
            suite.get("binary-id") == binary_id, "ambiguous nextest binary identity"
        )
        seen_packages.add(package)
        status = suite.get("status")
        if status == "skipped" and feature:
            filtered.append(
                {"binary_id": binary_id, "package": package, "binary_status": status}
            )
            continue
        require(status == "listed", "nextest did not list a requested binary")
        cases = suite.get("testcases")
        require(isinstance(cases, dict), "nextest omitted testcases")
        for name, case in sorted(cases.items()):
            require(
                isinstance(name, str) and type(case.get("ignored")) is bool,
                "invalid nextest case",
            )
            total += 1
            match = case.get("filter-match", {}).get("status")
            require(match in ("matches", "mismatch"), "unknown nextest filter result")
            row = {
                "binary_id": binary_id,
                "name": name,
                "package": package,
                "ignored": case["ignored"],
                "filter_match": case["filter-match"],
            }
            rows.append(row)
            if case["ignored"]:
                ignored.append(row)
            elif match == "matches":
                expected[(binary_id, name)] += 1
            else:
                require(feature, "a default nonignored test was filtered out")
                filtered.append(row)
    require(
        seen_packages == set(packages), "one requested package has no binary inventory"
    )
    require(
        expected and all(count == 1 for count in expected.values()),
        "empty or duplicate expected native identities",
    )
    require(
        document.get("test-count") == total,
        "nextest test-count differs from its case inventory",
    )
    if feature:
        require(
            len(expected) == 1 and next(iter(expected))[1] == FEATURE_CASE,
            "the original feature-only case must be the sole selected identity",
        )
    return {
        "cases": rows,
        "ignored": ignored,
        "filtered": filtered,
        "expected": [list(identity) for identity in sorted(expected)],
        "expected_count": sum(expected.values()),
    }


def junit_receipt(path, expected):
    root = ET.parse(path).getroot()
    expected = Counter(tuple(identity) for identity in expected)
    actual = Counter()
    cases = []
    for case in root.iter("testcase"):
        identity = (case.get("classname"), case.get("name"))
        require(
            all(isinstance(value, str) and value for value in identity),
            "JUnit case identity is incomplete",
        )
        actual[identity] += 1
        bad = [
            child.tag
            for child in case
            if child.tag
            in {
                "failure",
                "error",
                "skipped",
                "rerunFailure",
                "rerunError",
                "flakyFailure",
                "flakyError",
            }
        ]
        cases.append(
            {
                "binary_id": identity[0],
                "name": identity[1],
                "time": case.get("time"),
                "nonpass_nodes": bad,
            }
        )
    missing = [list(item) for item in (expected - actual).elements()]
    unexpected = [list(item) for item in (actual - expected).elements()]
    valid = (
        bool(actual)
        and not missing
        and not unexpected
        and all(count == 1 for count in actual.values())
        and not any(row["nonpass_nodes"] for row in cases)
    )
    return {
        "cases": cases,
        "count": sum(actual.values()),
        "missing": missing,
        "unexpected": unexpected,
        "exact_identity_pass": valid,
        "sha256": digest(path),
    }


class Evidence:
    def __init__(self, checkout, out, identity):
        self.checkout = Path(checkout).resolve()
        self.out = Path(out).resolve()
        require(
            not self.out.is_relative_to(self.checkout),
            "evidence must be outside the checkout",
        )
        self.out.mkdir(parents=True, exist_ok=False)
        self.root = self.out.with_name(self.out.name + "-private-source")
        require(
            not self.root.exists(),
            "private source already exists; reconcile before repeating",
        )
        self.identity = identity
        self.env = os.environ.copy()
        for key in tuple(self.env):
            if key.startswith("GIT_TRACE") or key in {
                "GIT_DIR",
                "GIT_WORK_TREE",
                "GIT_INDEX_FILE",
                "GIT_OBJECT_DIRECTORY",
                "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                "GH_TOKEN",
                "GITHUB_TOKEN",
            }:
                self.env.pop(key, None)
        self.env.update(
            GIT_TERMINAL_PROMPT="0",
            GIT_NO_REPLACE_OBJECTS="1",
            GIT_OPTIONAL_LOCKS="0",
            PYTHONDONTWRITEBYTECODE="1",
            CARGO_TERM_COLOR="never",
            NEXTEST_PROFILE="local",
            CARGO_INCREMENTAL="0",
            RUST_MIN_STACK="8388608",
        )
        self.env["PATH"] = (
            str(Path(sys.executable).resolve().parent)
            + os.pathsep
            + self.env.get("PATH", "")
        )
        self.index = self.out / "snapshot.index"
        self.started = time.monotonic()
        self.summary = {
            "schema": "hepta-native-repair.v1",
            "identity": identity,
            "platform": sys.platform,
            "run_id": os.environ.get("GITHUB_RUN_ID"),
            "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
            "status": "running",
            "commands": [],
            "snapshots": {},
            "published_refs": 0,
        }
        self.save()
        require(
            self.git("rev-parse", "HEAD", root=self.checkout).decode().strip()
            == identity["head"],
            "checkout differs from exact event head",
        )
        require(
            not self.git(
                "status",
                "--porcelain=v1",
                "-z",
                "--untracked-files=all",
                root=self.checkout,
            ),
            "original checkout is dirty",
        )
        subprocess.run(
            [
                "git",
                "-c",
                "core.autocrlf=false",
                "clone",
                "--no-hardlinks",
                "--no-checkout",
                str(self.checkout),
                str(self.root),
            ],
            env=self.env,
            check=True,
        )
        self.git("config", "core.autocrlf", "false")
        self.git("config", "core.longpaths", "true")
        self.git("checkout", "--detach", identity["head"])
        self.env["CODEX_REPO_ROOT"] = str(self.root)
        if sys.platform.startswith("linux"):
            self.tmp = Path(tempfile.mkdtemp(prefix="hpn-", dir="/tmp"))
            require(
                len(os.fsencode(self.tmp)) <= 32,
                "native temporary root leaves no room for original Unix sockets",
            )
        else:
            self.tmp = self.out.with_name(self.out.name + "-native-tmp")
            self.tmp.mkdir(mode=0o700)
        if os.name != "nt":
            require(
                self.tmp.stat().st_uid == os.getuid()
                and stat.S_IMODE(self.tmp.stat().st_mode) == 0o700,
                "native temporary root is not private",
            )
        self.env.update(TMPDIR=str(self.tmp), TEMP=str(self.tmp), TMP=str(self.tmp))
        self.summary["native_tmp"] = str(self.tmp)
        self.original = self.snapshot("original")
        require(
            self.original["tree"]
            == self.git("rev-parse", "HEAD^{tree}").decode().strip(),
            "private source bytes differ from HEAD",
        )

    def save(self):
        write_json(self.out / "summary.json", self.summary)

    def git(self, *args, root=None, index=None, data=None):
        env = self.env.copy()
        if index is not None:
            env["GIT_INDEX_FILE"] = str(index)
        return subprocess.check_output(
            ["git", "-c", "core.autocrlf=false", "-c", "core.longpaths=true", *args],
            cwd=root or self.root,
            env=env,
            input=data,
        )

    def tree(self):
        self.git("read-tree", "HEAD", index=self.index)
        self.git("add", "-A", "--", ".", index=self.index)
        return self.git("write-tree", index=self.index).decode().strip()

    def entries(self, tree):
        rows = []
        for item in self.git("ls-tree", "-r", "-z", tree).split(b"\0"):
            if not item:
                continue
            prefix, name = item.split(b"\t", 1)
            mode, kind, blob = prefix.decode().split()
            require(
                kind == "blob" and mode in {"100644", "100755", "120000"},
                "gitlinks and unknown object types cannot qualify",
            )
            rows.append((name.decode("utf-8"), mode, blob))
        return rows

    def snapshot(self, label):
        tree = self.tree()
        rows = []
        raw_manifest = self.out / (label + ".inputs.jsonl.gz")
        with (
            raw_manifest.open("wb") as raw,
            gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as output,
        ):
            for relative, mode, blob in self.entries(tree):
                path = self.root / relative
                require(
                    path.parent.resolve().is_relative_to(self.root),
                    "input parent escapes private source",
                )
                info = path.lstat()
                if stat.S_ISLNK(info.st_mode):
                    require(mode == "120000", "unexpected worktree symlink")
                    data = os.fsencode(os.readlink(path))
                else:
                    require(stat.S_ISREG(info.st_mode), "input is not a regular file")
                    data = path.read_bytes()
                actual = hashlib.sha1(
                    b"blob " + str(len(data)).encode() + b"\0" + data
                ).hexdigest()
                require(
                    actual == blob, "Git filters or working bytes changed: " + relative
                )
                row = {
                    "path": relative,
                    "mode": mode,
                    "git_blob": blob,
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
                output.write((json.dumps(row, sort_keys=True) + "\n").encode())
                rows.append(row)
        record = {
            "head": self.identity["head"],
            "tree": tree,
            "files": len(rows),
            "bytes": sum(row["bytes"] for row in rows),
            "rust_files": sum(row["path"].endswith(".rs") for row in rows),
            "inputs": raw_manifest.name,
            "inputs_sha256": digest(raw_manifest),
        }
        write_json(self.out / (label + ".source.json"), record)
        self.summary["snapshots"][label] = record
        self.save()
        return record

    def run(self, label, argv, cwd=None, mutates=False, deadline=None):
        before = self.tree()
        stdout = self.out / (label + ".stdout.log")
        stderr = self.out / (label + ".stderr.log")
        record = {
            "label": label,
            "argv": argv,
            "cwd": str(cwd or self.root),
            "before_tree": before,
            "started_unix_ns": time.time_ns(),
            "status": "running",
        }
        self.summary["commands"].append(record)
        self.save()
        if deadline is not None:
            require(
                Path(argv[0]).resolve() == Path(sys.executable).resolve()
                and sys.platform.startswith("linux"),
                "only the Linux Python caller gate has a controller termination budget",
            )
        remaining = deadline - time.monotonic() if deadline is not None else None
        result = 124
        began = time.monotonic()
        print("START", label, flush=True)
        with stdout.open("wb") as out, stderr.open("wb") as err:
            if remaining is not None and remaining <= 0:
                record["not_run"] = "command budget exhausted"
            else:
                options = {"start_new_session": True} if os.name != "nt" else {}
                try:
                    process = subprocess.Popen(
                        argv,
                        cwd=cwd or self.root,
                        env=self.env,
                        stdin=subprocess.DEVNULL,
                        stdout=out,
                        stderr=err,
                        **options,
                    )
                    try:
                        result = (
                            process.wait()
                            if remaining is None
                            else process.wait(timeout=remaining)
                        )
                    except subprocess.TimeoutExpired:
                        require(
                            deadline is not None,
                            "native commands must be left to their workflow timeout",
                        )
                        record["timed_out"] = True
                        os.killpg(process.pid, signal.SIGTERM)
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            os.killpg(process.pid, signal.SIGKILL)
                        process.wait()
                        result = 124
                except OSError as error:
                    err.write((str(error) + "\n").encode())
                    result = 127
        after = self.tree()
        record.update(
            status="completed",
            process_exit_code=result,
            exit_code=result,
            after_tree=after,
            wall_seconds=time.monotonic() - began,
            finished_unix_ns=time.time_ns(),
            stdout=stdout.name,
            stderr=stderr.name,
            stdout_sha256=digest(stdout),
            stderr_sha256=digest(stderr),
        )
        if not mutates and before != after:
            record["source_mutation"] = True
            record["exit_code"] = 125
        self.save()
        print("END", label, "exit", record["exit_code"], flush=True)
        return record

    def checked(self, label, argv, **options):
        record = self.run(label, argv, **options)
        require(
            record["exit_code"] == 0,
            label + " failed; original exit=" + str(record["process_exit_code"]),
        )
        return record

    def changed_paths(self, before, after):
        return {
            os.fsdecode(item)
            for item in self.git(
                "diff", "--name-only", "--no-renames", "-z", before, after, "--"
            ).split(b"\0")
            if item
        }

    def export(self, snapshot, label):
        patch = self.out / (label + ".patch")
        patch.write_bytes(
            self.git(
                "diff",
                "--binary",
                "--no-ext-diff",
                self.identity["head"],
                snapshot["tree"],
                "--",
            )
        )
        files = []
        modes = {name: mode for name, mode, _ in self.entries(snapshot["tree"])}
        for relative in sorted(
            self.changed_paths(self.identity["head"], snapshot["tree"])
        ):
            path = self.root / relative
            entry = {
                "path": relative,
                "deleted": not path.exists() and not path.is_symlink(),
            }
            if not entry["deleted"]:
                entry["mode"] = modes[relative]
                content = (
                    os.fsencode(os.readlink(path))
                    if path.is_symlink()
                    else path.read_bytes()
                )
                entry.update(
                    bytes=len(content),
                    sha256=hashlib.sha256(content).hexdigest(),
                    content=content.decode("utf-8"),
                )
            files.append(entry)
        write_json(self.out / (label + ".files.json"), files)
        return {
            "identity": self.identity,
            "tree": snapshot["tree"],
            "patch": patch.name,
            "patch_sha256": digest(patch),
            "files": label + ".files.json",
            "files_sha256": digest(self.out / (label + ".files.json")),
            "paths": sorted(row["path"] for row in files),
        }

    def finish(self):
        final = self.snapshot("final")
        self.summary["export"] = self.export(final, "candidate")
        self.summary["checkout_unchanged"] = (
            not bool(
                self.git(
                    "status",
                    "--porcelain=v1",
                    "-z",
                    "--untracked-files=all",
                    root=self.checkout,
                )
            )
            and self.git("rev-parse", "HEAD", root=self.checkout).decode().strip()
            == self.identity["head"]
        )
        require(
            self.summary["checkout_unchanged"], "original workflow checkout changed"
        )
        tested = self.summary["snapshots"].get("tested")
        self.summary["final_matches_tested"] = (
            tested is not None
            and tested["tree"] == final["tree"]
            and tested["inputs_sha256"] == final["inputs_sha256"]
        )
        self.save()


def packages_for(identity):
    return CORE_PACKAGES | (DRAFT_PACKAGES if identity["pr"] == 8585 else {})


def validate_packages(evidence, metadata):
    rows = {}
    for package in metadata.get("packages", []):
        if package.get("name") in packages_for(evidence.identity):
            require(package["name"] not in rows, "duplicate selected workspace package")
            rows[package["name"]] = package
    require(
        set(rows) == set(packages_for(evidence.identity)),
        "selected workspace package missing",
    )
    for name, relative in packages_for(evidence.identity).items():
        require(
            Path(rows[name]["manifest_path"]).resolve()
            == evidence.root / relative / "Cargo.toml",
            "selected package resolved outside its original workspace path",
        )


def metadata_locked(evidence):
    record = evidence.checked(
        "cargo-metadata-locked",
        ["cargo", "metadata", "--locked", "--no-deps", "--format-version=1"],
        cwd=evidence.root / "codex-rs",
    )
    metadata = json.loads((evidence.out / record["stdout"]).read_text(encoding="utf-8"))
    validate_packages(evidence, metadata)
    return metadata


def prepare(evidence):
    require(
        sys.platform.startswith("linux"),
        "lock generation requires the original Linux Bazel entry point",
    )
    cargo_lock = evidence.root / "codex-rs/Cargo.lock"
    external = external_dependencies(cargo_lock.read_bytes())
    evidence.checked(
        "cargo-workspace-lock-update",
        ["cargo", "update", "--workspace"],
        cwd=evidence.root / "codex-rs",
        mutates=True,
    )
    current_external = external_dependencies(cargo_lock.read_bytes())
    changes = evidence.changed_paths(evidence.original["tree"], evidence.tree())
    write_json(
        evidence.out / "external-dependency-comparison.json",
        {
            "before": sorted([list(row) for row in external.elements()], key=repr),
            "after": sorted(
                [list(row) for row in current_external.elements()], key=repr
            ),
            "exact_equal": external == current_external,
        },
    )
    require(
        external == current_external,
        "external dependency version/source/checksum inventory changed",
    )
    require(
        changes <= {"codex-rs/Cargo.lock"},
        "Cargo update changed files other than its workspace lock",
    )
    metadata_locked(evidence)
    evidence.checked("bazel-lock-update", ["just", "bazel-lock-update"], mutates=True)
    require(
        evidence.changed_paths(evidence.original["tree"], evidence.tree())
        <= LOCK_PATHS,
        "Bazel generation changed files outside the two locks",
    )
    evidence.checked("bazel-lock-check", ["just", "bazel-lock-check"])
    generated = evidence.snapshot("generated")
    bundle = evidence.export(generated, "prepared")
    bundle.update(
        ready=True,
        run_id=evidence.summary["run_id"],
        run_attempt=evidence.summary["run_attempt"],
        external_dependencies_unchanged=True,
        generated=generated,
    )
    write_json(evidence.out / "prepared.json", bundle)
    evidence.summary["prepared"] = bundle


def apply_prepared(evidence, directory):
    directory = Path(directory).resolve()
    bundle = json.loads((directory / "prepared.json").read_text(encoding="utf-8"))
    require(
        bundle.get("ready") is True
        and bundle.get("external_dependencies_unchanged") is True,
        "Linux preparation did not complete",
    )
    require(
        bundle.get("identity") == evidence.identity,
        "lock artifact belongs to another exact PR head",
    )
    require(
        bundle.get("run_id") == evidence.summary["run_id"]
        and bundle.get("run_attempt") == evidence.summary["run_attempt"],
        "lock artifact belongs to another workflow attempt",
    )
    require(
        set(bundle.get("paths", [])) <= LOCK_PATHS,
        "lock artifact contains non-lock changes",
    )
    require(
        bundle.get("patch") == "prepared.patch"
        and bundle.get("files") == "prepared.files.json",
        "unexpected lock artifact filenames",
    )
    patch = directory / "prepared.patch"
    require(digest(patch) == bundle.get("patch_sha256"), "lock artifact patch changed")
    require(
        digest(directory / "prepared.files.json") == bundle.get("files_sha256"),
        "lock artifact file inventory changed",
    )
    before_external = external_dependencies(
        (evidence.root / "codex-rs/Cargo.lock").read_bytes()
    )
    if patch.stat().st_size:
        evidence.git("apply", "--check", "--binary", str(patch))
        evidence.git("apply", "--binary", str(patch))
    generated = evidence.snapshot("generated")
    require(
        generated["tree"] == bundle.get("tree"),
        "reconstructed source differs from the exact Linux generated tree",
    )
    require(
        evidence.changed_paths(evidence.original["tree"], generated["tree"])
        <= LOCK_PATHS,
        "reconstructed lock changes escaped scope",
    )
    require(
        external_dependencies((evidence.root / "codex-rs/Cargo.lock").read_bytes())
        == before_external,
        "reconstructed external dependencies changed",
    )
    evidence.summary["linux_prepared_tree"] = bundle["tree"]
    evidence.save()


def bind_cli(evidence, metadata):
    record = evidence.checked(
        "build-current-codex-cli",
        [
            "cargo",
            "build",
            "--locked",
            "--profile",
            "ci-test",
            "-p",
            "codex-cli",
            "--bin",
            "codex",
            "--message-format=json",
        ],
        cwd=evidence.root / "codex-rs",
    )
    artifacts = []
    for line in (
        (evidence.out / record["stdout"]).read_text(encoding="utf-8").splitlines()
    ):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (
            row.get("reason") == "compiler-artifact"
            and row.get("target", {}).get("name") == "codex"
            and row.get("target", {}).get("kind") == ["bin"]
            and row.get("executable")
        ):
            artifacts.append(row)
    require(
        len(artifacts) == 1,
        "actual source-built Codex executable is missing or ambiguous",
    )
    artifact = artifacts[0]
    require(
        Path(artifact["manifest_path"]).resolve()
        == evidence.root / "codex-rs/cli/Cargo.toml",
        "CLI artifact resolved outside the original workspace",
    )
    executable = Path(artifact["executable"]).resolve()
    require(
        executable.is_relative_to(Path(metadata["target_directory"]).resolve()),
        "CLI escaped Cargo's declared target directory",
    )
    destination = evidence.out.with_name(evidence.out.name + "-qualified-cli")
    destination.mkdir()
    bound = destination / ("codex.exe" if os.name == "nt" else "codex")
    with executable.open("rb") as source, bound.open("xb") as target:
        shutil.copyfileobj(source, target)
        target.flush()
        os.fsync(target.fileno())
    bound.chmod(0o555)
    require(
        digest(bound) == digest(executable),
        "bound CLI differs from the compiler artifact",
    )
    with bound.open("rb") as source:
        signature = source.read(4)
    require(
        signature[:2] == b"MZ" if os.name == "nt" else signature == b"\x7fELF",
        "CLI format does not match the native platform",
    )
    record = {
        "path": str(bound),
        "source_artifact": str(executable),
        "sha256": digest(bound),
        "bytes": bound.stat().st_size,
        "source_tree": evidence.tree(),
        "compiler_artifact": artifact,
    }
    evidence.summary["bound_cli"] = record
    evidence.env.update(
        CARGO_BIN_EXE_codex=str(bound), HEPTA_COGNITIVE_TEST_CODEX_EXE=str(bound)
    )
    evidence.save()
    bind_test_fixtures(evidence, metadata)


def bind_test_fixtures(evidence, metadata):
    destination = Path(evidence.summary["bound_cli"]["path"]).parent
    require(
        destination == evidence.out.with_name(evidence.out.name + "-qualified-cli")
        and destination.is_dir()
        and not destination.is_symlink(),
        "fixture destination differs from the current qualified CLI",
    )
    bound = {}
    for binary, (package_name, relative) in TEST_FIXTURE_BINARIES.items():
        packages = [
            package
            for package in metadata.get("packages", [])
            if package.get("name") == package_name
        ]
        require(len(packages) == 1, "fixture workspace package missing or ambiguous")
        package = packages[0]
        manifest = evidence.root / relative / "Cargo.toml"
        require(
            Path(package["manifest_path"]).resolve() == manifest,
            "fixture package resolved outside its original workspace path",
        )
        targets = [
            target
            for target in package.get("targets", [])
            if target.get("name") == binary and target.get("kind") == ["bin"]
        ]
        require(
            len(targets) == 1 and not targets[0].get("required-features"),
            "original fixture binary target missing or requires reviewed features",
        )
        if binary == "bwrap" and sys.platform.startswith("linux"):
            require(
                "CODEX_SKIP_BWRAP_BUILD" not in evidence.env,
                "Linux qualification cannot use the unavailable bwrap stub",
            )
            vendor = evidence.root / "codex-rs/vendor/bubblewrap"
            require(
                vendor.is_dir() and not vendor.is_symlink(),
                "current vendored bubblewrap source is absent",
            )
            evidence.env["CODEX_BWRAP_SOURCE_DIR"] = str(vendor)
        record = evidence.checked(
            "build-current-" + binary,
            [
                "cargo",
                "build",
                "--locked",
                "--profile",
                "ci-test",
                "-p",
                package_name,
                "--bin",
                binary,
                "--message-format=json",
            ],
            cwd=evidence.root / "codex-rs",
        )
        artifacts = []
        for line in (
            (evidence.out / record["stdout"]).read_text(encoding="utf-8").splitlines()
        ):
            try:
                artifact = json.loads(line)
            except json.JSONDecodeError:
                continue
            if (
                artifact.get("reason") == "compiler-artifact"
                and artifact.get("target", {}).get("name") == binary
                and artifact.get("target", {}).get("kind") == ["bin"]
                and artifact.get("executable")
            ):
                artifacts.append(artifact)
        require(len(artifacts) == 1, "source-built fixture missing or ambiguous")
        artifact = artifacts[0]
        require(
            artifact.get("package_id") == package["id"]
            and Path(artifact["manifest_path"]).resolve() == manifest
            and artifact.get("profile", {}).get("test") is False,
            "fixture compiler artifact differs from the original package target",
        )
        executable = Path(artifact["executable"])
        require(
            executable.is_absolute()
            and executable.is_file()
            and not executable.is_symlink()
            and executable.resolve().is_relative_to(
                Path(metadata["target_directory"]).resolve()
            ),
            "fixture executable escaped Cargo's declared target directory",
        )
        executable = executable.resolve()
        target = destination / (binary + (".exe" if os.name == "nt" else ""))
        with executable.open("rb") as source, target.open("xb") as output:
            shutil.copyfileobj(source, output)
            output.flush()
            os.fsync(output.fileno())
        target.chmod(0o555)
        require(digest(target) == digest(executable), "bound fixture bytes differ")
        with target.open("rb") as source:
            signature = source.read(4)
        require(
            signature[:2] == b"MZ" if os.name == "nt" else signature == b"\x7fELF",
            "fixture format does not match the native platform",
        )
        bound[binary] = {
            "path": str(target),
            "source_artifact": str(executable),
            "sha256": digest(target),
            "bytes": target.stat().st_size,
            "source_tree": evidence.tree(),
            "compiler_artifact": artifact,
        }
        if binary == "bwrap" and sys.platform.startswith("linux"):
            evidence.checked("current-bwrap-version", [str(target), "--version"])
        for spelling in {binary, binary.replace("-", "_")}:
            evidence.env["CARGO_BIN_EXE_" + spelling] = str(target)
    evidence.summary["bound_test_fixtures"] = bound
    evidence.save()


def native_junit_path(root, metadata):
    workspace = metadata.get("workspace_root")
    require(
        isinstance(workspace, str)
        and Path(workspace).is_absolute()
        and Path(workspace).resolve() == (Path(root) / "codex-rs").resolve(),
        "Cargo workspace differs from the private source",
    )
    workspace = Path(workspace).resolve()
    config = tomllib.loads(
        (workspace / ".config/nextest.toml").read_text(encoding="utf-8")
    )
    # nextest 0.9.111 resolves store.dir from the workspace, independently of
    # Cargo's build target directory, then appends the selected profile name.
    store = config.get("store", {}).get("dir", "target/nextest")
    require(isinstance(store, str) and store, "nextest store directory is absent")
    store = Path(store)
    require(
        not store.is_absolute() and ".." not in store.parts,
        "nextest store escapes the private workspace",
    )
    profile = config.get("profile", {}).get("local", {})
    relative = profile.get("junit", {}).get("path")
    require(
        isinstance(relative, str) and relative,
        "the original local profile has no JUnit path",
    )
    path = Path(relative)
    require(
        not path.is_absolute() and ".." not in path.parts,
        "JUnit path escapes its original profile directory",
    )
    return workspace / store / "local" / path


def native_test(evidence, label, packages, metadata, feature=False):
    cargo = evidence.root / "codex-rs"
    scope = [arg for package in packages for arg in ("-p", package)]
    feature_args = (
        [
            "--features",
            "qualification-cognitive-write",
            "-E",
            "test(=" + FEATURE_CASE + ")",
        ]
        if feature
        else []
    )
    listed = evidence.checked(
        label + "-list",
        [
            "cargo",
            "nextest",
            "list",
            "--cargo-profile",
            "ci-test",
            "--locked",
            *scope,
            *feature_args,
            "--message-format",
            "json",
        ],
        cwd=cargo,
    )
    inventory = inventory_cases(
        json.loads((evidence.out / listed["stdout"]).read_text(encoding="utf-8")),
        packages,
        feature,
    )
    write_json(evidence.out / (label + ".inventory.json"), inventory)
    if (
        not feature
        and evidence.identity["pr"] == 8585
        and sys.platform.startswith("linux")
    ):
        cohort = [
            row
            for row in inventory["cases"]
            if row["package"] in DRAFT_PACKAGES
            and not row["ignored"]
            and row["filter_match"]["status"] == "matches"
        ]
        require(
            len(cohort) == 819,
            "Linux draft Agentd/Automation inventory differs from the retained 810 plus 9 default cases",
        )
    junit = native_junit_path(evidence.root, metadata)
    if junit.exists():
        junit.unlink()
    command = evidence.run(
        label,
        [
            "just",
            "test",
            "--cargo-profile",
            "ci-test",
            "--locked",
            "--retries",
            "0",
            "--test-threads",
            "4",
            *scope,
            *feature_args,
        ],
        cwd=cargo,
    )
    receipt = {
        "exact_identity_pass": False,
        "expected": inventory["expected"],
        "expected_count": inventory["expected_count"],
        "original_ignored": inventory["ignored"],
        "command_exit": command["exit_code"],
    }
    try:
        require(junit.is_file(), "original nextest JUnit is missing")
        require(
            command["started_unix_ns"]
            <= junit.stat().st_mtime_ns
            <= command["finished_unix_ns"],
            "JUnit is stale or from another command",
        )
        preserved = evidence.out / (label + ".junit.xml")
        shutil.copyfile(junit, preserved)
        receipt.update(junit_receipt(preserved, inventory["expected"]))
    except (OSError, ValueError, ET.ParseError) as error:
        receipt["error"] = str(error)
    write_json(evidence.out / (label + ".receipt.json"), receipt)
    evidence.summary.setdefault("native", {})[label] = receipt
    evidence.save()
    require(
        command["exit_code"] == 0 and receipt["exact_identity_pass"],
        label + " failed or did not execute every original selected identity",
    )


def formatting_base(evidence, tested):
    # Only this private comparison tree is synthetic; source bytes are unchanged.
    # Empty comparison blobs let the original just fmt --base select every scoped
    # Rust file, including source already committed in the event HEAD.
    selected = []
    roots = tuple(packages_for(evidence.identity).values())
    python_paths = TOOL_PYTHON | (
        CALLER_PYTHON if evidence.identity["pr"] == 8585 else set()
    )
    for relative, mode, _ in evidence.entries(tested["tree"]):
        if (
            relative.endswith(".rs")
            and any(relative.startswith(root + "/") for root in roots)
        ) or relative in python_paths:
            require(
                mode in {"100644", "100755"}, "formatting input must not be a symlink"
            )
            selected.append((relative, mode))
    require(selected, "scoped formatting inventory is empty")
    index = evidence.out / "format-only.index"
    evidence.git("read-tree", tested["tree"], index=index)
    empty = evidence.git("hash-object", "-w", "--stdin", data=b"").decode().strip()
    update = b"".join(
        (mode + " " + empty + "\t" + relative + "\0").encode()
        for relative, mode in selected
    )
    evidence.git("update-index", "-z", "--index-info", index=index, data=update)
    tree = evidence.git("write-tree", index=index).decode().strip()
    commit = (
        evidence.git(
            "-c",
            "user.name=Hepta private qualification",
            "-c",
            "user.email=hepta-qualification@local.invalid",
            "commit-tree",
            tree,
            "-p",
            evidence.identity["head"],
            data=b"Private formatting comparison only; never a publication parent\n",
        )
        .decode()
        .strip()
    )
    require(
        evidence.tree() == tested["tree"], "formatting comparison changed actual source"
    )
    write_json(
        evidence.out / "format-scope.json",
        {
            "comparison_commit": commit,
            "comparison_tree": tree,
            "actual_source_tree": tested["tree"],
            "paths": [relative for relative, _ in selected],
            "synthetic_comparison_only": True,
            "refs_written": 0,
        },
    )
    return commit, {relative for relative, _ in selected}


def native(evidence, prepared):
    apply_prepared(evidence, prepared)
    metadata = metadata_locked(evidence)
    if evidence.identity["pr"] == 8585:
        bind_cli(evidence, metadata)
    tested = evidence.snapshot("tested")
    require(
        tested["tree"] == evidence.summary["snapshots"]["generated"]["tree"],
        "build or listing changed generated source",
    )
    native_test(evidence, "default-native", packages_for(evidence.identity), metadata)
    if evidence.identity["pr"] == 8585:
        if sys.platform.startswith("linux"):
            native_test(
                evidence,
                "original-agentd-feature",
                {"codex-hepta-agentd": DRAFT_PACKAGES["codex-hepta-agentd"]},
                metadata,
                feature=True,
            )
        else:
            source = (
                evidence.root
                / "codex-rs/hepta-agentd/src/production_protected_host_tests.rs"
            )
            original_guard = '#[cfg(target_os = "linux")]\n#[path = "notes_local_handoff_tests.rs"]\nmod local_handoff;'
            require(
                original_guard in source.read_text(encoding="utf-8"),
                "original feature-case platform guard changed; review its scope",
            )
            evidence.summary["original_agentd_feature_platform"] = {
                "status": "not_compiled_by_original_linux_cfg",
                "source": str(source.relative_to(evidence.root)),
                "sha256": digest(source),
                "windows_feature_pass_claimed": False,
            }
        bound = evidence.summary["bound_cli"]
        require(
            digest(bound["path"]) == bound["sha256"],
            "bound current CLI changed during native qualification",
        )
        for fixture in evidence.summary["bound_test_fixtures"].values():
            require(
                digest(fixture["path"]) == fixture["sha256"]
                and digest(fixture["source_artifact"]) == fixture["sha256"],
                "bound current test fixture changed during native qualification",
            )
    post_native = evidence.snapshot("post-native")
    require(
        post_native["tree"] == tested["tree"]
        and post_native["inputs_sha256"] == tested["inputs_sha256"],
        "source changed during native tests",
    )
    format_base, format_scope = formatting_base(evidence, tested)
    scope = [
        arg for package in packages_for(evidence.identity) for arg in ("-p", package)
    ]
    evidence.checked(
        "scoped-clippy-fix",
        ["just", "fix", "--profile", "ci-test", "--locked", "--allow-staged", *scope],
        cwd=evidence.root / "codex-rs",
        mutates=True,
    )
    require(
        evidence.changed_paths(tested["tree"], evidence.tree()) <= format_scope,
        "scoped fix changed files outside its reviewed source scope",
    )
    evidence.checked(
        "scoped-format", ["just", "fmt", "--base", format_base], mutates=True
    )
    require(
        evidence.changed_paths(tested["tree"], evidence.tree()) <= format_scope,
        "formatter changed files outside its explicit source inventory",
    )
    evidence.checked(
        "scoped-format-check", ["just", "fmt", "--base", format_base, "--check"]
    )
    final = evidence.snapshot("final")
    delta = evidence.changed_paths(tested["tree"], final["tree"])
    (evidence.out / "post-test.patch").write_bytes(
        evidence.git("diff", "--binary", tested["tree"], final["tree"], "--")
    )
    evidence.summary.update(
        native_tested_tree=tested["tree"],
        post_test_changed_paths=sorted(delta),
        post_test_patch_sha256=digest(evidence.out / "post-test.patch"),
        post_test_source_qualified=not delta,
    )
    evidence.save()
    require(
        not delta,
        "fix/fmt produced a source candidate after tests; review and rerun this new head before qualification",
    )


def caller_receipt(evidence, command):
    if command["exit_code"] != 0:
        return {
            "status": "not_produced_by_successful_verify",
            "command_exit": command["exit_code"],
        }
    proof = json.loads((evidence.out / command["stdout"]).read_text(encoding="utf-8"))
    require(
        proof.get("schema") == "hepta.caller-proof-receipt.v2"
        and proof.get("status") == "PASS_HEPTA_CALLER_CLOSED_SET"
        and proof.get("authorityGranted") is False,
        "verify did not emit its original successful receipt",
    )
    require(
        isinstance(proof.get("privilegedInventory"), list)
        and proof["privilegedInventory"],
        "verify receipt omitted the original privileged inventory",
    )
    require(
        isinstance(proof.get("boundaries"), list) and proof["boundaries"],
        "verify receipt omitted boundary results",
    )
    manifest = tomllib.loads(
        (evidence.root / "CALLERS.toml").read_text(encoding="utf-8")
    )
    roots = manifest.get("source_roots")
    require(
        isinstance(roots, list) and all(isinstance(root, str) for root in roots),
        "caller source roots are absent",
    )
    count = 0
    for relative in roots:
        source = (evidence.root / relative).resolve()
        require(
            source.is_relative_to(evidence.root),
            "caller source root escapes private source",
        )
        count += sum(1 for path in source.rglob("*.rs") if path.is_file())
    require(
        type(proof.get("rustFilesScanned")) is int
        and proof["rustFilesScanned"] == count
        and count > 0,
        "verify receipt source count differs from the complete declared source roots",
    )
    path = evidence.out / "caller-closed-set.receipt.json"
    write_json(path, proof)
    return {
        "status": "verified",
        "file": path.name,
        "sha256": digest(path),
        "rust_files_scanned": count,
        "privileged_inventory_rows": len(proof["privilegedInventory"]),
        "boundary_rows": len(proof["boundaries"]),
    }


def callers(evidence):
    require(
        evidence.identity["pr"] == 8585 and sys.platform.startswith("linux"),
        "the added caller lane is draft Linux only",
    )
    evidence.snapshot("generated")
    tested = evidence.snapshot("tested")
    deadline = time.monotonic() + 600
    results = []
    for label, arguments in CALLER_COMMANDS:
        results.append(
            evidence.run(label, [sys.executable, *arguments], deadline=deadline)
        )
    elapsed = time.monotonic() - (deadline - 600)
    evidence.summary["caller_gate"] = {
        "budget_seconds": 600,
        "elapsed_seconds": elapsed,
        "results": [
            {
                "label": row["label"],
                "exit_code": row["exit_code"],
                "timed_out": row.get("timed_out", False),
            }
            for row in results
        ],
        "b4_regressions_exit_code": results[2]["exit_code"],
    }
    evidence.summary["caller_gate"]["verify_receipt"] = caller_receipt(
        evidence, results[1]
    )
    evidence.save()
    after = evidence.snapshot("post-callers")
    require(
        tested["tree"] == after["tree"]
        and tested["inputs_sha256"] == after["inputs_sha256"],
        "caller gates changed their source",
    )
    require(
        all(row["exit_code"] == 0 for row in results) and elapsed <= 600,
        "original caller gates failed; no timeout or exclusion was relaxed",
    )


def source_archive(evidence):
    final = evidence.summary["snapshots"]["final"]
    tar = evidence.out / "final-source.tar"
    with tar.open("wb") as output:
        subprocess.run(
            ["git", "archive", "--format=tar", final["tree"]],
            cwd=evidence.root,
            env=evidence.env,
            stdout=output,
            check=True,
        )
    archive = evidence.out / "final-source.tar.gz"
    with (
        tar.open("rb") as source,
        archive.open("wb") as raw,
        gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as target,
    ):
        shutil.copyfileobj(source, target)
    tar.unlink()
    evidence.summary["full_source_archive"] = {
        "file": archive.name,
        "sha256": digest(archive),
        "bytes": archive.stat().st_size,
        "tree": final["tree"],
        "not_a_test_qualification": True,
    }
    evidence.save()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("prepare", "native", "callers"))
    parser.add_argument(
        "--checkout", type=Path, default=Path(os.environ.get("GITHUB_WORKSPACE", "."))
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--prepared", type=Path)
    args = parser.parse_args()
    evidence = None
    status = 1
    try:
        event = json.loads(
            Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8")
        )
        identity = event_identity(event, os.environ)
        evidence = Evidence(args.checkout, args.out, identity)
        evidence.summary["phase"] = args.phase
        if args.phase == "prepare":
            prepare(evidence)
        elif args.phase == "native":
            require(
                args.prepared is not None,
                "native qualification needs this run's generated locks",
            )
            native(evidence, args.prepared)
        else:
            callers(evidence)
        evidence.summary["status"] = "passed"
        status = 0
    except Exception as error:
        if evidence is not None:
            evidence.summary.update(
                status="failed", error_type=type(error).__name__, error=str(error)
            )
            evidence.save()
        traceback.print_exc()
    finally:
        if evidence is not None:
            try:
                evidence.finish()
                if sys.platform.startswith("linux") and args.phase in {
                    "native",
                    "callers",
                }:
                    source_archive(evidence)
            except Exception as error:
                evidence.summary.update(status="failed", finalization_error=str(error))
                evidence.save()
                traceback.print_exc()
                status = 1
    return status


if __name__ == "__main__":
    raise SystemExit(main())

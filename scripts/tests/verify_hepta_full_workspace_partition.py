#!/usr/bin/env python3
"""Run the real just/nextest path on a tiny dependency-free workspace."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "hepta_ci_dependencies", ROOT / "scripts/hepta_ci_dependencies.py"
)
CI = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = CI
SPEC.loader.exec_module(CI)


def need(condition, message):
    if not condition:
        raise AssertionError(message)


def invoke(command, cwd, environment):
    result = subprocess.run(
        command,
        cwd=cwd,
        env=environment,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=60,
    )
    return result.returncode, result.stdout


def main():
    need(
        all(shutil.which(name) for name in ("cargo", "cargo-nextest", "just")),
        "Cargo, pinned nextest, and just must be installed; never skip this check",
    )
    copied = (
        "justfile",
        "scripts/run-nextest.py",
        "scripts/just-shell.py",
        "codex-rs/rust-toolchain.toml",
    )
    with tempfile.TemporaryDirectory(prefix="hepta-full-partition-") as directory:
        root = Path(directory)
        for name in copied:
            destination = root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, destination)
        workspace = root / "codex-rs"
        (workspace / ".config").mkdir()
        (workspace / ".config/nextest.toml").write_text(
            '[profile.local]\ninherits="default"\n'
        )
        environment = dict(os.environ)
        environment["CARGO_TARGET_DIR"] = str(root / "target")
        environment["CARGO_NET_OFFLINE"] = "true"
        status, version = invoke(
            ["cargo", "nextest", "--version"], workspace, environment
        )
        need(
            status == 0 and version.split()[1] == "0.9.103",
            "native partition validation must use nextest 0.9.103: " + version,
        )
        members = ["shared", "owner-a", "owner-b"]
        (workspace / "Cargo.toml").write_text(
            '[workspace]\nresolver="2"\nmembers=' + json.dumps(members) + "\n"
        )
        expected = set()
        for name in members:
            crate = workspace / name
            (crate / "src").mkdir(parents=True)
            manifest = f'[package]\nname="{name}"\nversion="0.1.0"\nedition="2024"\n'
            if name == "shared":
                manifest += "[features]\nleft=[]\nright=[]\n"
            else:
                feature = "left" if name == "owner-a" else "right"
                manifest += (
                    '[dependencies]\nshared={path="../shared",features=["'
                    + feature
                    + '"]}\n'
                )
            (crate / "Cargo.toml").write_text(manifest)
            prefix = (
                "#[cfg(test)] fn record(name: &str) {\n"
                ' let root = std::env::var("HEPTA_PARTITION_MARKERS").unwrap();\n'
                " let path = std::path::Path::new(&root).join(name);\n"
                " std::fs::OpenOptions::new().write(true).create_new(true).open(path).unwrap();\n"
                "}\n"
            )
            cases = []
            for index in range(1 if name == "shared" else 16):
                marker = f"{name}-{index:02d}"
                expected.add(marker)
                check = (
                    'assert!(cfg!(feature="left") && cfg!(feature="right"));'
                    if name == "shared"
                    else ""
                )
                cases.append(
                    f'#[test] fn case_{index:02d}() {{ {check} record("{marker}"); }}\n'
                )
            cases.append(
                "#[test] #[ignore] fn original_ignored() {\n"
                ' panic!("must remain ignored");\n}\n'
            )
            (crate / "src/lib.rs").write_text(prefix + "".join(cases))
        status, output = invoke(
            ["cargo", "generate-lockfile", "--offline"], workspace, environment
        )
        need(status == 0, output)
        selected = {"packages": sorted(members), "full_workspace": True}
        observed, commands = [], []
        for index, count in [(0, 1)] + [(i, 4) for i in range(4)]:
            shard = CI.execution_shard(selected, index, count)
            command = CI.execution_command({**selected, **shard}, "test")
            commands.append(command)
            markers = root / f"markers-{count}-{index}"
            markers.mkdir()
            env = {**environment, "HEPTA_PARTITION_MARKERS": str(markers)}
            status, output = invoke(command, root, env)
            need(status == 0, output)
            observed.append({p.name for p in markers.iterdir()})
        need(
            observed[0] == expected,
            "unpartitioned run did not execute the complete fixture",
        )
        union = set()
        for bucket in observed[1:]:
            need(not union.intersection(bucket), "partitioned runs overlapped")
            union.update(bucket)
        need(union == observed[0], "partition union differs from the actual full run")

        # A deliberately tiny full workspace has three empty hashed buckets.
        # Keep nextest's original failure policy; no warn/pass or exit-code rewrite.
        for name in members:
            (workspace / name / "src/lib.rs").write_text(
                "#[test] fn single_case() {}\n" if name == "shared" else ""
            )
        tiny_statuses = []
        for index in range(4):
            command = CI.execution_command(
                {**selected, **CI.execution_shard(selected, index, 4)}, "test"
            )
            status, output = invoke(command, root, environment)
            tiny_statuses.append(status)
            if status != 0:
                need("no tests to run" in output, output)
        need(
            sum(code == 0 for code in tiny_statuses) == 1,
            "single-test workspace must occupy exactly one hash bucket",
        )
        print(
            json.dumps(
                {
                    "status": "passed",
                    "nextest_version": version.strip(),
                    "unpartitioned_tests": len(observed[0]),
                    "partition_counts": [len(bucket) for bucket in observed[1:]],
                    "union_exact": True,
                    "pairwise_disjoint": True,
                    "workspace_features_unified": True,
                    "original_ignored_preserved": True,
                    "tiny_partition_exit_codes": tiny_statuses,
                    "empty_hash_buckets_remain_failures": True,
                    "commands": commands,
                    "source_sha256": {
                        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                        for name in (
                            *copied,
                            "scripts/hepta_ci_dependencies.py",
                            str(Path(__file__).relative_to(ROOT)),
                        )
                    },
                },
                sort_keys=True,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

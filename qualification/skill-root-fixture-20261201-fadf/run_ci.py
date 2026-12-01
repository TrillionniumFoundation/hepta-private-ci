"""Qualify the original skill-root package after isolating its marker fixture."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import traceback

BASE = "32b0695a0b5b41562eac4a2c3033d7758104d896"
CASES = (
    "host_roots::tests::repo_ancestry_without_project_marker_does_not_walk_parents",
    "host_roots::tests::repo_ancestry_stops_at_project_root_and_preserves_root_to_cwd_order",
)


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def main(output):
    root = Path(__file__).resolve().parents[2]
    output = output.resolve()
    if output.is_relative_to(root):
        raise ValueError("evidence must be outside source")
    output.mkdir(parents=True, exist_ok=False)
    records = []
    started = time.perf_counter()
    status, failure = "incomplete", None

    def git(*argv):
        return subprocess.check_output(["git", "--no-replace-objects", *argv], cwd=root)

    def snapshot(name):
        files = {}
        for name_in_tree in filter(None, git("ls-files", "-z").decode().split("\0")):
            path = root / name_in_tree
            raw = os.fsencode(os.readlink(path)) if path.is_symlink() else path.read_bytes()
            files[name_in_tree] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        save(output / (name + ".json"), files)
        return files

    def command(name, argv):
        tick = time.perf_counter()
        path = output / (name + ".log")
        with path.open("xb") as stream:
            result = subprocess.run(argv, cwd=root, stdout=stream, stderr=subprocess.STDOUT)
        record = dict(name=name, argv=argv, exit_code=result.returncode,
                      wall_seconds=time.perf_counter() - tick)
        records.append(record)
        save(output / (name + ".json"), record)
        text = path.read_text(errors="replace")
        print(json.dumps(record), flush=True)
        print(text[-16000:], flush=True)
        if result.returncode:
            raise RuntimeError("original command failed: " + name)
        return text

    try:
        head = git("rev-parse", "HEAD").decode().strip()
        if head != os.environ["EXPECTED_SOURCE"] or git("status", "--porcelain"):
            raise ValueError("expected exact clean source")
        git("merge-base", "--is-ancestor", BASE, head)
        before = snapshot("SOURCE_BEFORE")
        save(output / "SOURCE.json", dict(
            commit=head, tree=git("rev-parse", "HEAD^{tree}").decode().strip(),
            original_failure=dict(run=46596844501, job=142469040620,
                                  source=BASE, passed=4919, failed=1, skipped=23),
            production_changed=False, qualification_retries=0,
            scientific_final_or_training_executions=0,
        ))
        paths = [
            "AGENTS.md", ".codespellignore", "justfile", "scripts/just-shell.py",
            "scripts/run-nextest.py", "scripts/format.py", "codex-rs/Cargo.toml",
            "codex-rs/Cargo.lock", "codex-rs/.cargo/config.toml",
            "codex-rs/.config/nextest.toml", "codex-rs/rust-toolchain.toml",
            "codex-rs/ext/skills/Cargo.toml",
            "codex-rs/ext/skills/src/host_roots.rs",
            "codex-rs/ext/skills/src/host_roots_tests.rs",
            "codex-rs/config/src/project_root_markers.rs",
            "qualification/dense-kernel-router-20261201/PROTOCOL.json",
            "qualification/skill-root-fixture-20261201-fadf/run_ci.py",
            ".github/workflows/hepta-skill-root-fixture.yml",
        ]
        for path in paths:
            target = output / "SOURCE_FILES" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((root / path).read_bytes())
        command("rust-version", ["rustc", "--version", "--verbose"])
        command("nextest-version", ["cargo", "nextest", "--version"])
        command("just-version", ["just", "--version"])
        # Local execution was unavailable at publication; this original formatter
        # gate must run before any native test and is not presumed successful.
        command("preflight-format", ["just", "fmt", "--check", "--base", BASE])
        tests = command("original-full-package", [
            "just", "test", "--locked", "-p", "codex-skills-extension",
            "--retries", "0", "--test-threads", "2", "--status-level", "pass",
        ])
        for case in CASES:
            if not re.search(r"\bPASS\b[^\n]* " + re.escape(case) + r"\s*$",
                             tests, re.MULTILINE):
                raise RuntimeError("required original root case did not report PASS: " + case)
        if snapshot("SOURCE_AFTER_TESTS") != before:
            raise RuntimeError("tests changed tracked source")
        command("fix", ["just", "fix", "-p", "codex-skills-extension"])
        command("fmt", ["just", "fmt", "--base", BASE])
        # No tests follow final fix/format.
        after = snapshot("SOURCE_AFTER_FIX_FMT")
        command("diff-check", ["git", "diff", "--check"])
        if after != before or git("status", "--porcelain"):
            raise RuntimeError("final tools changed source; preserve for a new epoch")
        status = "passed"
    except BaseException:
        failure = traceback.format_exc()
        raise
    finally:
        (output / "FINAL_SOURCE_DIFF.patch").write_bytes(git("diff", "--binary", "HEAD"))
        (output / "FINAL_SOURCE_STATUS.txt").write_bytes(git("status", "--porcelain"))
        save(output / "RESULT.json", dict(
            status=status, error=failure, commands=records,
            wall_seconds=time.perf_counter() - started,
            cpu_seconds=None, cpu_scope="not measured by this qualifier",
            tests_after_fix_fmt=False, learning_or_reward_claim=False,
        ))
        save(output / "MANIFEST.json", {
            path.relative_to(output).as_posix(): dict(bytes=path.stat().st_size,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            for path in sorted(output.rglob("*")) if path.is_file()
        })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args().output)

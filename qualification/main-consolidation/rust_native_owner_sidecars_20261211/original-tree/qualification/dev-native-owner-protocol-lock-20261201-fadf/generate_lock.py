"""Generate the real Bazel lock for the exact production JSON dependency correction."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def run(output):
    repo = Path(__file__).resolve().parents[2]
    output = output.resolve()
    if output.is_relative_to(repo):
        raise ValueError("lock evidence must be outside the source checkout")
    output.mkdir(parents=True, exist_ok=False)
    logs = output / "logs"
    logs.mkdir()
    commands = []
    started = time.perf_counter()
    status = "incomplete"
    original_error = None

    def command(name, argv):
        save(logs / (name + ".intent.json"), dict(
            name=name, argv=argv, cwd=str(repo),
            execution_state="intent saved; completion unknown until result",
        ))
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        tick = time.perf_counter()
        with (logs / (name + ".log")).open("xb") as stream:
            result = subprocess.run(argv, cwd=repo, stdout=stream, stderr=subprocess.STDOUT)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record = dict(name=name, argv=argv, exit_code=result.returncode,
                      wall_seconds=time.perf_counter() - tick,
                      child_cpu_seconds=after.ru_utime + after.ru_stime
                      - before.ru_utime - before.ru_stime)
        commands.append(record)
        save(logs / (name + ".json"), record)
        print(json.dumps(record), flush=True)
        print((logs / (name + ".log")).read_text(errors="replace")[-16000:], flush=True)
        if result.returncode:
            raise RuntimeError("command failed: " + name)

    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        if head != os.environ["EXPECTED_SOURCE"]:
            raise ValueError("source head differs from requested exact PR head")
        if subprocess.check_output(["git", "status", "--porcelain"], cwd=repo):
            raise ValueError("initial source checkout is not clean")
        product = "66f5a6f035308c2538fd99fe583629ce8c97aaba"
        subprocess.check_call(["git", "merge-base", "--is-ancestor", product, head], cwd=repo)
        if subprocess.check_output([
            "git", "diff", product, head, "--", "codex-rs", "defs.bzl",
            "MODULE.bazel", "MODULE.bazel.lock", "justfile",
        ], cwd=repo):
            raise ValueError("lock preparation changed the frozen product")
        paths = subprocess.check_output([
            "git", "ls-files", "-z", "AGENTS.md", ".bazelrc", ".bazelversion",
            "MODULE.bazel", "MODULE.bazel.lock", "defs.bzl", "justfile",
            "codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "codex-rs/**/Cargo.toml",
            "codex-rs/hepta-agentd/BUILD.bazel", "codex-rs/rust-toolchain.toml",
            "codex-rs/hepta-agent-protocol/BUILD.bazel",
            "codex-rs/hepta-agent-protocol/src/lib.rs",
            "codex-rs/rustfmt.toml", "codex-rs/.cargo/config.toml", "tools/buildifier",
            "codex-rs/hepta-infer-worker-host/BUILD.bazel",
            "codex-rs/hepta-infer-worker-host/src/final_use_issuer_test_support.rs",
            "codex-rs/hepta-agentd/tests/native_worker_dev_owner.rs",
            "qualification/dev-native-owner-protocol-lock-20261201-fadf/generate_lock.py",
            ".github/workflows/hepta-dev-native-owner-protocol-lock.yml",
            "qualification/dev-native-owner-protocol-lock-20261201-fadf/README.md",
            "codex-rs/hepta-agentd/src/dev_memory_owner*.rs",
            "codex-rs/hepta-agentd/src/bin/hepta-dev-memory-owner.rs",
            "codex-rs/hepta-agentd/src/lib.rs",
            "codex-rs/hepta-agentd/tests/dev_memory_current_owner.rs",
            "codex-rs/hepta-agentd/tests/kernel_evidence_product.rs",
            "scripts/format.py", "scripts/just-shell.py",
            "scripts/check-module-bazel-lock.sh",
            ".github/actions/setup-bazel-ci/action.yml",
            ".github/actions/setup-ci/action.yml",
        ], cwd=repo).decode().split("\0")
        files = {}
        for path in filter(None, paths):
            raw = (repo / path).read_bytes()
            target = output / "SOURCE_BEFORE" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            files[path] = dict(bytes=len(raw), sha256=digest(raw))
        save(output / "SOURCE.json", dict(
            commit=head, product=product,
            tree=subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"],
                                         cwd=repo, text=True).strip(),
            files=files, platform=platform.platform(), python=sys.version,
            purpose="Generate the unchanged repository dependency command's exact lock for serde_json moving from dev-only to production. "
                    "This job performs no native package tests or model evaluation.",
        ))
        command("just-version", ["just", "--version"])
        command("bazel-version", ["bazel", "--version"])
        command("source-fmt", ["just", "fmt", "--check", "--base",
                               "5cb7302ff404aa8df0421d9109ffd6f11b8b4f64"])
        command("bazel-lock-update", ["just", "bazel-lock-update"])
        command("bazel-lock-check", ["just", "bazel-lock-check"])
        command("protocol-library-query", [
            "bazel", "query", "//codex-rs/hepta-agent-protocol:hepta-agent-protocol",
            "--output=label",
        ])
        command("composed-test-query", [
            "bazel", "query",
            "//codex-rs/hepta-agentd:hepta-agentd-native_worker_dev_owner-test",
            "--output=label",
        ])
        command("worker-binary-query", [
            "bazel", "query", "//codex-rs/hepta-infer-worker-host:hepta-infer-worker",
            "--output=label",
        ])
        command("diff-check", ["git", "diff", "--check"])
        changed = subprocess.check_output(["git", "diff", "--name-only", "HEAD"],
                                          cwd=repo, text=True).splitlines()
        untracked = subprocess.check_output(
            ["git", "ls-files", "--others", "--exclude-standard"], cwd=repo, text=True)
        if set(changed) - {"MODULE.bazel.lock"} or untracked:
            raise ValueError("lock preparation changed source outside MODULE.bazel.lock")
        status = "completed"
    except BaseException:
        original_error = traceback.format_exc()
        raise
    finally:
        errors = []

        def attempt(name, operation):
            try:
                operation()
            except Exception as error:
                errors.append(dict(stage=name, type=type(error).__name__, message=str(error)))
                print("PRESERVATION_ERROR " + json.dumps(errors[-1]), file=sys.stderr)

        for name, operation in [
            ("generated-lock", lambda: (output / "MODULE.bazel.lock").write_bytes(
                (repo / "MODULE.bazel.lock").read_bytes())),
            ("source-diff", lambda: (output / "SOURCE_DIFF.patch").write_bytes(
                subprocess.check_output(["git", "diff", "--binary", "HEAD"], cwd=repo))),
            ("source-status", lambda: (output / "SOURCE_STATUS.txt").write_bytes(
                subprocess.check_output(["git", "status", "--porcelain"], cwd=repo))),
        ]:
            attempt(name, operation)
        attempt("execution", lambda: save(output / "EXECUTION.json", dict(
            status="incomplete" if errors else status,
            commands=commands, complete_wall_seconds=time.perf_counter() - started,
            original_error=original_error, preservation_errors=errors,
            native_tests_run=False, model_evaluation_run=False,
            cost_scope="Child command CPU and wrapper wall only; checkout and tool setup excluded.",
        )))
        attempt("manifest", lambda: save(output / "MANIFEST.json", {
            str(path.relative_to(output)): dict(bytes=path.stat().st_size,
                                               sha256=digest(path.read_bytes()))
            for path in sorted(output.rglob("*")) if path.is_file()
        }))
        if errors and original_error is None:
            raise RuntimeError("lock evidence preservation failed: " + json.dumps(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)

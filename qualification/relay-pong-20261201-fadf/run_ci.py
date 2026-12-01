"""Qualify the real-socket relay fixture through the complete original package."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import time
import traceback

BASE = "430017087f2d51e029365e38ae8c4de680f0b46b"
CASE = "noise_relay::harness::tests::pong_keeps_harness_alive_until_peer_stops_responding"


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def run(output):
    root = Path(__file__).resolve().parents[2]
    output = output.resolve()
    if output.is_relative_to(root):
        raise ValueError("evidence must be outside the source checkout")
    output.mkdir(parents=True, exist_ok=False)
    records = []
    started = time.perf_counter()
    status = "incomplete"
    failure = None

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root)

    def snapshot(name):
        files = {}
        for path in filter(None, git("ls-files", "-z").decode().split("\0")):
            full = root / path
            raw = os.fsencode(os.readlink(full)) if full.is_symlink() else full.read_bytes()
            files[path] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        save(output / (name + ".json"), files)
        (output / (name + ".status")).write_bytes(git("status", "--porcelain"))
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
        print(text[-12000:], flush=True)
        if result.returncode:
            raise RuntimeError("original command failed: " + name)
        return text

    try:
        head = git("rev-parse", "HEAD").decode().strip()
        if head != os.environ["EXPECTED_SOURCE"] or git("status", "--porcelain"):
            raise ValueError("expected exact clean source head")
        git("merge-base", "--is-ancestor", BASE, head)
        if platform.system() != "Darwin":
            raise ValueError("this qualification declares the two macOS architectures")
        save(output / "SOURCE.json", dict(
            commit=head, tree=git("rev-parse", "HEAD^{tree}").decode().strip(),
            original_failure=dict(run=46585118120, job=142429152203,
                                  source="074ded102e56e8ffcf392756a1620528fc26c8d8"),
            platform=platform.platform(), machine=platform.machine(),
            production_policy_changed=False, qualification_retries=0,
            temporary_environment="unchanged original common CI setup",
            prior_fixture_epochs=[
                dict(source="801e66ce9ff484a4c3f2a656500471b96731b2ff",
                     run=46600152608, intel_passed=503, intel_failed=3),
                dict(source="06ea41c63e12037e5749622fab4f001027dd05b8",
                     run=46604757903, intel_passed=485, intel_failed=21),
            ],
            original_ping_interval_ms=25, original_pong_deadline_ms=100,
            original_message_deadline_seconds=1, required_pong_replies=6,
        ))
        before = snapshot("SOURCE_BEFORE")
        paths = [
            "AGENTS.md", "justfile", "scripts/just-shell.py", "scripts/run-nextest.py",
            "scripts/format.py", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
            "codex-rs/.cargo/config.toml", "codex-rs/.config/nextest.toml",
            "codex-rs/rust-toolchain.toml", "codex-rs/exec-server/Cargo.toml",
            "codex-rs/exec-server/src/noise_relay/harness_tests.rs",
            "codex-rs/exec-server/src/noise_relay/harness.rs",
            "codex-rs/exec-server/src/connection.rs",
            "codex-rs/exec-server/src/client_transport.rs",
            "codex-rs/exec-server/src/websocket_pong_watchdog.rs",
            "codex-rs/websocket-client/src/dialer.rs",
            "qualification/relay-pong-20261201-fadf/run_ci.py",
            ".github/workflows/hepta-relay-pong-qualification.yml",
            "codex-rs/exec-server/src/local_file_system_authorized_read_tests.rs",
        ]
        for path in paths:
            target = output / "SOURCE_FILES" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((root / path).read_bytes())
        command("rust-version", ["rustc", "--version", "--verbose"])
        command("nextest-version", ["cargo", "nextest", "--version"])
        command("just-version", ["just", "--version"])
        command("preflight-format", ["just", "fmt", "--check", "--base", BASE])
        tests = command("original-full-package", [
            "just", "test", "-p", "codex-exec-server", "--retries", "0",
            "--test-threads", "2", "--status-level", "pass",
        ])
        if not re.search(r"\bPASS\b[^\n]* " + re.escape(CASE) + r"\s*$", tests, re.MULTILINE):
            raise RuntimeError("the original real-socket Pong case did not report PASS")
        for case in (
            "stable_handle_bounded_read_never_returns_oversize_prefix",
            "stable_handle_read_authorizes_resolved_symlink_target",
            "stable_handle_read_keeps_authorized_handle_after_later_hardlink",
            "stable_handle_read_applies_deny_glob_to_resolved_target",
            "stable_handle_read_rejects_hardlink_provenance_ambiguity",
        ):
            if not re.search(r"\bPASS\b[^\n]*::" + re.escape(case) + r"\s*$",
                             tests, re.MULTILINE):
                raise RuntimeError("original stable-handle control did not PASS: " + case)
        if snapshot("SOURCE_AFTER_TESTS") != before:
            raise RuntimeError("tests changed source bytes")
        command("fix", ["just", "fix", "-p", "codex-exec-server"])
        command("fmt", ["just", "fmt", "--base", BASE])
        # Only read-only source inspection follows the final fix/format phase.
        after = snapshot("SOURCE_AFTER_FIX_FMT")
        command("diff-check", ["git", "diff", "--check"])
        if after != before or git("status", "--porcelain"):
            raise RuntimeError("fix/fmt changed source; a new source epoch is required")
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
            wall_scope="wrapper and waited commands; excludes setup/upload",
            cpu_seconds=None, cpu_scope="not measured by this qualifier",
            tests_after_fix_fmt=False, model_calls=0, learning_or_reward_claim=False,
        ))
        save(output / "MANIFEST.json", {
            path.relative_to(output).as_posix(): dict(bytes=path.stat().st_size,
                                                    sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            for path in sorted(output.rglob("*")) if path.is_file()
        })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)

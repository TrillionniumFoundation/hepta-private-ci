"""Observe the complete Memory package with the fixture's validated host profile."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import resource
import subprocess
import time
import traceback


BASE = "074ded102e56e8ffcf392756a1620528fc26c8d8"
FIXTURE = "codex-rs/hepta-memory/src/cognitive_runtime_tests.rs"
CASE = "cognitive_runtime_tests::product_v2_reports_peer_truncation_before_aggregation"
TMP_SOURCE = "ab037520e7eec04f6fbb6e457dcd866f832194a4"
TMP_PINS = {
    "short_tmp.py": "4433971929bad54a6961bc064fc8914d21e2e3a12ee8d0242bc8b333c5307845",
    "test_short_tmp.py": "fc1a9c7b8d36bb708cde15378d64c6944bb76a6aefae7028c8110415b45908a3",
}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def run(output, tmp_helper, controls_log):
    root = Path(__file__).resolve().parents[2]
    output = output.resolve()
    require(not output.is_relative_to(root), "evidence must be outside source")
    output.mkdir(parents=True, exist_ok=False)
    records, failure = [], None
    temporary = None
    started, status = time.perf_counter(), "incomplete"

    def git(*argv):
        return subprocess.check_output(["git", "--no-replace-objects", *argv], cwd=root)

    def snapshot():
        paths = git("ls-files", "-z", "AGENTS.md", "justfile", "scripts/format.py",
                    "scripts/just-shell.py", "scripts/run-nextest.py", "codex-rs/Cargo.toml",
                    "codex-rs/Cargo.lock", "codex-rs/rust-toolchain.toml",
                    "codex-rs/.config/nextest.toml", "codex-rs/hepta-memory",
                    "qualification/memory-fanout-profile-20261201-fadf",
                    ".github/workflows/hepta-memory-fanout-profile-qualification.yml")
        return {path: hashlib.sha256((root / path).read_bytes()).hexdigest()
                for path in filter(None, paths.decode().split("\0"))}

    def command(name, argv):
        tick = time.perf_counter()
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        with (output / (name + ".log")).open("xb") as stream:
            result = subprocess.run(argv, cwd=root / "codex-rs", stdout=stream,
                                    stderr=subprocess.STDOUT, check=False)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        row = dict(name=name, argv=argv, exit_code=result.returncode,
                   wall_seconds=time.perf_counter() - tick,
                   child_cpu_seconds=after.ru_utime + after.ru_stime
                   - before.ru_utime - before.ru_stime)
        records.append(row)
        save(output / (name + ".json"), row)
        text = (output / (name + ".log")).read_text(errors="replace")
        print(json.dumps(row), flush=True)
        print(text[-16000:], flush=True)
        return result.returncode, text

    try:
        head = git("rev-parse", "HEAD").decode().strip()
        require(head == os.environ["EXPECTED_SOURCE"], "unexpected source head")
        require(not git("status", "--porcelain"), "initial source is dirty")
        require(subprocess.run(["git", "merge-base", "--is-ancestor", BASE, "HEAD"],
                               cwd=root, check=False).returncode == 0, "missing exact parent")
        changed_rust = git("diff", "--name-only", BASE, "HEAD", "--", "codex-rs")
        require(changed_rust.decode().splitlines() == [FIXTURE],
                "this qualification may change only the original fixture module")
        tmp_helper = tmp_helper.resolve()
        helper_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tmp_helper.parent.parents[1]).decode().strip()
        require(helper_head == TMP_SOURCE, "temporary helper source")
        for name, expected in TMP_PINS.items():
            raw = (tmp_helper.parent / name).read_bytes()
            require(hashlib.sha256(raw).hexdigest() == expected, "temporary helper bytes")
            (output / name).write_bytes(raw)
        controls = controls_log.read_bytes()
        require(b"Ran 8 tests" in controls and controls.rstrip().endswith(b"OK"), "temporary-root controls")
        (output / "TEMP_CONTROLS.log").write_bytes(controls)
        spec = importlib.util.spec_from_file_location("owned_memory_tmp", tmp_helper)
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        before = snapshot()
        save(output / "SOURCE.json", dict(
            commit=head, tree=git("rev-parse", "HEAD^{tree}").decode().strip(),
            parent=BASE, files=before, platform=platform.platform(), machine=platform.machine(),
            original_failure=dict(run=46585118120, job=142429152203, source=BASE,
                                  test=CASE, requested_peers=16, completed_peers=4,
                                  full_crate_passed=284, full_crate_failed=1,
                                  full_crate_ignored=7),
            original_failure_scope="The old panic did not retain full failure coverage; "
                                   "the remaining 12 peers are not classified as deadline or I/O.",
            fixture_budget_seconds=20, production_default_budget_seconds=2,
            production_budget_ceiling_seconds=30, production_budget_clamp_changed=False,
            test_threads=2, retries=0, test_filters=False,
            temporary_helper=TMP_SOURCE, temporary_scope="Explicit private canonical TMP fixture; not default long-path production behavior.",
        ))
        for path in [FIXTURE, "codex-rs/hepta-memory/src/cognitive_runtime.rs",
                     "codex-rs/hepta-memory/Cargo.toml", "codex-rs/.config/nextest.toml",
                     "AGENTS.md", "justfile", "scripts/run-nextest.py",
                     "qualification/memory-fanout-profile-20261201-fadf/run_ci.py",
                     ".github/workflows/hepta-memory-fanout-profile-qualification.yml"]:
            target = output / "SOURCE_FILES" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((root / path).read_bytes())
        for name, argv in [("rust-version", ["rustc", "--version", "--verbose"]),
                           ("nextest-version", ["cargo", "nextest", "--version"]),
                           ("just-version", ["just", "--version"]),
                           ("preflight-format", ["just", "fmt", "--check", "--base", BASE])]:
            require(command(name, argv)[0] == 0, name + " failed")
        temporary = helper.OwnedTempRoot()
        with temporary:
            code, log = command("original-complete-memory-package", [
                "just", "test", "--locked", "-p", "codex-hepta-memory", "--retries", "0",
                "--test-threads", "2", "--status-level", "pass",
            ])
            clean = re.sub(r"\x1b\[[0-9;]*m", "", log)
            summaries = re.findall(r"(?m)^\s*Summary\s+\[[^\]]+\]\s+(\d+)\s+tests?\s+run:\s*(.+)$", clean)
            required_passes = re.findall(r"(?m)^\s*PASS\b[^\n]*\b" + re.escape(CASE) + r"\s*$", clean)
            save(output / "TEST_REPORT.json", dict(command_exit_code=code, summaries=summaries,
                                                    required_case=CASE, required_passes=len(required_passes)))
            require(code == 0, "complete original Memory package failed")
            require(len(summaries) == 1 and len(required_passes) == 1,
                    "expected one full summary and one actual fanout fixture PASS")
            counts = {key: int(value) for value, key in re.findall(
                r"(\d+)\s+(passed|failed|skipped)\b", summaries[0][1])}
            require("passed" in counts and "skipped" in counts and counts.get("failed", 0) == 0
                    and int(summaries[0][0]) == counts["passed"], "incomplete original outcomes")
            require(counts["passed"] == 285 and counts["skipped"] == 7, "original full-package denominator changed")
            require(snapshot() == before, "tests changed tracked source bytes")
            for name, argv in [("scoped-fix", ["just", "fix", "-p", "codex-hepta-memory"]),
                               ("final-format", ["just", "fmt", "--base", BASE]),
                               ("diff-check", ["git", "diff", "--check"])]:
                require(command(name, argv)[0] == 0, name + " failed")
            after = snapshot()
            save(output / "SOURCE_AFTER.json", after)
            require(after == before and not git("status", "--porcelain"),
                    "post-tool source changed; preserve for a new source epoch")
        require(temporary.cleaned and not temporary.path.exists() and temporary.cleanup_error is None,
                "owned temporary root did not clean")
        save(output / "QUALIFICATION.json", dict(status="passed", counts=counts,
            required_case=CASE, test_filters=False, retries=0, tests_after_fix_fmt=False,
            production_policy_changed=False, authority="DENY_ALL", learning_or_reward=False))
        status = "passed"
    except BaseException:
        failure = traceback.format_exc()
        raise
    finally:
        if temporary is not None:
            save(output / "TEMP_ROOT.json", dict(cleaned=temporary.cleaned, root_exists=temporary.path.exists(),
                cleanup_error=temporary.cleanup_error, created=temporary.created, parent=temporary.parent))
        (output / "FINAL_SOURCE_DIFF.patch").write_bytes(git("diff", "--binary", "HEAD"))
        (output / "FINAL_SOURCE_STATUS.txt").write_bytes(git("status", "--porcelain"))
        save(output / "EXECUTION.json", dict(status=status, failure=failure, commands=records,
            wrapper_wall_seconds=time.perf_counter() - started, tests_after_fix_fmt=False,
            cost_scope="Waited child CPU and wrapper wall; excludes checkout/tool setup. "
                       "Not a complete execution-cost or useful-learning claim."))
        save(output / "MANIFEST.json", {
            path.relative_to(output).as_posix(): dict(bytes=path.stat().st_size,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            for path in sorted(output.rglob("*")) if path.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tmp-helper", type=Path, required=True)
    parser.add_argument("--controls-log", type=Path, required=True)
    args = parser.parse_args()
    run(args.output, args.tmp_helper, args.controls_log)

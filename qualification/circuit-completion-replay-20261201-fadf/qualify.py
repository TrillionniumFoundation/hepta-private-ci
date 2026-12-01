#!/usr/bin/env python3
"""Full-checkout Circuit replay qualification. Never treats build errors as red."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback
import xml.etree.ElementTree as ET

BASE = "a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4"
BASE_BLOB = "cae12b6e0b555eaf27d17e428bcdbd2a3cc58bd3"
SOURCE_BLOB = "c519558a37ebf595cd0a537de3441f6a58de18a8"
TEST_BLOB = "136dedd7a6a898cb6e1b4b0d209f3eb65d99a1f9"
NEXTEST_CONFIG_BLOB = "5f9d26add0f2f7fafe4254c794b46d841e43ec7a"
SOURCE = Path("codex-rs/hepta-automation/src/circuit_v2.rs")
TESTS = Path("codex-rs/hepta-automation/tests/circuit_v2.rs")
FAILURES = {
    "circuit_v2_terminal_completion_replays_after_reopen_without_mutation",
    "circuit_v2_persists_choice_before_effect_and_recovers_mid_run",
}
PASS = "circuit_v2_expired_authority_cannot_record_a_new_completion"
TEST_NAMES = FAILURES | {PASS}
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def require(value, message):
    if not value:
        raise RuntimeError(message)


def git(root, *args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args], cwd=root, stderr=subprocess.STDOUT
    )


def hashes(data):
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    return {
        "git_blob_sha1": hashlib.sha1(header + data).hexdigest(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
    }


def atomic_write(path, data, mode):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temporary.write(data)
        temporary.flush()
        os.fsync(temporary.fileno())
        name = Path(temporary.name)
    try:
        name.chmod(mode)
        os.replace(name, path)
    finally:
        name.unlink(missing_ok=True)


def report(output, result):
    (output / "RESULTS.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def snapshot(root, output, label):
    directory = output / "snapshots" / label
    directory.mkdir(parents=True, exist_ok=True)
    (output / (label + ".diff")).write_bytes(git(root, "diff", "--binary", "HEAD", "--"))
    (output / (label + ".status.txt")).write_bytes(
        git(root, "status", "--porcelain=v1", "--untracked-files=all")
    )
    changed = git(root, "diff", "--name-only", "-z", "HEAD", "--").split(b"\0")
    paths = {SOURCE, TESTS}
    paths.update(Path(os.fsdecode(value)) for value in changed if value)
    manifest = {}
    for relative in sorted(paths):
        source = root / relative
        if source.is_file():
            destination = directory / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            manifest[relative.as_posix()] = hashes(source.read_bytes())
    (directory / "HASHES.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def run(root, output, result, name, command):
    log = output / (name + ".log")
    print("$ " + shlex.join(command), flush=True)
    started = time.monotonic()
    env = dict(os.environ)
    env.update(CARGO_TERM_COLOR="never", NO_COLOR="1", PYTHONUNBUFFERED="1")
    with log.open("w", encoding="utf-8") as handle:
        process = subprocess.Popen(
            command, cwd=root, env=env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, errors="replace",
            start_new_session=(os.name == "posix"),
        )
        try:
            for line in process.stdout:
                handle.write(line)
                handle.flush()
                sys.stdout.write(line)
                sys.stdout.flush()
            status = process.wait()
        except BaseException:
            if process.poll() is None:
                if os.name == "posix":
                    os.killpg(process.pid, signal.SIGTERM)
                else:
                    process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    if os.name == "posix":
                        os.killpg(process.pid, signal.SIGKILL)
                    else:
                        process.kill()
                    process.wait()
            raise
    result["commands"][name] = {
        "argv": command, "returncode": status,
        "elapsed_seconds": time.monotonic() - started, "log": log.name,
    }
    report(output, result)
    return status, ANSI.sub("", log.read_text(encoding="utf-8"))


def nextest_report(junit, output, label, text):
    require(junit.is_file(), label + ": missing fresh JUnit report, not a test result")
    saved = output / (label + ".junit.xml")
    shutil.copy2(junit, saved)
    tree = ET.parse(saved)
    cases = []
    for case in tree.iter("testcase"):
        if case.find("error") is not None:
            status = "error"
        elif case.find("failure") is not None:
            status = "failed"
        elif case.find("skipped") is not None:
            status = "skipped"
        else:
            status = "passed"
        cases.append({
            "name": case.attrib.get("name", ""),
            "classname": case.attrib.get("classname", ""),
            "status": status,
        })
    require(cases, label + ": JUnit contains no tests")
    summaries = re.findall(
        r"(?m)^\s*Summary\s+\[[^\]]+\]\s+(\d+)\s+tests?\s+run:\s*(.+)$", text
    )
    require(len(summaries) == 1, label + ": expected exactly one nextest summary")
    run_count, details = summaries[0]
    counts = {
        key: int(value)
        for value, key in re.findall(r"(\d+)\s+(passed|failed|skipped)\b", details)
    }
    require("passed" in counts and "skipped" in counts, label + ": incomplete summary")
    counts.setdefault("failed", 0)
    require(
        int(run_count) == counts["passed"] + counts["failed"],
        label + ": summary contains nonstandard outcomes",
    )
    require(not any(case["status"] == "error" for case in cases), label + ": JUnit error")
    for status in ("passed", "failed", "skipped"):
        require(
            sum(case["status"] == status for case in cases) == counts[status],
            label + ": JUnit/summary mismatch for " + status,
        )
    return {"counts": counts, "summary": summaries[0], "cases": cases}


def interrupted(signum, frame):
    raise InterruptedError("qualification interrupted by signal " + str(signum))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").decode().strip()).resolve()
    output = args.output.resolve()
    require(not output.is_relative_to(root), "artifacts must be outside the checkout")
    output.mkdir(parents=True, exist_ok=True)
    require(not any(output.iterdir()), "use a new empty evidence directory")
    result = {"schema_version": 1, "status": "running", "base": BASE, "commands": {}}
    candidate = None
    baseline_active = False
    source = root / SOURCE
    mode = 0
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    try:
        result["head"] = git(root, "rev-parse", "HEAD").decode().strip()
        result["tree"] = git(root, "rev-parse", "HEAD^{tree}").decode().strip()
        result["initial_sources"] = snapshot(root, output, "initial")
        require(
            not git(root, "status", "--porcelain=v1", "--untracked-files=all").strip(),
            "candidate checkout is dirty before qualification",
        )
        require(
            git(root, "rev-parse", "--is-shallow-repository").strip() == b"false",
            "qualification requires a full-history checkout",
        )
        sparse = subprocess.run(
            ["git", "config", "--bool", "--get", "core.sparseCheckout"],
            cwd=root, capture_output=True, check=False,
        )
        require(sparse.stdout.strip() != b"true", "sparse checkout is not supported")
        candidate = source.read_bytes()
        candidate_tests = (root / TESTS).read_bytes()
        mode = source.stat().st_mode & 0o777
        require(hashes(candidate)["git_blob_sha1"] == SOURCE_BLOB, "unexpected candidate source blob")
        require(hashes(candidate_tests)["git_blob_sha1"] == TEST_BLOB, "unexpected candidate tests blob")
        require(
            hashes((root / "codex-rs/.config/nextest.toml").read_bytes())["git_blob_sha1"]
            == NEXTEST_CONFIG_BLOB,
            "unexpected nextest report configuration blob",
        )
        require(
            git(root, "rev-parse", BASE + ":" + SOURCE.as_posix()).decode().strip() == BASE_BLOB,
            "baseline tree does not contain the pinned source blob",
        )
        baseline = git(root, "show", BASE + ":" + SOURCE.as_posix())
        require(hashes(baseline)["git_blob_sha1"] == BASE_BLOB, "baseline bytes differ")
        (output / "baseline.circuit_v2.rs").write_bytes(baseline)
        result["baseline_source"] = hashes(baseline)
        result["source_manifest"] = {}
        for relative in [
            SOURCE, TESTS, Path("justfile"), Path("scripts/run-nextest.py"),
            Path("codex-rs/Cargo.toml"), Path("codex-rs/Cargo.lock"),
            Path("codex-rs/rust-toolchain.toml"), Path("codex-rs/.config/nextest.toml"),
            Path(__file__).resolve().relative_to(root),
        ]:
            result["source_manifest"][relative.as_posix()] = hashes((root / relative).read_bytes())
        report(output, result)
        for name, command in [
            ("workspace-preflight", ["python3", "scripts/hepta_workspace.py"]),
            ("rust-version", ["rustc", "--version", "--verbose"]),
            ("cargo-version", ["cargo", "--version"]),
            ("just-version", ["just", "--version"]),
            ("nextest-version", ["cargo", "nextest", "--version"]),
        ]:
            status, _ = run(root, output, result, name, command)
            require(status == 0, name + " failed")
        target = Path(os.environ.get("CARGO_TARGET_DIR", str(root / "codex-rs/target")))
        require(target.is_absolute(), "CARGO_TARGET_DIR must be absolute")
        # Nextest 0.9.103 store.dir is relative to workspace_root, independent
        # of CARGO_TARGET_DIR. The pinned local profile explicitly enables JUnit.
        junit = root / "codex-rs/target/nextest/local/junit.xml"
        result["cargo_target_dir"] = str(target)
        result["junit_path"] = str(junit)
        junit.unlink(missing_ok=True)
        baseline_active = True
        try:
            atomic_write(source, baseline, mode)
            require((root / TESTS).read_bytes() == candidate_tests, "test fixture changed")
            status, text = run(root, output, result, "baseline", [
                "just", "test", "-p", "codex-hepta-automation",
                "--test", "circuit_v2", "--locked", "--retries", "0",
            ])
            red = nextest_report(junit, output, "baseline", text)
            result["baseline_tests"] = red
            report(output, result)
            require(status != 0, "baseline unexpectedly succeeded")
            require(red["counts"] == {"passed": 1, "failed": 2, "skipped": 0}, "wrong baseline counts")
            require(len(red["cases"]) == 3, "wrong baseline test count")
            require({case["name"] for case in red["cases"]} == TEST_NAMES, "wrong baseline tests")
            require(
                {case["name"] for case in red["cases"] if case["status"] == "failed"} == FAILURES,
                "wrong baseline failures",
            )
            for marker in [
                "read back exact completion without extending authority: StaleFence",
                "replay earlier completion after run terminates: StaleFence",
            ]:
                require(marker in text, "baseline failed outside the intended replay boundary: " + marker)
            result["baseline_expected_red"] = True
        finally:
            atomic_write(source, candidate, mode)
            baseline_active = False
            require(source.read_bytes() == candidate, "candidate restoration failed")
            require((root / TESTS).read_bytes() == candidate_tests, "baseline changed candidate tests")
            result["candidate_restored"] = hashes(source.read_bytes())
            report(output, result)
        junit.unlink(missing_ok=True)
        status, text = run(root, output, result, "candidate-all-targets", [
            "just", "test", "-p", "codex-hepta-automation",
            "--all-targets", "--locked", "--retries", "0",
        ])
        green = nextest_report(junit, output, "candidate-all-targets", text)
        result["candidate_tests"] = green
        report(output, result)
        require(status == 0 and green["counts"]["failed"] == 0, "candidate crate tests failed")
        require(green["counts"]["passed"] > 3, "all-targets did not run the full crate")
        for expected in TEST_NAMES:
            matches = [case for case in green["cases"] if case["name"] == expected]
            require(len(matches) == 1 and matches[0]["status"] == "passed", "regression missing from green run: " + expected)
        result["candidate_all_targets_green"] = True
        fix_status, _ = run(root, output, result, "fix", [
            "just", "fix", "-p", "codex-hepta-automation",
        ])
        result["after_fix_sources"] = snapshot(root, output, "after-fix")
        fmt_status, _ = run(root, output, result, "fmt", ["just", "fmt", "--base", BASE])
        result["after_fmt_sources"] = snapshot(root, output, "after-fmt")
        require(fix_status == 0 and fmt_status == 0, "fix/fmt did not succeed")
        require(
            not git(root, "status", "--porcelain=v1", "--untracked-files=all").strip(),
            "fix/fmt changed source; commit the saved diff as a new Git epoch and qualify it",
        )
        require(source.read_bytes() == candidate, "production source differs from tested candidate")
        require((root / TESTS).read_bytes() == candidate_tests, "tests differ from tested candidate")
        result["clean_source"] = True
        result["status"] = "passed"
    except BaseException as error:
        result["status"] = "failed"
        result["error"] = str(error)
        (output / "qualification-error.log").write_text(traceback.format_exc(), encoding="utf-8")
        print("QUALIFICATION FAILED: " + str(error), file=sys.stderr)
    finally:
        if baseline_active and candidate is not None:
            try:
                atomic_write(source, candidate, mode)
                result["candidate_restored"] = hashes(source.read_bytes())
            except BaseException as error:
                result["status"] = "failed"
                result["restore_error"] = str(error)
        try:
            result["final_sources"] = snapshot(root, output, "final")
        except BaseException as error:
            result["status"] = "failed"
            result["snapshot_error"] = str(error)
        report(output, result)
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""One isolated, bounded source validation; no network or publication."""
import ast
import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import time
import traceback

BASE = "f8d3c710c68914cb44f01f45e4232b5bcf2cc19b"
ARCHIVE_SHA = "1e65d0b4cb5e0eab8c8be3644e43538ab9c67e29e88f5048f9983cd4ab7132dc"
FREEZE_SHA = "a00b0df89ce26f2c7642fa9c3d088a6920a120a4bcb765de2205488d0f7ca717"
ROOT = Path("/var/tmp/hepta-typed-genesis-7ecbb-v1")
REPO = ROOT / "repo"
OUT = ROOT / "validation-v2"
CODEC = "codex-rs/hepta-neuron/src/temporal_trace_v2_codec.rs"
TEST_NAME = "exact_genesis_preserves_reachable_low_bits_and_population_cold_successors"
ENVIRONMENT = {
    "PATH": "/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin",
    "RUSTUP_TOOLCHAIN": "1.96.0",
    "CARGO_TARGET_DIR": "/var/tmp/hepta-test-82bfb0d6061d/target",
    "CARGO_BUILD_JOBS": "4",
    "CARGO_INCREMENTAL": "0",
    "CARGO_NET_OFFLINE": "true",
    "CARGO_PROFILE_DEV_DEBUG": "0",
    "CARGO_PROFILE_TEST_DEBUG": "0",
}
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
OUT.mkdir(exist_ok=False)
state = {"schema": "hepta.typed-genesis.rust-validation.v2", "baseline": BASE,
         "status": "initializing", "commands": [], "environment_overrides": ENVIRONMENT,
         "expected_full_tests": 380, "source_snapshots": {}, "test_runs_after_fix_or_fmt": 0}
environment = os.environ.copy()
environment.update(ENVIRONMENT)
started = time.monotonic()
manifest = None
members = {}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save():
    (OUT / "RESULT.json").write_text(json.dumps(state, indent=2) + "\n")


def run(name, argv, cwd=REPO):
    index = len(state["commands"])
    prefix = f"{index:02d}_{name}"
    stdout = OUT / (prefix + ".stdout.log")
    stderr = OUT / (prefix + ".stderr.log")
    state["status"] = "running_" + name
    save()
    print(json.dumps({"phase": name, "event": "start", "argv": argv}), flush=True)
    begin = time.monotonic()
    with stdout.open("xb") as so, stderr.open("xb") as se:
        result = subprocess.run(argv, cwd=cwd, env=environment, stdout=so, stderr=se)
    record = {"phase": name, "argv": argv, "cwd": str(cwd),
              "exit_code": result.returncode, "wall_seconds": time.monotonic() - begin,
              "stdout": {"path": stdout.name, "bytes": stdout.stat().st_size, "sha256": sha(stdout.read_bytes())},
              "stderr": {"path": stderr.name, "bytes": stderr.stat().st_size, "sha256": sha(stderr.read_bytes())}}
    state["commands"].append(record)
    save()
    print(json.dumps(record), flush=True)
    return record, stdout.read_text(errors="replace"), stderr.read_text(errors="replace")


def require_command(name, argv, cwd=REPO):
    record, stdout, stderr = run(name, argv, cwd)
    if record["exit_code"] != 0:
        raise RuntimeError(f"{name} exited {record['exit_code']}; retained complete logs")
    return stdout, stderr


def snapshot(label, require_frozen):
    rows = []
    for entry in manifest["files"]:
        data = (REPO / entry["path"]).read_bytes()
        row = {"path": entry["path"], "bytes": len(data), "sha256": sha(data)}
        rows.append(row)
        if require_frozen:
            assert row["bytes"] == entry["bytes"] and row["sha256"] == entry["sha256"], entry["path"]
    for entry in manifest["protected_unchanged"]:
        assert sha((REPO / entry["path"]).read_bytes()) == entry["sha256"], entry["path"]
    state["source_snapshots"][label] = rows
    save()
    return rows


def combined(stdout, stderr):
    return ANSI.sub("", stdout + "\n" + stderr)


def finish_bundle():
    if manifest is None:
        return
    final_dir = OUT / "final_source"
    for entry in manifest["files"]:
        path = REPO / entry["path"]
        if path.exists() and path.is_file() and not path.is_symlink():
            target = final_dir / entry["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
    files = sorted(p for p in OUT.rglob("*") if p.is_file())
    assert sum(p.stat().st_size for p in files) <= 16 * 1024 * 1024, "validation material exceeds retained bundle bound"
    bundle = ROOT / "validation-v2-results.tar.gz"
    with bundle.open("xb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for path in files:
                    data = path.read_bytes()
                    info = tarfile.TarInfo(str(path.relative_to(OUT)))
                    info.size = len(data)
                    info.mode = 0o600
                    info.mtime = 0
                    archive.addfile(info, io.BytesIO(data))
    print(json.dumps({"result_bundle": str(bundle), "bytes": bundle.stat().st_size,
                      "sha256": sha(bundle.read_bytes()), "status": state["status"]}), flush=True)


exit_code = 1
try:
    payload = json.load(sys.stdin)
    frozen = base64.b64decode(payload["freeze_base64"], validate=True)
    source_archive = base64.b64decode(payload["archive_base64"], validate=True)
    assert len(frozen) == 7409 and sha(frozen) == FREEZE_SHA
    assert len(source_archive) == 38634 and sha(source_archive) == ARCHIVE_SHA
    wrapper = Path(__file__).read_bytes()
    assert sha(wrapper) == payload["wrapper_sha256"]
    (OUT / "FREEZE.json").write_bytes(frozen)
    (OUT / "VALIDATE_REMOTE.py").write_bytes(wrapper)
    manifest = json.loads(frozen)
    assert manifest["baseline_commit"] == BASE and len(manifest["files"]) == 17
    assert len(manifest["protected_unchanged"]) == 5
    head, _ = require_command("baseline_head", ["git", "rev-parse", "HEAD"])
    assert head.strip() == BASE, "wrong baseline"
    previous_raw = (ROOT / "validation-v1/FREEZE.json").read_bytes()
    assert sha(previous_raw) == "076336a82a8f655c91c37eb176cb0cdfcfaf293de9e4f59c8dfafdf0ff7aedea"
    previous = json.loads(previous_raw)
    previous_rows = []
    for entry in previous["files"]:
        path = REPO / entry["path"]
        assert path.is_file() and not path.is_symlink()
        data = path.read_bytes()
        assert len(data) == entry["bytes"] and sha(data) == entry["sha256"], entry["path"]
        previous_rows.append({"path": entry["path"], "bytes": len(data), "sha256": sha(data)})
    state["source_snapshots"]["previous_candidate_restored"] = previous_rows
    changed, _ = require_command("previous_changed_paths", ["git", "diff", "--name-only", "HEAD"])
    assert set(changed.splitlines()) == {entry["path"] for entry in previous["files"]}
    untracked, _ = require_command("previous_untracked", ["git", "ls-files", "--others", "--exclude-standard"])
    assert not untracked.strip(), "unexpected untracked source"
    baseline_checks = []
    for number, entry in enumerate(manifest["files"]):
        assert re.fullmatch(r"codex-rs/hepta-neuron/src/[a-z0-9_]+\.rs", entry["path"])
        if entry["baseline_sha256"] is None:
            found, _ = require_command(f"baseline_absent_{number:02d}", ["git", "ls-tree", "--name-only", BASE, "--", entry["path"]])
            assert not found.strip(), entry["path"]
            actual = None
        else:
            content, _ = require_command(f"baseline_source_{number:02d}", ["git", "show", BASE + ":" + entry["path"]])
            actual = sha(content.encode())
            assert actual == entry["baseline_sha256"], entry["path"]
        baseline_checks.append({"path": entry["path"], "baseline_sha256": actual})
    for entry in manifest["protected_unchanged"]:
        assert sha((REPO / entry["path"]).read_bytes()) == entry["sha256"], entry["path"]
    with tarfile.open(fileobj=io.BytesIO(source_archive), mode="r:gz") as archive:
        names = [entry["path"] for entry in manifest["files"]]
        assert archive.getnames() == names
        for entry in manifest["files"]:
            member = archive.getmember(entry["path"])
            assert member.isfile() and member.size == entry["bytes"]
            data = archive.extractfile(member).read()
            assert len(data) == entry["bytes"] and sha(data) == entry["sha256"]
            members[entry["path"]] = data
    state["preflight"] = {"baseline_checks": baseline_checks,
                           "all_five_protected_match": True, "archive_members_exact": 17,
                           "archive_sha256": ARCHIVE_SHA, "freeze_sha256": FREEZE_SHA,
                           "wrapper_sha256": sha(wrapper)}
    save()
    for name, data in members.items():
        (REPO / name).write_bytes(data)
    snapshot("overlay_frozen", True)
    new_paths = [entry["path"] for entry in manifest["files"] if entry["baseline_sha256"] is None]
    require_command("intent_to_add", ["git", "add", "-N", "--", *new_paths])
    for name, argv in [("rustc_version", ["rustc", "--version", "--verbose"]),
                       ("cargo_version", ["cargo", "--version"]),
                       ("just_version", ["just", "--version"]),
                       ("nextest_version", ["cargo", "nextest", "--version"]),
                       ("rustfmt_version", ["rustfmt", "--version"]),
                       ("clippy_version", ["cargo", "clippy", "--version"]),
                       ("active_toolchain", ["rustup", "show", "active-toolchain"])]:
        require_command(name, argv, REPO / "codex-rs")
    codec = REPO / CODEC
    original = members[CODEC]
    before = b"trace_q61.push(*self.trace_q61.get(index).ok_or(CellExecutionError::InvalidInput)?);"
    after = b"trace_q61.push((*self.trace_q61.get(index).ok_or(CellExecutionError::InvalidInput)? / (1_i128 << 37)) * (1_i128 << 37));"
    assert original.count(before) == 1
    mutant = original.replace(before, after)
    state["mutation"] = {"path": CODEC, "original_sha256": sha(original), "mutant_sha256": sha(mutant),
                          "before": before.decode(), "after": after.decode()}
    codec.write_bytes(mutant)
    try:
        record, stdout, stderr = run("q24_mutant", ["just", "test", "-p", "codex-hepta-neuron", "--locked",
            "--retries", "0", "-E", f"test({TEST_NAME})", "--success-output", "immediate-final"], REPO / "codex-rs")
    finally:
        codec.write_bytes(original)
        snapshot("restored_after_mutant", True)
    text = combined(stdout, stderr)
    actual_assertion = ("assertion failed" in text and "left == right" in text
                        and "cell_temporal_split_tests.rs" in text and TEST_NAME in text)
    one_failed = bool(re.search(r"Summary[^\n]*\b1 test(?:s)? run:\s*0 passed,\s*1 failed", text))
    state["counterexample"] = {"exit_code": record["exit_code"], "actual_target_assertion": actual_assertion,
                               "one_test_run_one_failed": one_failed,
                               "accepted": record["exit_code"] == 100 and actual_assertion and one_failed}
    save()
    assert state["counterexample"]["accepted"], "Q24 mutant did not produce the required real one-test assertion failure"
    snapshot("tested_candidate", True)
    record, stdout, stderr = run("full_neuron", ["just", "test", "-p", "codex-hepta-neuron", "--locked",
        "--retries", "0", "--success-output", "immediate-final"], REPO / "codex-rs")
    text = combined(stdout, stderr)
    match = re.search(r"Summary[^\n]*\b(\d+) tests? run:\s*(\d+) passed,\s*(\d+) skipped", text)
    process_matches = re.findall(r"verified typed-genesis normal process restart: producer_pid=(\d+) consumer_pid=(\d+) final_q61=(\[\[.*?\]\]) journal_digest=([^\n]+)", text)
    processes = [{"producer_pid": int(a), "consumer_pid": int(b), "final_q61": ast.literal_eval(c), "journal_digest": d} for a, b, c, d in process_matches]
    process_ok = bool(processes) and all(p["producer_pid"] != p["consumer_pid"] and p["producer_pid"] > 0 and p["consumer_pid"] > 0 and p["final_q61"] == [[24, 28], [-8, -2]] for p in processes)
    counts = tuple(map(int, match.groups())) if match else None
    state["full_tests"] = {"exit_code": record["exit_code"], "summary_counts_run_passed_skipped": counts,
                           "expected_count_match": counts == (380, 380, 0), "process_evidence": processes,
                           "process_evidence_valid": process_ok}
    save()
    assert record["exit_code"] == 0 and counts == (380, 380, 0) and process_ok, "full test gate failed; inspect exact logs/count/process evidence before any fix"
    snapshot("after_tests_before_fix", True)
    require_command("fix", ["just", "fix", "-p", "codex-hepta-neuron", "--locked"], REPO / "codex-rs")
    snapshot("after_fix", False)
    require_command("fmt", ["just", "fmt"], REPO / "codex-rs")
    snapshot("final_after_fmt", False)
    require_command("diff_check", ["git", "diff", "--check"])
    changed, _ = require_command("changed_paths", ["git", "diff", "--name-only", "HEAD"])
    assert set(changed.splitlines()) <= set(members), "fix/fmt changed an unapproved path"
    require_command("final_numstat", ["git", "diff", "--numstat", "HEAD"])
    before_map = {x["path"]: x["sha256"] for x in state["source_snapshots"]["tested_candidate"]}
    state["post_test_changed_files"] = [x["path"] for x in state["source_snapshots"]["final_after_fmt"] if x["sha256"] != before_map[x["path"]]]
    state["status"] = "passed"
    exit_code = 0
except BaseException as error:
    state["failed_phase"] = state["status"]
    state["status"] = "failed"
    state["error"] = f"{type(error).__name__}: {error}"
    (OUT / "FAILURE.txt").write_text(traceback.format_exc())
    print(json.dumps({"status": "failed", "failed_phase": state["failed_phase"], "error": state["error"]}), flush=True)
finally:
    state["wall_seconds"] = time.monotonic() - started
    save()
    finish_bundle()
sys.exit(exit_code)

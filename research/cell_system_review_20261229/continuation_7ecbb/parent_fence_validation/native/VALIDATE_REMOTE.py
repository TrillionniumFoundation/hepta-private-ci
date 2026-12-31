"""One isolated, bounded source validation; no network or publication."""
import ast
import base64
import difflib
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

BASE = "c8ed4b55da43c9161be5411b0a8474c326533a9f"
ARCHIVE_SHA = "508e578de40bb4d96bb560d79c0a8666104b3635f374662dbb34270fae809cdc"
FREEZE_SHA = "1d50edc52d6bf58b1de8f15afdbf542d04c0df9931dfee111e65d5450097ef23"
ROOT = Path("/var/tmp/hepta-parent-fence-7ecbb-v1")
REPO = ROOT / "repo"
OUT = ROOT / "validation-v1"
CODEC = "codex-rs/hepta-neuron/src/cell_journal.rs"
TEST_NAME = "witnessed_fence_blocks_new_work_and_old_tokens_before_contact_even_after_reopen"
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
state = {"schema": "hepta.parent-fence.rust-validation.v1", "baseline": BASE,
         "status": "initializing", "commands": [], "environment_overrides": ENVIRONMENT,
         "expected_new_test_functions": 11, "source_snapshots": {}, "test_runs_after_fix_or_fmt": 0}
environment = os.environ.copy()
environment.update(ENVIRONMENT)
started = time.monotonic()
manifest = None
source_base = None
members = {}
external_dependencies = []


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
        result = subprocess.Popen(argv, cwd=cwd, env=environment, stdout=so, stderr=se)
        _, wait_status, usage = os.wait4(result.pid, 0)
        result.returncode = os.waitstatus_to_exitcode(wait_status)
    record = {"phase": name, "argv": argv, "cwd": str(cwd),
              "exit_code": result.returncode, "wall_seconds": time.monotonic() - begin,
              "resources": {"scope": "Linux wait4 command and waited-for descendants", "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime, "peak_rss_kib": usage.ru_maxrss},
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
    expected_paths = {entry['path'] for entry in source_base['files']} | set(members)
    actual_paths = {str(p.relative_to(REPO)) for p in (REPO / 'codex-rs/hepta-neuron').rglob('*') if p.is_file()}
    assert actual_paths == expected_paths, 'unexpected crate file inventory'
    for entry in manifest["files"]:
        data = (REPO / entry["path"]).read_bytes()
        row = {"path": entry["path"], "bytes": len(data), "sha256": sha(data)}
        rows.append(row)
        if require_frozen:
            assert row["bytes"] == entry["bytes"] and row["sha256"] == entry["sha256"], entry["path"]
    for entry in source_base["files"]:
        if entry["path"] not in members:
            assert sha((REPO / entry["path"]).read_bytes()) == entry["sha256"], entry["path"]
    for entry in manifest["control_files_observed"]:
        assert sha((REPO / entry["path"]).read_bytes()) == entry["sha256"], entry["path"]
    state["source_snapshots"][label] = rows
    save()
    return rows


def combined(stdout, stderr):
    return ANSI.sub("", stdout + "\n" + stderr)


def verify_external_sources():
    for package in external_dependencies:
        root = Path(package['root'])
        actual = {str(path.relative_to(root)) for path in root.rglob('*') if path.is_file()}
        assert actual == {entry['relative_path'] for entry in package['files']}
        for entry in package['files']:
            path = root / entry['relative_path']
            assert path.is_file() and not path.is_symlink()
            data = path.read_bytes()
            assert len(data) == entry['bytes'] and sha(data) == entry['sha256'], str(path)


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
    bundle = ROOT / "validation-v1-results.tar.gz"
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
    frozen = base64.b64decode(payload['freeze_base64'], validate=True)
    source_archive = base64.b64decode(payload['archive_base64'], validate=True)
    baseline_bytes = base64.b64decode(payload['source_base_base64'], validate=True)
    review_bytes = base64.b64decode(payload['root_review_base64'], validate=True)
    assert len(frozen) == 12133 and sha(frozen) == FREEZE_SHA
    assert len(source_archive) == 44829 and sha(source_archive) == ARCHIVE_SHA
    assert len(baseline_bytes) == 30460 and sha(baseline_bytes) == '33098811a9adde8ec3ccd7d6f3af7ebd2611abac3278931d57760074c382c42a'
    assert sha(review_bytes) == payload['root_review_sha256']
    wrapper = Path(__file__).read_bytes()
    assert sha(wrapper) == payload['wrapper_sha256']
    for name, data in [('FREEZE.json', frozen), ('frozen_source.tar.gz', source_archive),
                       ('SOURCE_BASE.json', baseline_bytes), ('ROOT_PRETEST_REVIEW.json', review_bytes),
                       ('VALIDATE_REMOTE.py', wrapper)]:
        with (OUT / name).open('xb') as stream:
            stream.write(data)
    manifest = json.loads(frozen)
    source_base = json.loads(baseline_bytes)
    review = json.loads(review_bytes)
    assert manifest['baseline'] == source_base['baseline'] == review['baseline'] == BASE
    assert review['source_freeze_sha256'] == FREEZE_SHA and review['source_package_sha256'] == ARCHIVE_SHA
    assert len(manifest['files']) == 22 and len(source_base['files']) == 163
    assert len(manifest['new_test_functions']) == 11
    head, _ = require_command('baseline_head', ['git', 'rev-parse', 'HEAD'])
    assert head.strip() == BASE
    clean, _ = require_command('baseline_clean', ['git', 'status', '--porcelain=v1', '--untracked-files=all'])
    assert not clean.strip()
    observed_paths = {str(p.relative_to(REPO)) for p in (REPO / 'codex-rs/hepta-neuron').rglob('*') if p.is_file()}
    assert observed_paths == {entry['path'] for entry in source_base['files']}
    for entry in source_base['files']:
        path = REPO / entry['path']
        assert path.is_file() and not path.is_symlink()
        data = path.read_bytes()
        assert len(data) == entry['bytes'] and sha(data) == entry['sha256'], entry['path']
    baseline_checks = []
    for entry in manifest['files']:
        assert re.fullmatch(r'codex-rs/hepta-neuron/src/[a-z0-9_]+\.rs', entry['path'])
        path = REPO / entry['path']
        if entry['new_file']:
            assert entry['baseline'] is None and not path.exists() and not path.is_symlink()
        else:
            data = path.read_bytes()
            assert len(data) == entry['baseline']['bytes'] and sha(data) == entry['baseline']['sha256']
        baseline_checks.append({'path': entry['path'], 'baseline': entry['baseline'], 'new_file': entry['new_file']})
    for entry in manifest['control_files_observed']:
        data = (REPO / entry['path']).read_bytes()
        assert len(data) == entry['bytes'] and sha(data) == entry['sha256']
    with tarfile.open(fileobj=io.BytesIO(source_archive), mode='r:gz') as archive:
        assert archive.getnames() == [entry['path'] for entry in manifest['files']]
        for entry in manifest['files']:
            member = archive.getmember(entry['path'])
            assert member.isfile() and member.size == entry['bytes']
            data = archive.extractfile(member).read()
            assert len(data) == entry['bytes'] and sha(data) == entry['sha256']
            members[entry['path']] = data
    state['preflight'] = {'baseline_checks': baseline_checks, 'complete_baseline_files_verified': 163,
                          'control_files_verified': len(manifest['control_files_observed']),
                          'archive_members_exact': 22, 'archive_sha256': ARCHIVE_SHA,
                          'freeze_sha256': FREEZE_SHA, 'source_base_sha256': sha(baseline_bytes),
                          'wrapper_sha256': sha(wrapper), 'root_review_sha256': sha(review_bytes)}
    qualified_root = Path('/var/tmp/hepta-temporal-feedback-7ecbb-v1')
    qualified_closure = (qualified_root / 'preparation-v2/DEPENDENCY_SOURCE_CLOSURE.json').read_bytes()
    assert sha(qualified_closure) == '0889913e10d16606a121a08593ea8c26dfd1f4cd218984dec9e7911120f809b0'
    for package in json.loads(qualified_closure):
        source = package['source']
        old_root = Path(source['root'])
        if old_root.name == 'hepta-neuron':
            continue
        prefix = qualified_root / 'repo'
        new_root = REPO / old_root.relative_to(prefix) if str(old_root).startswith(str(prefix) + '/') else old_root
        external_dependencies.append({'root': str(new_root),
                                      'package_id': package['package_id'].replace(str(prefix), str(REPO)),
                                      'qualified_package_id': package['package_id'],
                                      'files': [{**entry, 'path': str(new_root / entry['relative_path'])}
                                                for entry in source['files']]})
    assert len(external_dependencies) == 25
    verify_external_sources()
    (OUT / 'EXTERNAL_SOURCE_CLOSURE.json').write_text(json.dumps(external_dependencies, indent=2) + '\n')
    state['external_source_closure_sha256'] = sha((OUT / 'EXTERNAL_SOURCE_CLOSURE.json').read_bytes())
    qualified_result = (qualified_root / 'preparation-v2/RESULT.json').read_bytes()
    assert sha(qualified_result) == 'b1ba014d5fc3ede24c1718128062398060f6ea788fc18520f2236b588932dc0c'
    compiler = json.loads(qualified_result)
    for entry in [compiler['compiler_file'], *compiler['compiler_driver_libraries']]:
        data = Path(entry['path']).read_bytes()
        assert len(data) == entry['bytes'] and sha(data) == entry['sha256']
    state['compiler_file'] = compiler['compiler_file']
    state['compiler_driver_libraries'] = compiler['compiler_driver_libraries']
    state['external_source_closure_before_verified'] = True
    save()
    for name, data in members.items():
        (REPO / name).write_bytes(data)
    snapshot("overlay_frozen", True)
    new_paths = [entry["path"] for entry in manifest["files"] if entry["new_file"]]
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
    before = b"return fence_codec::apply_record(payload, specs, owner, frame);"
    after = b"return Ok(());"
    assert original.count(before) == 1
    mutant = original.replace(before, after)
    state["mutation"] = {"path": CODEC, "original_sha256": sha(original), "mutant_sha256": sha(mutant),
                          "before": before.decode(), "after": after.decode()}
    codec.write_bytes(mutant)
    try:
        record, stdout, stderr = run("cold_fence_replay_mutant", ["just", "test", "-p", "codex-hepta-neuron", "--locked",
            "--retries", "0", "-E", f"test({TEST_NAME})", "--success-output", "immediate-final"], REPO / "codex-rs")
    finally:
        codec.write_bytes(original)
        snapshot("restored_after_mutant", True)
    text = combined(stdout, stderr)
    actual_assertion = ("assertion failed" in text and "left == right" in text
                        and "cell_parent_fence_tests.rs:139:" in text and "PartitionFenced" in text and "Ok(" in text and TEST_NAME in text)
    one_failed = bool(re.search(r"Summary[^\n]*\b1 test(?:s)? run:\s*0 passed,\s*1 failed", text))
    state["counterexample"] = {"exit_code": record["exit_code"], "actual_target_assertion": actual_assertion,
                               "one_test_run_one_failed": one_failed,
                               "accepted": record["exit_code"] == 100 and actual_assertion and one_failed}
    save()
    assert state["counterexample"]["accepted"], "cold fence replay mutant did not produce the required real one-test assertion failure"
    snapshot("tested_candidate", True)
    record, stdout, stderr = run("full_neuron", ["just", "test", "-p", "codex-hepta-neuron", "--locked",
        "--retries", "0", "--success-output", "immediate-final"], REPO / "codex-rs")
    text = combined(stdout, stderr)
    match = re.search(r"Summary[^\n]*\b(\d+) tests? run:\s*(\d+) passed,\s*(\d+) skipped", text)
    process_lines = re.findall(r'PARENT_FENCE_PROCESS_EVIDENCE=(\[[^\r\n]+\])', text)
    processes = [json.loads(line) for line in process_lines]
    process_ok = bool(processes) and all(
        len(pair) == 2 and pair[0]['pid'] > 0 and pair[1]['pid'] > 0
        and pair[0]['pid'] != pair[1]['pid'] and pair[0]['model_calls'] == 4
        and pair[1]['model_calls'] == 1 and pair[1]['learner_calls'] == 0
        for pair in processes)
    counts = tuple(map(int, match.groups())) if match else None
    names = [entry['name'] for entry in manifest['new_test_functions']]
    passed_new = [name for name in names if re.search(r'PASS[^\n]*\b' + re.escape(name) + r'\b', text)]
    all_passed = bool(counts and counts[0] == counts[1] and counts[0] > 0 and counts[2] == 0)
    state['full_tests'] = {'exit_code': record['exit_code'], 'summary_counts_run_passed_skipped': counts,
                           'all_observed_tests_passed_without_skips': all_passed,
                           'expected_new_tests': names, 'new_tests_observed_passed': passed_new,
                           'process_evidence': processes, 'process_evidence_valid': process_ok}
    save()
    assert record['exit_code'] == 0 and all_passed and len(passed_new) == 11 and process_ok, 'full test gate failed; preserve output before any fix'
    snapshot("after_tests_before_fix", True)
    require_command("fix", ["just", "fix", "-p", "codex-hepta-neuron", "--locked"], REPO / "codex-rs")
    snapshot("after_fix", False)
    (OUT / 'FIX_DIFF.patch').write_text(''.join(
        ''.join(difflib.unified_diff(original.decode().splitlines(keepends=True),
                                    (REPO / path).read_text().splitlines(keepends=True),
                                    fromfile='tested/' + path, tofile='after_fix/' + path))
        for path, original in members.items()))
    require_command("fmt", ["just", "fmt"], REPO / "codex-rs")
    snapshot("final_after_fmt", False)
    (OUT / 'POSTFMT_DIFF.patch').write_text(''.join(
        ''.join(difflib.unified_diff(original.decode().splitlines(keepends=True),
                                    (REPO / path).read_text().splitlines(keepends=True),
                                    fromfile='tested/' + path, tofile='final/' + path))
        for path, original in members.items()))
    require_command("diff_check", ["git", "diff", "--check"])
    changed, _ = require_command("changed_paths", ["git", "diff", "--name-only", "HEAD"])
    assert set(changed.splitlines()) <= set(members), "fix/fmt changed an unapproved path"
    untracked, _ = require_command('final_untracked', ['git', 'ls-files', '--others', '--exclude-standard'])
    assert not untracked.strip(), 'unexpected untracked source after validation'
    require_command("final_numstat", ["git", "diff", "--numstat", "HEAD"])
    before_map = {x["path"]: x["sha256"] for x in state["source_snapshots"]["tested_candidate"]}
    state["post_test_changed_files"] = [x["path"] for x in state["source_snapshots"]["final_after_fmt"] if x["sha256"] != before_map[x["path"]]]
    verify_external_sources()
    state['external_source_closure_after_verified'] = True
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

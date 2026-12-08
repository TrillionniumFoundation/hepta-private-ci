"""Actual build/fix/fmt after V7 passes; no tests follow fix or fmt."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
import zlib

# The preparation step embeds the complete twelve original V5 file bodies.
BASE_FILES = None
ROOT = Path("/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-isolated-rust-v3")
GATE = Path("/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v7")
SOURCE = "ea53b42d2a323f399a8ac65b45a9e23bf3acd3e1"
BINARY = Path("/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust/codex-rs/target/debug/hepta-learning-research")
JUST = "/home/qian-qi/.cargo/bin/just"
ENV = os.environ.copy()
ENV.update(PATH="/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:/usr/local/bin:/usr/bin:/bin",
    CARGO_BUILD_JOBS="2", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", NO_COLOR="1",
    CARGO_TARGET_DIR="/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust/codex-rs/target")


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def save(path, raw):
    with path.open("xb") as stream:
        assert stream.write(raw) == len(raw)
        stream.flush()
        os.fsync(stream.fileno())


def snapshot(expected):
    result = {}
    for name in sorted(expected):
        path = ROOT / name
        assert not path.is_symlink()
        result[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def run(command, label, directory):
    start = time.perf_counter_ns()
    with (directory / (label + ".stdout")).open("xb") as stdout, (directory / (label + ".stderr")).open("xb") as stderr:
        original = subprocess.run(command, cwd=ROOT / "codex-rs", env=ENV, stdout=stdout, stderr=stderr)
        stdout.flush()
        stderr.flush()
        os.fsync(stdout.fileno())
        os.fsync(stderr.fileno())
    result = {"argv": command, "returncode": original.returncode, "wall_ns": time.perf_counter_ns() - start,
        "logs": {name: {"bytes": (directory / name).stat().st_size, "sha256": hashlib.sha256((directory / name).read_bytes()).hexdigest()}
            for name in [label + ".stdout", label + ".stderr"]}}
    save(directory / (label + "-RETURN.json"), encode(result))
    print(json.dumps({"phase": label, **result}), flush=True)
    return result


def binary_pin():
    with BINARY.open("rb") as stream:
        before = os.fstat(stream.fileno())
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        after = os.fstat(stream.fileno())
    identity = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    assert identity(before) == identity(after)
    return {"path": str(BINARY), "bytes": before.st_size, "sha256": digest, "identity": identity(before), "compiled_source_commit": SOURCE}


def initialize_formatting_baseline(expected, directory):
    # This isolated native profile has no Git metadata. Construct an explicitly
    # labeled local V5 projection, without replacing any tested working file.
    assert not os.path.lexists(ROOT / ".git") and len(BASE_FILES) == 12
    prior_raw = Path("/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v5/SOURCE-AFTER.json").read_bytes()
    assert hashlib.sha256(prior_raw).hexdigest() == "b1bfca1046f6e983f6ca02ddec8ccbe22a3508efb8768fff4bbe5e71ccb10ddb"
    prior = json.loads(prior_raw)
    assert len(prior) == 10864 and len(expected) == 10865
    for row in BASE_FILES:
        raw = base64.b64decode(row["data_base64"], validate=True)
        assert row["path"] in prior and hashlib.sha256(raw).hexdigest() == prior[row["path"]]
        assert not row["path"].startswith("/") and ".." not in Path(row["path"]).parts
    paths = b"\0".join(name.encode() for name in sorted(prior)) + b"\0"
    save(directory / "BASE-PATHS.zlist", paths)
    def git(args, data=None):
        result = subprocess.run(["git", "-C", str(ROOT), *args], input=data, capture_output=True, env=ENV)
        if result.returncode:
            raise RuntimeError("local formatter baseline Git failed: " + result.stderr.decode(errors="replace"))
        return result.stdout
    git(["init"])
    git(["add", "-f", "--pathspec-from-file=" + str(directory / "BASE-PATHS.zlist"), "--pathspec-file-nul"])
    for row in BASE_FILES:
        raw = base64.b64decode(row["data_base64"], validate=True)
        sha = git(["hash-object", "-w", "--stdin"], raw).decode().strip()
        assert sha == hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        git(["update-index", "--cacheinfo", row["mode"] + "," + sha + "," + row["path"]])
    git(["-c", "user.name=Hepta Research", "-c", "user.email=hepta-research@users.noreply.github.com", "-c", "commit.gpgsign=false",
        "commit", "-m", "research: local V5 native source projection for post-test formatting"])
    baseline = git(["rev-parse", "HEAD"]).decode().strip()
    paths = set(git(["diff", "--name-only", "HEAD", "--"]).decode().splitlines())
    paths.update(git(["ls-files", "--others", "--exclude-standard"]).decode().splitlines())
    changed = {name for name in expected if expected[name] != prior.get(name)}
    assert paths == changed and len(paths) == 13, (sorted(paths - changed), sorted(changed - paths))
    assert snapshot(expected) == expected
    save(directory / "FORMAT-BASELINE.json", encode({"projection_commit": baseline, "original_source_commit": "1f24adc326edf6d372296a93518bea0592fce5d7",
        "scope": "10864 native-profile files only; not the original complete repository commit", "working_compiled_source": SOURCE, "initial_changed_paths": sorted(paths)}))
    return baseline


def main():
    began = time.perf_counter_ns()
    directory = GATE / "postfix"
    owned, build, fix, fmt = False, None, None, None
    try:
        gate = json.loads((GATE / "RESULT.json").read_bytes())
        assert gate["result"] == "TEST_PASS_POSTFIX_PENDING" and gate["intent"]["source_commit"] == SOURCE
        assert gate["core"]["executed_tests"] == 494 and gate["core"]["returncode"] == 0
        assert gate["targeted_previous_failure"]["executed_tests"] == 1 and gate["targeted_previous_failure"]["returncode"] == 0
        assert gate["cli"]["executed_tests"] == 2 and gate["cli"]["returncode"] == 0
        assert gate["source_unchanged"] and gate["old_source_unchanged"] and not gate["postfix_complete"]
        expected = json.loads((GATE / "SOURCE-AFTER.json").read_bytes())
        assert len(expected) == 10865 and snapshot(expected) == expected
        assert not os.path.lexists(directory) and not os.path.lexists(GATE / "POSTFIX-RESULT.json")
        directory.mkdir(mode=0o700)
        owned = True
        save(directory / "INTENT.json", encode({"compiled_source_commit": SOURCE, "original_gate_sha256": hashlib.sha256((GATE / "RESULT.json").read_bytes()).hexdigest(),
            "order": ["explicit actual CLI build", "pin compiled executable", "local formatter baseline", "just fix two changed crates", "just fmt", "read-only source and binary audit"],
            "tests_after_fix_or_fmt": 0, "automatic_retry": False, "rust_timeout_or_kill": False}))
        build = run(["/home/qian-qi/.cargo/bin/cargo", "build", "-p", "codex-hepta-agentd", "--bin", "hepta-learning-research"], "BUILD", directory)
        assert build["returncode"] == 0 and snapshot(expected) == expected
        before = binary_pin()
        save(directory / "COMPILED-BINARY.json", encode(before))
        baseline = initialize_formatting_baseline(expected, directory)
        fix = run([JUST, "fix", "-p", "codex-hepta-agentd", "-p", "codex-hepta-learning-ledger"], "FIX", directory)
        # Formatting still records its own real result if Clippy reports a failure.
        fmt = run([JUST, "fmt", "--base", baseline], "FMT", directory)
        after = snapshot(expected)
        save(directory / "SOURCE-AFTER.json", encode(after))
        diff = subprocess.run(["git", "-C", str(ROOT), "diff", "--binary", baseline, "--"], capture_output=True, env=ENV)
        save(directory / "WORKING-DIFF.patch", diff.stdout)
        save(directory / "WORKING-DIFF.stderr", diff.stderr)
        # A Git working diff omits untracked additions. Retain complete bytes
        # for every changed native-profile file, including the new scope file.
        prior = json.loads(Path("/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v5/SOURCE-AFTER.json").read_bytes())
        files = []
        for name in sorted(after):
            if after[name] == prior.get(name):
                continue
            raw = (ROOT / name).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == after[name]
            files.append({"path": name, "bytes": len(raw), "sha256": after[name],
                "compiled_source_sha256": expected[name], "prior_V5_sha256": prior.get(name),
                "mode": (ROOT / name).stat().st_mode & 0o777, "data_base64": base64.b64encode(raw).decode()})
        original_files = encode({"schema": "hepta.complete-post-test-source-files.v1", "compiled_source_commit": SOURCE,
            "state": "POST_FIX_FMT_NOT_RETESTED", "all_changed_against_V5_including_new_files": files})
        packed_files = zlib.compress(original_files, 9)
        save(directory / "POST-FORMAT-FILES.json.zlib", packed_files)
        assert zlib.decompress((directory / "POST-FORMAT-FILES.json.zlib").read_bytes()) == original_files
        complete_source = {"files": len(files), "file_bytes": sum(row["bytes"] for row in files),
            "untracked_additions_retained": [row["path"] for row in files if row["prior_V5_sha256"] is None],
            "raw_bytes": len(original_files), "raw_sha256": hashlib.sha256(original_files).hexdigest(),
            "compressed_bytes": len(packed_files), "compressed_sha256": hashlib.sha256(packed_files).hexdigest()}
        save(directory / "POST-FORMAT-FILES-META.json", encode(complete_source))
        final_binary = binary_pin()
        same_binary = (before["bytes"], before["sha256"]) == (final_binary["bytes"], final_binary["sha256"])
        report = {"schema": "hepta.native-post-test-phase.v1", "compiled_source_commit": SOURCE, "build": build, "fix": fix, "fmt": fmt,
            "projection_git_baseline": baseline, "source_changes": [{"path": name, "before": expected[name], "after": after[name]} for name in expected if expected[name] != after[name]],
            "original_tested_source_unchanged_through_build": True, "actual_binary_before_fix": before, "actual_binary_after_fix": final_binary, "actual_binary_unchanged": same_binary,
            "actual_binary_unchanged_scope": "same complete bytes and size; each execution separately retains its own verified FD",
            "complete_post_format_files": complete_source, "working_diff_alone_omits_untracked_additions": True,
            "diff_returncode": diff.returncode, "whole_wall_ns": time.perf_counter_ns() - began, "tests_after_fix_or_fmt": 0, "automatic_retry": False, "scientific_n": 0, "adoption": "NO_ADOPTION"}
        save(GATE / "POSTFIX-RESULT.json", encode(report))
        print(json.dumps(report), flush=True)
        return 0 if fix["returncode"] == fmt["returncode"] == diff.returncode == 0 and same_binary else 1
    except BaseException as error:
        failure = {"schema": "hepta.native-post-test-phase-failure.v1", "compiled_source_commit": SOURCE, "owned_output": owned,
            "build": build, "fix": fix, "fmt": fmt, "error": str(error), "traceback": traceback.format_exc(), "wall_ns": time.perf_counter_ns() - began,
            "tests_after_fix_or_fmt": 0, "automatic_retry": False, "scientific_n": 0}
        print(json.dumps(failure), flush=True)
        if owned:
            save(directory / "FAILURE.json", encode(failure))
        raise


if __name__ == "__main__":
    sys.exit(main())

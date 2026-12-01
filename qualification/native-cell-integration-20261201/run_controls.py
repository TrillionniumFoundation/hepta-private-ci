"""Real subprocess controls for evidence sealing; no native package tests."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

SCOPE = "isolated Python runner control; native_package_tests_run=false"

def load_subject():
    path = Path(__file__).with_name("run_ci.py")
    spec = importlib.util.spec_from_file_location("qualification_runner", path)
    subject = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(subject)
    return subject, path

def git(repo, *args):
    return subprocess.check_output(["git", *args], cwd=repo)

def fixture(root):
    repo = root / "repo"
    repo.mkdir(parents=True)
    git(repo, "init", "-q")
    for name, raw in {
        "codex-rs/hepta-neuron/control.rs": b"original\n",
        "outside.txt": b"original outside\n",
        "deleted.txt": b"original deleted\n",
        "binary.dat": bytes(range(256)),
    }.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    git(repo, "add", ".")
    git(repo, "-c", "user.name=Qualification Control",
        "-c", "user.email=qualification-control@example.invalid",
        "commit", "-qm", "isolated source fixture")
    evidence = root / "evidence"
    evidence.mkdir()
    return repo, evidence

def seal(subject, repo, output, original=None):
    try:
        try:
            if original is not None:
                raise original
        finally:
            subject.seal_evidence(repo, output, "completed", [],
                time.perf_counter(), scope=SCOPE)
    except BaseException as caught:
        if original is None:
            raise
        assert caught is original, "preservation replaced the original exception"
    else:
        assert original is None, "original failure was swallowed"

def mutation_control(subject, root, exit_code):
    repo, output = fixture(root)
    script = """
from pathlib import Path
import os, subprocess, sys
Path("codex-rs/hepta-neuron/control.rs").write_bytes(b"changed inside\\n")
Path("outside.txt").write_bytes(b"changed outside\\n")
Path("untracked.txt").write_bytes(b"new source\\n")
Path("deleted.txt").unlink()
Path("binary.dat").write_bytes(bytes(reversed(range(256))))
os.symlink("../external-target-is-not-read", "link")
subprocess.run(["git", "add", "outside.txt"], check=True)
print("actual child exit", sys.argv[1], flush=True)
raise SystemExit(int(sys.argv[1]))
"""
    with (output / "actual-child.log").open("xb") as stream:
        code = subject.run_process([sys.executable, "-c", script, str(exit_code)],
            repo, stream, 10)
    assert code == exit_code
    if code:
        original = RuntimeError("actual child failed: 23")
    else:
        try:
            subject.validate_changed_scope(repo)
        except ValueError as caught:
            original = caught
        else:
            raise AssertionError("outside-root mutation passed the actual guard")
    assert "outside.txt" in subject.changed_sources(repo)
    seal(subject, repo, output, original)
    after = output / "SOURCE_AFTER_TOOLS"
    for name, raw in {
        "codex-rs/hepta-neuron/control.rs": b"changed inside\n",
        "outside.txt": b"changed outside\n",
        "untracked.txt": b"new source\n",
        "binary.dat": bytes(reversed(range(256))),
    }.items():
        assert (after / name).read_bytes() == raw
    metadata = json.loads((output / "TOOLING_SOURCE.json").read_bytes())
    assert metadata["files"]["deleted.txt"] == {"kind": "deleted"}
    assert metadata["files"]["link"] == {
        "kind": "symlink", "target": "../external-target-is-not-read"}
    assert b"GIT binary patch" in (output / "FINAL_DIFF.patch").read_bytes()
    assert b"changed outside" in (output / "INDEX_DIFF.patch").read_bytes()
    execution = json.loads((output / "EXECUTION.json").read_bytes())
    assert execution["status"] == "incomplete"
    assert execution["original_exception"]["type"] == type(original).__name__
    assert execution["preservation_errors"] == []
    return dict(control="child-failure" if code else "outside-root-guard",
        exit_code=code, changed_paths=metadata["changed_paths"], passed=True)

def timeout_control(subject, root):
    repo, output = fixture(root)
    # Both children share the session owned by run_process. The delayed write
    # would happen after its timeout if killing only the direct child leaked it.
    descendant = """
from pathlib import Path
import os, time
Path("descendant.pid").write_text(str(os.getpid()))
print("descendant ready", flush=True)
time.sleep(2)
Path("late-write").write_text("leaked descendant")
print("late descendant write", flush=True)
"""
    leader = """
from pathlib import Path
import os, subprocess, sys, time
Path("leader.pid").write_text(str(os.getpid()))
subprocess.Popen([sys.executable, "-c", sys.argv[1]])
time.sleep(20)
"""
    log = output / "actual-timeout.log"
    started = time.perf_counter()
    with log.open("xb") as stream:
        code = subject.run_process(
            [sys.executable, "-c", leader, descendant], repo, stream, 1)
    assert code == 124
    assert (repo / "descendant.pid").is_file(), "descendant never started"
    pids = [int((repo / name).read_text())
        for name in ("leader.pid", "descendant.pid")]
    sealed_log = log.read_bytes()
    time.sleep(2.2)
    assert not (repo / "late-write").exists(), "descendant survived timeout"
    assert log.read_bytes() == sealed_log, "log changed after timeout returned"
    states = {}
    for pid in pids:
        probe = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)],
            capture_output=True, text=True, check=False)
        assert probe.returncode in (0, 1), probe.stderr
        state = probe.stdout.strip()
        assert not state or all(line.strip().startswith("Z")
            for line in state.splitlines()), "owned process still executing"
        states[str(pid)] = state or "absent"
    seal(subject, repo, output, RuntimeError("actual timeout: 124"))
    return dict(control="timeout-process-group", passed=True, exit_code=code,
        processes=states, wall_seconds=time.perf_counter()-started,
        sealed_log_sha256=hashlib.sha256(sealed_log).hexdigest())

def preservation_failure_control(subject, root, original):
    repo, output = fixture(root)
    # A regular file at this directory path gives a real deterministic I/O
    # failure even for privileged users; no monkeypatch or permission assumption.
    (output / "SOURCE_AFTER_TOOLS").write_text("force mkdir failure")
    if original is not None:
        seal(subject, repo, output, original)
    else:
        try:
            seal(subject, repo, output)
        except RuntimeError as caught:
            assert str(caught).startswith("evidence preservation failed:")
        else:
            raise AssertionError("successful commands hid preservation failure")
    execution = json.loads((output / "EXECUTION.json").read_bytes())
    assert execution["status"] == "incomplete"
    assert execution["preservation_errors"][0]["stage"] == "source"
    assert (output / "MANIFEST.json").is_file()
    return dict(control="preservation-failure-with-" +
        ("primary" if original is not None else "success"), passed=True)

def main(output):
    output.mkdir(parents=True, exist_ok=False)
    subject, source = load_subject()
    results = []
    try:
        results.append(mutation_control(subject, output / "failure", 23))
        results.append(mutation_control(subject, output / "guard", 0))
        results.append(timeout_control(subject, output / "timeout"))
        results.append(preservation_failure_control(subject,
            output / "secondary", ValueError("original guard exception")))
        results.append(preservation_failure_control(subject, output / "primary", None))
    finally:
        subject.save(output / "CONTROLS.json", dict(
            subject_git_head=git(source.parents[2], "rev-parse", "HEAD").decode().strip(),
            subject_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            controls_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            native_package_tests_run=False, results=results))
    print(json.dumps(results), flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args().output.resolve())

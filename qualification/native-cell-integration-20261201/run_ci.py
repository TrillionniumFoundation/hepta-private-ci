"""Qualify the combined original Cell/runtime packages on one exact source."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time
import traceback

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


PACKAGE_ROOTS = {
    "codex-hepta-neuron": "codex-rs/hepta-neuron",
    "codex-hepta-agentd": "codex-rs/hepta-agentd",
    "codex-skills-extension": "codex-rs/ext/skills",
    "codex-utils-pty": "codex-rs/utils/pty",
    "codex-http-client": "codex-rs/http-client",
}

def run_process(argv, cwd, stream, timeout):
    """Wait for one owned process group; stop it before sealing a timed-out log."""
    def interrupted(signum, _frame):
        raise SystemExit(128 + signum)

    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        process = subprocess.Popen(argv, cwd=cwd, stdout=stream,
            stderr=subprocess.STDOUT, start_new_session=True)
        try:
            return process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            return 124
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            raise
    finally:
        signal.signal(signal.SIGTERM, previous)

def changed_sources(repo):
    tracked = subprocess.check_output(
        ["git", "diff", "--name-only", "-z", "HEAD"], cwd=repo, text=True)
    untracked = subprocess.check_output(
        ["git", "ls-files", "--others", "--exclude-standard", "-z"],
        cwd=repo, text=True)
    return sorted(set(filter(None, (tracked + untracked).split("\0"))))

def validate_changed_scope(repo):
    changed = changed_sources(repo)
    owned_roots = tuple(path + "/" for path in PACKAGE_ROOTS.values())
    if any(not path.startswith(owned_roots) for path in changed):
        raise ValueError("tooling changed a package outside this qualification")
    return changed

def preserve_sources(repo, root):
    # HEAD includes staged and unstaged source changes. Retain the index
    # independently, and copy untracked source as well as tracked mutations.
    (root / "FINAL_DIFF.patch").write_bytes(subprocess.check_output(
        ["git", "diff", "--binary", "HEAD"], cwd=repo))
    (root / "INDEX_DIFF.patch").write_bytes(subprocess.check_output(
        ["git", "diff", "--cached", "--binary"], cwd=repo))
    changed = changed_sources(repo)
    save(root / "CHANGED_PATHS.json", changed)
    post = root / "SOURCE_AFTER_TOOLS"
    post.mkdir()
    records = {}
    for path in changed:
        source = repo / path
        if source.is_symlink():
            records[path] = dict(kind="symlink", target=os.readlink(source))
        elif not source.exists():
            records[path] = dict(kind="deleted")
        else:
            if not source.resolve().is_relative_to(repo.resolve()):
                raise ValueError("changed source escapes repository: " + path)
            raw = source.read_bytes()
            target = post / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            records[path] = dict(kind="file", bytes=len(raw), sha256=sha(raw))
    save(root / "TOOLING_SOURCE.json", dict(changed_paths=changed, files=records,
        source_unchanged=not changed, tests_after_fix_or_format=False,
        policy="Retain all actual changes, including outside roots, before failure propagation."))

def seal_evidence(repo, root, status, commands, tick, scope=None):
    # A preservation failure must never replace the original command/guard
    # exception. If commands succeeded, failed preservation still fails the gate.
    primary = sys.exc_info()
    errors = []
    def attempt(stage, operation):
        try:
            operation()
        except Exception as error:
            errors.append(dict(stage=stage, type=type(error).__name__, message=str(error)))
            print("EVIDENCE_PRESERVATION_ERROR " + json.dumps(errors[-1]), file=sys.stderr)

    attempt("source", lambda: preserve_sources(repo, root))
    attempt("execution", lambda: save(root / "EXECUTION.json", dict(
        status="incomplete" if errors or primary[0] else status, commands=commands,
        complete_wall_seconds=time.perf_counter()-tick,
        original_exception=None if not primary[0] else dict(
            type=primary[0].__name__, message=str(primary[1]),
            traceback="".join(traceback.format_exception(*primary))),
        preservation_errors=errors,
        scope=scope or "complete original tests of five changed packages on the combined exact source; zero retries; no test-specific deadline changes; wrapper CPU is not a billable ownership proof")))
    attempt("manifest", lambda: save(root / "MANIFEST.json", {
        str(path.relative_to(root)): dict(bytes=path.stat().st_size, sha256=sha(path.read_bytes()))
        for path in sorted(root.rglob("*")) if path.is_file()}))
    if errors and primary[0] is None:
        raise RuntimeError("evidence preservation failed: " + json.dumps(errors))

def run(args):
    repo = Path(__file__).resolve().parents[2]
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    logs = root / "logs"
    logs.mkdir()
    commands = []
    tick = time.perf_counter()
    status = "incomplete"
    def command(name, argv):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        started = time.perf_counter()
        with (logs / (name + ".log")).open("xb") as stream:
            code = run_process(argv, repo / "codex-rs", stream, 2700)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record = dict(name=name, argv=argv, exit_code=code,
            wall_seconds=time.perf_counter()-started,
            child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)
        commands.append(record)
        save(logs / (name + ".json"), record)
        print(json.dumps(record), flush=True)
        print((logs / (name + ".log")).read_text(errors="replace")[-16000:], flush=True)
        if code:
            raise RuntimeError("command failed: " + name)
    try:
        packages = list(PACKAGE_ROOTS)
        paths = subprocess.check_output(["git", "ls-files", "AGENTS.md", "justfile",
            "scripts/just-shell.py", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
            *PACKAGE_ROOTS.values()], cwd=repo, text=True).splitlines()
        source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        if os.environ.get("EXPECTED_SOURCE") != source:
            raise ValueError("exact source head differs")
        if subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True):
            raise ValueError("initial source is not clean")
        save(root / "SOURCE.json", dict(commit=source,
            tree=subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=repo, text=True).strip(),
            files={path: sha((repo / path).read_bytes()) for path in paths if (repo / path).is_file()},
            platform=platform.platform(), machine=platform.machine(), python=sys.version,
            packages=packages, test_threads=2, retries=0,
            composition=json.loads(Path(__file__).with_name("COMPOSITION.json").read_bytes())))
        selectors = [flag for package in packages for flag in ("-p", package)]
        command("combined-original-packages", ["just", "test", "--locked", *selectors,
                  "--test-threads", "2", "--retries", "0"])
        command("scoped-fix", ["just", "fix", *selectors])
        command("final-format", ["just", "fmt", "--base",
                                 "b738c187016371a60165fdf82ca2a57112f5082a"])
        command("diff-check", ["git", "diff", "--check"])
        validate_changed_scope(repo)
        status = "completed"
    finally:
        seal_evidence(repo, root, status, commands, tick)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())

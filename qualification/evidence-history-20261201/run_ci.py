"""Qualify actual bounded-history admission on exact native source."""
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

BASE = "b738c187016371a60165fdf82ca2a57112f5082a"
TARGETS = [
    "codex-rs/hepta-evidence/src/qualification.rs",
    "codex-rs/hepta-evidence/src/qualification_tests.rs",
]

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")

def run(args):
    repo = Path(__file__).resolve().parents[2]
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    logs = root / "logs"
    logs.mkdir()
    source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    if os.environ.get("EXPECTED_SOURCE") != source:
        raise ValueError("exact source head differs")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True):
        raise ValueError("initial source is not clean")
    paths = subprocess.check_output(
        ["git", "ls-files", "codex-rs/hepta-evidence", "codex-rs/Cargo.toml",
         "codex-rs/Cargo.lock", "codex-rs/rust-toolchain.toml", "justfile"],
        cwd=repo, text=True).splitlines()
    initial = {path: (repo / path).read_bytes() for path in TARGETS}
    for path, raw in initial.items():
        (root / ("SOURCE_BEFORE_" + Path(path).name)).write_bytes(raw)
    save(root / "SOURCE.json", dict(commit=source,
        tree=subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=repo, text=True).strip(),
        files={path: sha((repo / path).read_bytes()) for path in paths},
        platform=platform.platform(), machine=platform.machine(), python=sys.version,
        rustc=subprocess.check_output(["rustc", "--version", "--verbose"], text=True),
        original_failure_run=46528128980, original_failure_job=142275791583,
        original_bazel_timeout_seconds=300,
        unchanged_test_limits=True, build_inclusive_command_timeout_seconds=1500))
    commands = []
    tick = time.perf_counter()
    status = "incomplete"

    def command(name, argv):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        started = time.perf_counter()
        logfile = logs / (name + ".log")
        with logfile.open("xb") as stream:
            try:
                code = subprocess.run(argv, cwd=repo / "codex-rs",
                    stdout=stream, stderr=subprocess.STDOUT, timeout=1500).returncode
            except subprocess.TimeoutExpired:
                code = 124
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record = dict(name=name, argv=argv, exit_code=code,
            wall_seconds=time.perf_counter()-started,
            child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
            log_bytes=logfile.stat().st_size, log_sha256=sha(logfile.read_bytes()))
        commands.append(record)
        save(logs / (name + ".json"), record)
        print(json.dumps(record), flush=True)
        print(logfile.read_text(errors="replace")[-18000:], flush=True)
        if code:
            raise RuntimeError("command failed: " + name)

    try:
        command("evidence-tests", ["just", "test", "--locked", "-p",
                                   "codex-hepta-evidence", "--retries", "0"])
        command("scoped-fix", ["just", "fix", "-p", "codex-hepta-evidence", "--locked"])
        command("final-format", ["just", "fmt", "--base", BASE])
        command("diff-check", ["git", "diff", "--check"])
        changed = subprocess.check_output(["git", "diff", "--name-only"],
                                          cwd=repo, text=True).splitlines()
        if any(path not in TARGETS for path in changed):
            raise ValueError("unexpected tooling source change")
        for path in TARGETS:
            raw = (repo / path).read_bytes()
            (root / ("SOURCE_AFTER_" + Path(path).name)).write_bytes(raw)
            print("FORMAT_SOURCE " + json.dumps(dict(path=path, content=raw.decode())), flush=True)
        save(root / "TOOLING_SOURCE.json", dict(changed_paths=changed,
            source_after_sha256={path: sha((repo / path).read_bytes()) for path in TARGETS},
            tests_after_fix_or_format=False))
        status = "completed"
    finally:
        (root / "FINAL_DIFF.patch").write_bytes(
            subprocess.check_output(["git", "diff", "--binary"], cwd=repo))
        save(root / "EXECUTION.json", dict(status=status, commands=commands,
            complete_wall_seconds=time.perf_counter()-tick,
            scope="original native evidence package, including real 512/513 admission and live corruption; no changed test timeout; distinct from full Bazel job"))
        save(root / "MANIFEST.json", {str(path.relative_to(root)):
             dict(bytes=path.stat().st_size, sha256=sha(path.read_bytes()))
             for path in sorted(root.rglob("*")) if path.is_file()})

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())

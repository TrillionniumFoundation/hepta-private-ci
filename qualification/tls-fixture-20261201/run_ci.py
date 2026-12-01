"""Run the unchanged HTTP-client tests on exact source, then the required tooling."""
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
    target = "codex-rs/http-client/tests/ca_env.rs"
    initial = (repo / target).read_bytes()
    source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    if os.environ.get("EXPECTED_SOURCE") != source:
        raise ValueError("exact source head differs")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True):
        raise ValueError("initial source is not clean")
    save(root / "SOURCE.json", dict(commit=source,
        tree=subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=repo, text=True).strip(),
        source_sha256=sha(initial), platform=platform.platform(), machine=platform.machine(),
        python=sys.version, original_failure_run=46528128980, original_failure_job=142275791583,
        timeout_seconds_unchanged=5))
    (root / "SOURCE_BEFORE.rs").write_bytes(initial)
    commands = []
    tick = time.perf_counter()
    status = "incomplete"
    def command(name, argv):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        started = time.perf_counter()
        with (logs / (name + ".log")).open("xb") as stream:
            try:
                code = subprocess.run(argv, cwd=repo / "codex-rs",
                    stdout=stream, stderr=subprocess.STDOUT, timeout=1500).returncode
            except subprocess.TimeoutExpired:
                code = 124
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
        command("http-client-tests", ["just", "test", "--locked", "-p",
                                      "codex-http-client", "--retries", "0"])
        command("scoped-fix", ["just", "fix", "-p", "codex-http-client"])
        command("final-format", ["just", "fmt", "--base",
                                 "b738c187016371a60165fdf82ca2a57112f5082a"])
        command("diff-check", ["git", "diff", "--check"])
        changed = subprocess.check_output(["git", "diff", "--name-only"],
                                          cwd=repo, text=True).splitlines()
        if any(path != target for path in changed):
            raise ValueError("unexpected tooling source change")
        (root / "SOURCE_AFTER.rs").write_bytes((repo / target).read_bytes())
        (root / "FINAL_DIFF.patch").write_bytes(
            subprocess.check_output(["git", "diff"], cwd=repo))
        save(root / "TOOLING_SOURCE.json", dict(changed_paths=changed,
            source_after_sha256=sha((repo / target).read_bytes()),
            source_unchanged=(repo / target).read_bytes() == initial,
            tests_after_fix_or_format=False))
        print("FORMAT_SOURCE " + json.dumps(dict(path=target,
              content=(repo / target).read_text())), flush=True)
        status = "completed"
    finally:
        save(root / "EXECUTION.json", dict(status=status, commands=commands,
            complete_wall_seconds=time.perf_counter()-tick,
            scope="actual HTTP-client native package tests; no retries or timeout increase"))
        save(root / "MANIFEST.json", {str(path.relative_to(root)):
             dict(bytes=path.stat().st_size, sha256=sha(path.read_bytes()))
             for path in sorted(root.rglob("*")) if path.is_file()})

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())

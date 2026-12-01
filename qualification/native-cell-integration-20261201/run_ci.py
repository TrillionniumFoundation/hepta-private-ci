"""Qualify the combined original Cell/runtime packages on one exact source."""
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
    packages = ["codex-hepta-neuron", "codex-hepta-agentd", "codex-skills",
                "codex-utils-pty", "codex-http-client"]
    paths = subprocess.check_output(["git", "ls-files", "AGENTS.md", "justfile",
        "scripts/just-shell.py", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
        "codex-rs/hepta-neuron", "codex-rs/hepta-agentd", "codex-rs/skills",
        "codex-rs/utils/pty", "codex-rs/http-client"], cwd=repo, text=True).splitlines()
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
    commands = []
    tick = time.perf_counter()
    status = "incomplete"
    def command(name, argv):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        started = time.perf_counter()
        with (logs / (name + ".log")).open("xb") as stream:
            try:
                code = subprocess.run(argv, cwd=repo / "codex-rs",
                    stdout=stream, stderr=subprocess.STDOUT, timeout=2700).returncode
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
        selectors = [flag for package in packages for flag in ("-p", package)]
        command("combined-original-packages", ["just", "test", "--locked", *selectors,
                  "--test-threads", "2", "--retries", "0"])
        command("scoped-fix", ["just", "fix", *selectors])
        command("final-format", ["just", "fmt", "--base",
                                 "b738c187016371a60165fdf82ca2a57112f5082a"])
        command("diff-check", ["git", "diff", "--check"])
        changed = subprocess.check_output(["git", "diff", "--name-only"],
                                          cwd=repo, text=True).splitlines()
        owned_roots = ("codex-rs/hepta-neuron/", "codex-rs/hepta-agentd/",
                       "codex-rs/skills/", "codex-rs/utils/pty/", "codex-rs/http-client/")
        if any(not path.startswith(owned_roots) for path in changed):
            raise ValueError("tooling changed a package outside this qualification")
        post = root / "SOURCE_AFTER_TOOLS"
        post.mkdir()
        for path in changed:
            target = post / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((repo / path).read_bytes())
        (root / "FINAL_DIFF.patch").write_bytes(
            subprocess.check_output(["git", "diff"], cwd=repo))
        save(root / "TOOLING_SOURCE.json", dict(changed_paths=changed,
            post_sha256={path: sha((repo / path).read_bytes()) for path in changed},
            source_unchanged=not changed, tests_after_fix_or_format=False,
            policy="Retain every formatter/Clippy change, including pre-existing source; no silent cleanup."))
        status = "completed"
    finally:
        save(root / "EXECUTION.json", dict(status=status, commands=commands,
            complete_wall_seconds=time.perf_counter()-tick,
            scope="complete original tests of five changed packages on the combined exact source; zero retries; no test-specific deadline changes; wrapper CPU is not a billable ownership proof"))
        save(root / "MANIFEST.json", {str(path.relative_to(root)):
             dict(bytes=path.stat().st_size, sha256=sha(path.read_bytes()))
             for path in sorted(root.rglob("*")) if path.is_file()})

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())

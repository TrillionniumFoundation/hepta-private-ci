"""Reproduce the ancestor-marker fixture failure, then qualify its focused fix."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import time

BASE = "b738c187016371a60165fdf82ca2a57112f5082a"
RELATIVE = "codex-rs/ext/skills/src/host_roots_tests.rs"
OLD_BLOB = "fee6c1a0398c0f9bacbb60853e20786e804a3271"
TEST = "host_roots::tests::repo_ancestry_without_project_marker_does_not_walk_parents"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")

def main(output):
    repo = Path(__file__).resolve().parents[2]
    output.mkdir(parents=True, exist_ok=False)
    owned = output / "owned-temp-ancestor"
    owned.mkdir()
    (owned / ".git").write_text("gitdir: owned-test-marker-only\n")
    source = repo / RELATIVE
    fixed = source.read_bytes()
    baseline = repo / "qualification-baseline-source"
    observed = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=baseline, text=True).strip()
    if observed != BASE:
        raise RuntimeError("baseline checkout identity differs")
    old = (baseline / RELATIVE).read_bytes()
    old_blob = hashlib.sha1(b"blob " + str(len(old)).encode() + b"\0" + old).hexdigest()
    if old_blob != OLD_BLOB:
        raise RuntimeError("original source differs from pinned Git blob")
    (output / "SOURCE_FIXED.rs").write_bytes(fixed)
    (output / "SOURCE_BASELINE.rs").write_bytes(old)
    env = dict(os.environ, TMPDIR=str(owned), CARGO_TERM_COLOR="never")
    commands = []
    save(output / "SOURCE.json", {
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip(),
        "tree": subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=repo, text=True).strip(),
        "baseline_commit": BASE, "baseline_git_blob": OLD_BLOB,
        "baseline_sha256": sha(old), "fixed_before_tools_sha256": sha(fixed),
        "production_host_roots_sha256": sha((repo / "codex-rs/ext/skills/src/host_roots.rs").read_bytes()),
        "runner_sha256": sha(Path(__file__).read_bytes()),
        "temp_ancestor": str(owned), "original_assertion_unchanged": True
    })
    def command(name, argv):
        tick = time.perf_counter()
        cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
        log = output / (name + ".log")
        with log.open("xb") as stream:
            try:
                code = subprocess.run(argv, cwd=repo / "codex-rs", env=env,
                                      stdout=stream, stderr=subprocess.STDOUT, timeout=1200).returncode
            except subprocess.TimeoutExpired:
                code = 124
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record = dict(name=name, argv=argv, exit_code=code,
                      wall_seconds=time.perf_counter() - tick,
                      child_cpu_seconds=after.ru_utime + after.ru_stime - cpu.ru_utime - cpu.ru_stime)
        commands.append(record)
        save(output / (name + ".json"), record)
        contents = log.read_text(errors="replace")
        print(json.dumps(record), flush=True)
        print(contents[-7000:], flush=True)
        return code, contents
    status = "incomplete"
    try:
        source.write_bytes(old)
        code, log = command("baseline-negative", [
            "just", "test", "--locked", "-p", "codex-skills-extension",
            "--retries", "0", "-E", "test(" + TEST + ")"])
        if code in (0, 124) or not re.search(r"FAIL[^\n]*" + re.escape(TEST), log):
            raise RuntimeError("baseline did not reproduce the exact runtime assertion failure")
        if "outer/.agents/skills" not in log or "outer/nested/inner/.agents/skills" not in log:
            raise RuntimeError("baseline failure did not show the observed extra ancestor root")
        source.write_bytes(fixed)
        code, _ = command("fixed-complete-crate", [
            "just", "test", "--locked", "-p", "codex-skills-extension", "--retries", "0"])
        if code:
            raise RuntimeError("fixed crate tests failed")
        code, _ = command("scoped-fix", ["just", "fix", "-p", "codex-skills-extension"])
        if code:
            raise RuntimeError("scoped fix failed")
        code, _ = command("final-format", ["just", "fmt", "--base", "HEAD^"])
        if code:
            raise RuntimeError("final format failed")
        changed = subprocess.check_output(["git", "diff", "--name-only"], cwd=repo, text=True).splitlines()
        if any(p.endswith(".rs") and p != RELATIVE for p in changed):
            raise RuntimeError("fix/format changed production or unrelated Rust source")
        # Repository instructions require no test rerun after fix/format.
        status = "completed"
    finally:
        if source.read_bytes() == old:
            source.write_bytes(fixed)
        (output / "SOURCE_AFTER_TOOLS.rs").write_bytes(source.read_bytes())
        (output / "FINAL_DIFF.patch").write_bytes(subprocess.check_output(["git", "diff", "--binary"], cwd=repo))
        changed = subprocess.check_output(["git", "diff", "--name-only"], cwd=repo, text=True).splitlines()
        save(output / "EXECUTION.json", dict(status=status, commands=commands,
             tests_after_fix_or_format=False, changed_paths=changed,
             production_code_changed=any(p.endswith(".rs") and p != RELATIVE for p in changed),
             fixed_after_tools_sha256=sha(source.read_bytes())))
        save(output / "MANIFEST.json", {str(p.relative_to(output)): dict(bytes=p.stat().st_size, sha256=sha(p.read_bytes()))
             for p in sorted(output.rglob("*")) if p.is_file() and not p.is_relative_to(owned)})
        print("FORMAT_SOURCE " + json.dumps(dict(path=RELATIVE, content=source.read_text())), flush=True)
        print(json.dumps(dict(status=status, evidence=str(output))), flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args().output.resolve())

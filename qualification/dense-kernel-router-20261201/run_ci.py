"""Qualify the exact integer-kernel router and preserve every cost and outcome."""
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
import urllib.request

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
    logs, inputs = root / "logs", root / "inputs"
    logs.mkdir()
    inputs.mkdir()
    started = time.perf_counter()
    env = dict(os.environ, CARGO_TERM_COLOR="never")
    paths = subprocess.check_output(["git", "ls-files", "codex-rs/hepta-neuron",
        "qualification/dense-kernel-router-20261201", "qualification/dense-retention-20261130/run_public_digits.py",
        ".github/workflows/hepta-native-kernel-router-research.yml", "codex-rs/Cargo.toml",
        "codex-rs/Cargo.lock", "justfile"], cwd=repo, text=True).splitlines()
    save(root / "SOURCE.json", dict(
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip(),
        tree=subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=repo, text=True).strip(),
        files={p: sha((repo / p).read_bytes()) for p in paths if (repo / p).is_file()},
        platform=platform.platform(), python=sys.version, authority="DENY_ALL",
        workflow_run=os.environ.get("GITHUB_RUN_ID"), workflow_attempt=os.environ.get("GITHUB_RUN_ATTEMPT")))
    commands = []
    status = "incomplete"
    def command(name, argv, cwd=repo, timeout=1200):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        tick = time.perf_counter()
        log = logs / (name + ".log")
        with log.open("xb") as stream:
            try:
                code = subprocess.run(list(map(str, argv)), cwd=cwd, env=env, stdout=stream,
                                      stderr=subprocess.STDOUT, timeout=timeout).returncode
            except subprocess.TimeoutExpired:
                code = 124
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record = dict(name=name, argv=list(map(str, argv)), cwd=str(cwd), exit_code=code,
            wall_seconds=time.perf_counter()-tick,
            child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)
        commands.append(record)
        save(logs / (name + ".json"), record)
        print(json.dumps(record), flush=True)
        print(log.read_text(errors="replace")[-7000:], flush=True)
        if code:
            raise RuntimeError("command failed: " + name)
    try:
        command("native-tests", ["just", "test", "--locked", "-p", "codex-hepta-neuron",
                                 "--retries", "0"], repo / "codex-rs")
        command("encoder-tests", ["just", "test", "--locked", "-p", "codex-hepta-neuron",
                                  "--example", "digits_kernel_router", "--retries", "0"], repo / "codex-rs")
        command("release-build", ["cargo", "build", "--locked", "--release", "-p", "codex-hepta-neuron",
                                 "--example", "digits_head_compare", "--example", "digits_retention",
                                 "--example", "digits_kernel_router"], repo / "codex-rs")
        tick = time.perf_counter()
        url = "https://raw.githubusercontent.com/scikit-learn/scikit-learn/1.8.0/sklearn/datasets/data/digits.csv.gz"
        with urllib.request.urlopen(url, timeout=60) as response:
            raw = response.read(1_048_577)
            final_url = response.url
        pin = "09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22"
        if len(raw) != 57523 or sha(raw) != pin:
            raise ValueError("fixed public source identity")
        source = inputs / "digits.csv.gz"
        source.write_bytes(raw)
        save(inputs / "DOWNLOAD.json", dict(requested_url=url, final_url=final_url,
            sha256=pin, bytes=len(raw), wall_seconds=time.perf_counter()-tick))
        (inputs / "CITATION.txt").write_text("E. Alpaydin and C. Kaynak (1998), Optical Recognition of Handwritten Digits, UCI, DOI 10.24432/C50P49, CC BY 4.0. The pinned scikit-learn file is the already observed 1797-row UCI test source. The separate 3823-row source is not downloaded or scored here.\n")
        binaries = repo / "codex-rs/target/release/examples"
        save(root / "BINARIES.json", {name: sha((binaries / name).read_bytes())
             for name in ("digits_head_compare", "digits_retention", "digits_kernel_router")})
        command("router-study", [sys.executable, Path(__file__).with_name("run_kernel_router.py"),
            "--compare", binaries / "digits_head_compare", "--retained", binaries / "digits_retention",
            "--router", binaries / "digits_kernel_router", "--source-gzip", source,
            "--output", root / "router-study"], timeout=900)
        observed = json.loads((root / "router-study/RESULT.json").read_bytes())
        save(root / "OUTCOME.json", dict(execution_complete=True,
            development_gate_passed=observed["development_gate_passed"],
            eligible_count=len(observed["selection"]["eligible_names"]),
            selected=observed["selection"]["selected"],
            final_scored=False, adoption=False, reward=False,
            scope="training-only integer kernel and native closed-form routing; adaptive development, no sparse-speed or general BP replacement claim"))
        command("scoped-fix", ["just", "fix", "-p", "codex-hepta-neuron"], repo / "codex-rs")
        command("final-format", ["just", "fmt", "--base", "6c268010bb34198b89723f32738c968ea856de3e"], repo / "codex-rs")
        command("diff-check", ["git", "diff", "--check"])
        changed = subprocess.check_output(["git", "diff", "--name-only"], cwd=repo, text=True).splitlines()
        owned = ("codex-rs/hepta-neuron/examples/digits_kernel_router.rs",
                 "codex-rs/hepta-neuron/examples/digits_kernel_router/encoder.rs",
                 "codex-rs/hepta-neuron/examples/digits_kernel_router/encoder_tests.rs")
        if any(path not in owned for path in changed):
            raise ValueError("tooling changed unexpected source")
        post = root / "SOURCE_AFTER_TOOLS"
        post.mkdir()
        for path in owned:
            (post / Path(path).name).write_bytes((repo / path).read_bytes())
        (root / "FINAL_DIFF.patch").write_bytes(subprocess.check_output(["git", "diff"], cwd=repo))
        print("FORMAT_SOURCES " + json.dumps(
            {path: (repo / path).read_text() for path in owned}), flush=True)
        status = "completed"
    finally:
        save(root / "EXECUTION.json", dict(status=status, commands=commands,
             complete_wall_seconds=time.perf_counter()-started, tests_after_fix_or_format=False,
             cost_note="Wrapper CPU for router-study already contains its synchronous native children; do not sum nested levels twice."))
        save(root / "MANIFEST.json", {str(p.relative_to(root)): dict(bytes=p.stat().st_size, sha256=sha(p.read_bytes()))
             for p in sorted(root.rglob("*")) if p.is_file()})
        print(json.dumps(dict(status=status, manifest_sha256=sha((root / "MANIFEST.json").read_bytes()))), flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())

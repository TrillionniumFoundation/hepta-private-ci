"""Run actual calibrated-profile fixture controls in the original workspace."""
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

BASE = "97b111fb99570a0beacf8af9677d5db491fb956c"
PINS = {
    "codex-rs/hepta-neuron/examples/digits_kernel_router.rs": "e3ca3fcce117868401089b31e371b29f9a934955ebb8a6f3ccbaa30c750ed648",
    "codex-rs/hepta-neuron/examples/digits_kernel_router/calibrated_tests.rs": "57ea3b9e32400500900fdab8a881d61a6597d750292dab5defd1f2a0fc444d81"
}
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    logs = output / "logs"
    logs.mkdir()
    started = time.perf_counter()
    commands = []
    env = dict(os.environ, CARGO_TERM_COLOR="never")
    source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    if source != os.environ["EXPECTED_SOURCE"]:
        raise ValueError("exact CI source commit")
    subprocess.run(["git", "merge-base", "--is-ancestor", BASE, "HEAD"], cwd=repo, check=True)
    subprocess.run(["git", "diff", "--exit-code"], cwd=repo, check=True)
    subprocess.run(["git", "diff", "--cached", "--exit-code"], cwd=repo, check=True)
    for name, expected in PINS.items():
        if sha((repo / name).read_bytes()) != expected:
            raise ValueError("native source pin: " + name)
    paths = subprocess.check_output(["git", "ls-files", "codex-rs/hepta-neuron",
        "codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "justfile",
        "qualification/dense-calibrated-router-20261201", "qualification/calibrated-native-controls-20261201",
        ".github/workflows/hepta-calibrated-native-controls.yml"], cwd=repo, text=True).splitlines()
    save(output / "SOURCE.json", dict(commit=source,
        tree=subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=repo, text=True).strip(),
        platform=platform.platform(), python=sys.version,
        files={path:sha((repo / path).read_bytes()) for path in paths},
        native_base=BASE, authority="DENY_ALL"))
    before = output / "SOURCE_BEFORE_TOOLS"
    before.mkdir()
    for name in PINS:
        (before / Path(name).name).write_bytes((repo / name).read_bytes())
    def command(name, argv, cwd=repo, expected_exit=0, reason=None):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        tick = time.perf_counter()
        process = subprocess.Popen(list(map(str, argv)), cwd=cwd, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            captured, _ = process.communicate(timeout=1200)
            code = process.returncode
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            captured, _ = process.communicate()
            code = 124
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        log = logs / (name + ".log")
        log.write_bytes(captured)
        record = dict(name=name, argv=list(map(str, argv)), cwd=str(cwd), exit_code=code,
                      expected_exit_code=expected_exit, wall_seconds=time.perf_counter()-tick,
                      child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)
        commands.append(record)
        save(logs / (name + ".json"), record)
        print(json.dumps(record), flush=True)
        print(log.read_text(errors="replace")[-7000:], flush=True)
        if code != expected_exit or (reason and reason not in log.read_text(errors="replace")):
            raise ValueError("specific command result: " + name)
        return captured.decode(errors="replace")
    status, error = "incomplete", None
    try:
        example = command("example-controls", ["just", "test", "--locked", "-p", "codex-hepta-neuron",
            "--example", "digits_kernel_router", "--retries", "0"], repo / "codex-rs")
        if "7 tests run: 7 passed, 0 skipped" not in example:
            raise ValueError("exact seven actual example controls")
        crate = command("crate-tests", ["just", "test", "--locked", "-p", "codex-hepta-neuron",
            "--retries", "0"], repo / "codex-rs")
        if "239 tests run: 239 passed, 0 skipped" not in crate:
            raise ValueError("exact original crate controls")
        command("release-build", ["cargo", "build", "--locked", "--release", "-p", "codex-hepta-neuron",
            "--example", "digits_kernel_router"], repo / "codex-rs")
        binary = repo / "codex-rs/target/release/examples/digits_kernel_router"
        save(output / "BINARY.json", dict(bytes=binary.stat().st_size, sha256=sha(binary.read_bytes())))
        for name, mode, threshold, reason in (
            ("old-command-nongrid", "predict", "-544627", "route outside frozen protocol"),
            ("new-command-out-of-range", "predict_calibrated", "16777217", "route outside calibrated protocol")):
            out = output / name
            command(name, [binary, mode, "missing-data", "missing-parent", "missing-child", "missing-router",
                           "missing-encoder", "full", threshold, "intact", out], expected_exit=1, reason=reason)
            if (out / "RESULT.json").exists():
                raise ValueError("refused CLI published RESULT")
        command("scoped-fix", ["just", "fix", "-p", "codex-hepta-neuron"], repo / "codex-rs")
        command("final-format", ["just", "fmt", "--base", BASE], repo / "codex-rs")
        command("diff-check", ["git", "diff", "--check"])
        changed = subprocess.check_output(["git", "diff", "--name-only"], cwd=repo, text=True).splitlines()
        if not set(changed) <= set(PINS):
            raise ValueError("tooling changed unexpected source")
        after = output / "SOURCE_AFTER_TOOLS"
        after.mkdir()
        for name in PINS:
            (after / Path(name).name).write_bytes((repo / name).read_bytes())
        save(output / "SOURCE_AFTER_TOOLS.json", {name:sha((repo / name).read_bytes()) for name in PINS})
        (output / "FINAL_DIFF.patch").write_bytes(subprocess.check_output(["git", "diff"], cwd=repo))
        print("FORMAT_SOURCES " + json.dumps({name:(repo / name).read_text() for name in PINS}), flush=True)
        status = "passed"
    except BaseException as caught:
        error = type(caught).__name__ + ": " + str(caught)
        raise
    finally:
        save(output / "EXECUTION.json", dict(status=status, error=error, commands=commands,
            complete_wall_seconds=time.perf_counter()-started, tests_after_fix_or_format=False,
            fixture_head_execution=True, public_data_read=False, public_models_executed=False,
            calibration_performed=False, final_source_read=False, authority="DENY_ALL"))
        save(output / "MANIFEST.json", {str(path.relative_to(output)):dict(bytes=path.stat().st_size,sha256=sha(path.read_bytes()))
            for path in sorted(output.rglob("*")) if path.is_file()})
        print(json.dumps(dict(status=status, manifest_sha256=sha((output / "MANIFEST.json").read_bytes()))), flush=True)
if __name__ == "__main__":
    main()

"""Build the original public Reader numeric entry in an explicit clean worktree.
Requires root's separate build_reader GO; never executes the Reader."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import os
from pathlib import Path
import resource
import subprocess
import time
import traceback
from custody import admit_go, admit_source, require, run_recorded, sha, write_bytes, write_json

def git(workspace, *arguments):
    result = subprocess.run(["git", "-C", str(workspace), *arguments],
                            capture_output=True, check=True)
    return result.stdout.decode().strip()

def main():
    started = time.perf_counter_ns()
    resources_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    parser.add_argument("--cargo", required=True, type=Path)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--execution-go", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    source = Path(__file__).resolve().parent
    frozen = admit_source(source, arguments.source_manifest)
    go = admit_go(arguments.execution_go, arguments.source_manifest, "build_reader")
    pins = json.loads((source / "REFERENCE_PINS.json").read_bytes())["reader"]
    workspace, target = arguments.workspace.resolve(), arguments.target_dir.resolve()
    require(workspace != source and source not in workspace.parents, "dedicated Reader worktree")
    require(git(workspace, "rev-parse", "HEAD") == pins["base_commit"] == go["reader_base_commit"],
            "exact Reader baseline commit")
    require(git(workspace, "status", "--porcelain", "--untracked-files=all") == "", "clean worktree")
    require(all(sha(workspace / path) == pin for path, pin in pins["source_files"].items()),
            "original Reader semantic source pins")
    output = arguments.output.resolve()
    require(output != source and source not in output.parents and workspace not in output.parents,
            "external create-only Reader build evidence")
    output.mkdir(parents=True, exist_ok=False)
    destination = workspace / "codex-rs/hepta-infer-worker-host/examples/learn_a1_reader_numeric.rs"
    destination.parent.mkdir(parents=True, exist_ok=True)
    write_bytes(destination, (source / "learn_a1_reader_numeric.rs").read_bytes())
    source_before = sha(destination)
    cargo_lock = sha(workspace / "codex-rs/Cargo.lock")
    report = {"schema": "hepta.learn.a1.reader-build.v1", "status": "FAIL",
              "source_manifest_sha256": sha(arguments.source_manifest),
              "base_commit": pins["base_commit"], "cargo_lock_sha256": cargo_lock,
              "example_sha256": source_before, "native_application_calls": 0, "reader_calls": 0}
    try:
        environment = dict(os.environ)
        environment.update(CARGO_BUILD_JOBS="1", RUSTUP_TOOLCHAIN="1.96.0",
                           CARGO_TARGET_DIR=str(target), RUST_MIN_STACK="8388608")
        command = [str(arguments.cargo), "build", "--locked", "-p", "codex-hepta-infer-worker-host",
                   "--example", "learn_a1_reader_numeric"]
        run_recorded(command, workspace / "codex-rs", output, "BUILD_READER", 1200, env=environment)
        executable = target / "debug/examples/learn_a1_reader_numeric"
        require(executable.is_file(), "actual new Reader executable")
        require(sha(destination) == source_before, "Reader entry drift during build")
        require(git(workspace, "rev-parse", "HEAD") == pins["base_commit"], "baseline drift")
        require(sha(workspace / "codex-rs/Cargo.lock") == cargo_lock, "locked dependency drift")
        expected_dirty = "?? codex-rs/hepta-infer-worker-host/examples/learn_a1_reader_numeric.rs"
        require(git(workspace, "status", "--porcelain", "--untracked-files=all") == expected_dirty,
                "unexpected worktree modification")
        require(all(sha(workspace / path) == pin for path, pin in pins["source_files"].items()),
                "original Reader semantic source changed")
        require(admit_source(source, arguments.source_manifest) == frozen, "A1 source changed")
        report.update(status="PASS", executable=str(executable), executable_sha256=sha(executable),
                      executable_bytes=executable.stat().st_size, cargo_sha256=sha(arguments.cargo))
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        report["wall_ns"] = time.perf_counter_ns() - started
        report["child_cpu_seconds"] = (usage.ru_utime + usage.ru_stime
                                      - resources_before.ru_utime - resources_before.ru_stime)
        report["child_peak_rss_bytes"] = usage.ru_maxrss * 1024
        report["coordinator_process_cpu_ns"] = time.process_time_ns()
        report["wall_scope"] = "main entry through receipt preparation; outer process includes startup/final fsync"
        write_json(output / "READER_BUILD_RESULT.json", report)
        print(json.dumps({"status": report["status"], "wall_ns": report["wall_ns"]}))

if __name__ == "__main__":
    main()

"""Build the unchanged A1 numeric entry on explicitly frozen published 555b.
The enclosing reviewed runner guards the full materialized tree; no Reader execution."""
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
    parser.add_argument("--baseline-manifest", required=True, type=Path)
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
    require(git(workspace, "rev-parse", "HEAD^{tree}") == pins["base_tree"] == go["reader_base_tree"],
            "exact published Reader baseline tree")
    expected_dirty = "?? codex-rs/hepta-infer-worker-host/examples/learn_a1_reader_numeric.rs"
    require(git(workspace, "status", "--porcelain", "--untracked-files=all") == expected_dirty,
            "only preinstalled original A1 example may differ from published tree")
    baseline_sha = sha(arguments.baseline_manifest)
    require(baseline_sha == go["materialized_baseline_sha256"], "full materialized tree inventory binding")
    profile = {"CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_PROFILE_TEST_DEBUG": "0"}
    require(go["reader_profile"] == profile, "explicit newly authorized build profile")
    require(all(sha(workspace / path) == pin for path, pin in pins["source_files"].items()),
            "original Reader semantic source pins")
    output = arguments.output.resolve()
    require(output != source and source not in output.parents and workspace not in output.parents,
            "external create-only Reader build evidence")
    output.mkdir(parents=True, exist_ok=False)
    destination = workspace / "codex-rs/hepta-infer-worker-host/examples/learn_a1_reader_numeric.rs"
    require(destination.is_file() and not destination.is_symlink()
            and destination.read_bytes() == (source / "learn_a1_reader_numeric.rs").read_bytes(),
            "preinstalled original numeric example bytes")
    source_before = sha(destination)
    cargo_lock = sha(workspace / "codex-rs/Cargo.lock")
    report = {"schema": "hepta.learn.a1.reader-build.v1", "status": "FAIL",
              "source_manifest_sha256": sha(arguments.source_manifest),
              "base_commit": pins["base_commit"], "base_tree": pins["base_tree"],
              "execution_go_sha256": sha(arguments.execution_go),
              "reader_source_pins": pins["source_files"], "execution_profile": profile,
              "materialized_baseline_sha256": baseline_sha, "cargo_lock_sha256": cargo_lock,
              "example_sha256": source_before, "native_application_calls": 0, "reader_calls": 0}
    try:
        environment = dict(os.environ)
        environment.update(CARGO_BUILD_JOBS="1", RUSTUP_TOOLCHAIN="1.96.0",
                           CARGO_TARGET_DIR=str(target), RUST_MIN_STACK="8388608")
        environment.update(profile)
        command = [str(arguments.cargo), "build", "--locked", "-p", "codex-hepta-infer-worker-host",
                   "--example", "learn_a1_reader_numeric", "--message-format=json-render-diagnostics"]
        run_recorded(command, workspace / "codex-rs", output, "BUILD_READER", 1200, env=environment)
        executable = target / "debug/examples/learn_a1_reader_numeric"
        require(executable.is_file(), "actual new Reader executable")
        messages_path = output / "BUILD_READER.stdout"
        require(messages_path.stat().st_size <= 67108864, "bounded retained Cargo artifact stream")
        messages = [json.loads(line) for line in messages_path.read_text().splitlines() if line]
        artifacts = [m for m in messages if m.get("reason") == "compiler-artifact"
                     and m["target"]["name"] == "learn_a1_reader_numeric"
                     and m["target"]["kind"] == ["example"]]
        require(len(artifacts) == 1, "one actual Cargo numeric-example artifact")
        artifact = artifacts[0]
        require(artifact["manifest_path"] == str(workspace / "codex-rs/hepta-infer-worker-host/Cargo.toml")
                and Path(artifact["target"]["src_path"]).resolve() == destination.resolve()
                and Path(artifact["executable"]).resolve() == executable.resolve(),
                "Cargo artifact belongs to this exact checkout and numeric entry")
        require(any(m.get("reason") == "build-finished" and m.get("success") is True for m in messages),
                "actual Cargo successful completion message")
        report["cargo_example_artifact"] = artifact
        report["cargo_artifact_fresh"] = artifact["fresh"]
        require(sha(destination) == source_before, "Reader entry drift during build")
        require(git(workspace, "rev-parse", "HEAD") == pins["base_commit"]
                and git(workspace, "rev-parse", "HEAD^{tree}") == pins["base_tree"], "baseline drift")
        require(sha(workspace / "codex-rs/Cargo.lock") == cargo_lock, "locked dependency drift")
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

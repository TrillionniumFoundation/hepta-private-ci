#!/usr/bin/env python3
"""Unpack a fixed combined Rust workspace and run its scoped qualification."""
import argparse, hashlib, json, os, resource, shutil, subprocess, time, zipfile
from pathlib import Path, PurePosixPath

def digest(data):
    return hashlib.sha256(data).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=Path(__file__).with_name("combined_sources.zip"))
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true", help="Fetch locked Rust dependencies first.")
    args = parser.parse_args()
    dest = args.dest.resolve()
    if dest.exists():
        raise SystemExit("Destination must not exist; previous runs are retained.")
    with zipfile.ZipFile(args.bundle) as archive:
        manifest_bytes = archive.read("REPLAY_MANIFEST.json")
        manifest = json.loads(manifest_bytes)
        if manifest["schema"] != "hepta.combined-rust-replay.v1":
            raise SystemExit("Unknown replay schema.")
        entries, members = manifest["files"], archive.namelist()
        if len(members) != len(set(members)) or set(members) != set(entries) | {"REPLAY_MANIFEST.json"}:
            raise SystemExit("Archive member registry differs.")
        payloads = {}
        for name, expected in entries.items():
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or str(path) != name:
                raise SystemExit("Non-canonical member path.")
            if expected.get("mode", 0o644) not in (0o644, 0o755):
                raise SystemExit("Unsupported source file mode.")
            data = archive.read(name)
            if len(data) != expected["bytes"] or digest(data) != expected["sha256"]:
                raise SystemExit("Source identity differs: " + name)
            payloads[name] = data
        commands = manifest["test_commands"]
        if not commands or any(command[:2] != ["just", "test"] for command in commands):
            raise SystemExit("Only frozen scoped just test commands are supported.")
    dest.mkdir(parents=True)
    for name, data in payloads.items():
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(entries[name].get("mode", 0o644))
    evidence = dest / "replay_evidence"
    evidence.mkdir()
    environment = dict(os.environ)
    environment["CARGO_TARGET_DIR"] = str(dest / "target")
    if manifest.get("rust_toolchain") != "1.96.0":
        raise SystemExit("Replay requires the frozen Rust 1.96.0 toolchain.")
    environment["RUSTUP_TOOLCHAIN"] = manifest["rust_toolchain"]
    fixture_names = {"HEPTA_TEMPORAL_FIXTURE_ROOT", "HEPTA_TEMPORAL_COLD_ROOT"}
    for name in fixture_names:
        environment.pop(name, None)
    fixture_environment = manifest.get("fixture_environment", {})
    if set(fixture_environment) != fixture_names or len(set(fixture_environment.values())) != 1:
        raise SystemExit("Live and cold gates require the same frozen fresh fixture root.")
    for name, relative in fixture_environment.items():
        path = PurePosixPath(relative)
        if (name not in {"HEPTA_TEMPORAL_FIXTURE_ROOT", "HEPTA_TEMPORAL_COLD_ROOT"}
                or path.is_absolute() or ".." in path.parts or str(path) != relative
                or not path.parts or path.parts[0] != "replay_evidence"):
            raise SystemExit("Invalid frozen fixture environment.")
        environment[name] = str(dest / relative)
    def fixture_pins():
        if "HEPTA_TEMPORAL_FIXTURE_ROOT" not in environment:
            return {}
        root = Path(environment["HEPTA_TEMPORAL_FIXTURE_ROOT"])
        return {str(p.relative_to(root)): {"bytes": p.stat().st_size, "sha256": digest(p.read_bytes())}
                for p in sorted(root.rglob("*")) if p.is_file()} if root.exists() else {}
    receipt = {
        "schema": "hepta.combined-rust-replay-result.v1",
        "bundle_sha256": digest(args.bundle.read_bytes()),
        "manifest_sha256": digest(manifest_bytes),
        "source_files": len(entries),
        "tool_paths": {n: shutil.which(n) for n in ["cargo", "rustc", "just", "cargo-nextest"]},
        "commands": [], "scope": manifest["scope"], "fixture_environment": fixture_environment,
    }
    receipt["tool_versions"] = {}
    for tool in ["cargo", "rustc", "just", "cargo-nextest"]:
        try:
            version_command = ["cargo", "nextest", "--version"] if tool == "cargo-nextest" else [tool, "--version"]
            observed = subprocess.run(version_command, cwd=dest / "codex-rs", env=environment,
                                      capture_output=True, text=True, check=False)
            receipt["tool_versions"][tool] = {
                "exit_code": observed.returncode, "stdout": observed.stdout, "stderr": observed.stderr,
            }
        except OSError as error:
            receipt["tool_versions"][tool] = {"launch_error": str(error)}
    calls = ([["cargo", "fetch", "--locked"]] if args.fetch else []) + commands
    expected_versions = manifest["expected_tool_version_prefixes"]
    mismatches = []
    for tool in ["cargo", "rustc", "just", "cargo-nextest"]:
        actual = receipt["tool_versions"][tool]
        prefix = expected_versions.get(tool)
        if (not prefix or actual.get("exit_code") != 0
                or not actual.get("stdout", "").startswith(prefix)):
            mismatches.append(tool)
    receipt["tool_version_mismatches"] = mismatches
    receipt["fixture_roots_are_identical"] = True
    exit_code = 2 if mismatches else 0
    for index, command in enumerate(calls if not mismatches else []):
        retained_before = fixture_pins()
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        started = time.perf_counter_ns()
        cwd = dest / ("codex-rs" if command[:2] == ["cargo", "fetch"] else ".")
        with (evidence / f"{index:02d}.stdout.txt").open("wb") as out, (evidence / f"{index:02d}.stderr.txt").open("wb") as err:
            launch_error = None
            try:
                run = subprocess.run(command, cwd=cwd, env=environment, stdout=out, stderr=err, check=False)
                code = run.returncode
            except OSError as error:
                launch_error, code = str(error), 127
                err.write((launch_error + "\n").encode())
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["commands"].append({
            "command": command, "exit_code": code, "launch_error": launch_error,
            "wall_nanos": time.perf_counter_ns() - started,
            "child_user_seconds": after.ru_utime - before.ru_utime,
            "child_system_seconds": after.ru_stime - before.ru_stime,
            "process_cumulative_max_rss_kib": after.ru_maxrss,
            "retained_fixtures_before": retained_before, "retained_fixtures_after": fixture_pins(),
        })
        junit_files = []
        for number, relative in enumerate(["target/nextest/local/junit.xml", "codex-rs/target/nextest/local/junit.xml"]):
            source = dest / relative
            if source.is_file():
                data = source.read_bytes()
                saved = evidence / f"{index:02d}.junit.{number}.xml"
                saved.write_bytes(data)
                junit_files.append({"observed_after_command": relative, "saved": saved.name,
                                    "bytes": len(data), "sha256": digest(data)})
        receipt["commands"][-1]["junit_observations"] = junit_files
        if code:
            exit_code = code
            break
    changed = [name for name, pin in entries.items()
               if not (dest / name).is_file() or digest((dest / name).read_bytes()) != pin["sha256"]]
    receipt["source_changes"] = changed
    receipt["exit_code"] = exit_code if exit_code else (1 if changed else 0)
    receipt["all_requested_gates_executed"] = (len(receipt["commands"]) == len(calls)
                                               and not any(x["launch_error"] for x in receipt["commands"]))
    (evidence / "REPLAY_RESULT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"result": str(evidence / "REPLAY_RESULT.json"), "exit_code": receipt["exit_code"],
                      "commands": len(receipt["commands"]), "source_changes": changed}))
    raise SystemExit(receipt["exit_code"])

if __name__ == "__main__":
    main()

"""Compile only the affected default-profile integration target; execute no test."""

import hashlib
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import time
import traceback


BASE = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586")
WORK = BASE / "native-paired-minimal-fixture-v1"
REPO = WORK / "repo"
OUTPUT = WORK / "default-build-v3"
FILTER = "test(=five_real_pairs_adopt_all_ten_children_and_isolate_one_matrix_crash) | test(=two_real_pairs_restart_one_without_peer_pid_churn) | test(=paired_fixture_survives_a_closed_probe) | test(=paired_fixture_responses_match_production_wire_bytes)"


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
    return h.hexdigest()


def command(name, argv, env, timeout):
    start = time.monotonic()
    with (OUTPUT / f"{name}.stdout.log").open("wb") as out, (OUTPUT / f"{name}.stderr.log").open("wb") as err:
        p = subprocess.run(argv, cwd=REPO / "codex-rs", env=env, stdout=out, stderr=err, timeout=timeout)
    row = {"argv": argv, "cwd": str(REPO / "codex-rs"), "exit_code": p.returncode,
           "wall_seconds": time.monotonic() - start,
           "stdout_sha256": sha(OUTPUT / f"{name}.stdout.log"),
           "stderr_sha256": sha(OUTPUT / f"{name}.stderr.log")}
    (OUTPUT / f"{name}.json").write_text(json.dumps(row, indent=2) + "\n")
    return row


def main():
    OUTPUT.mkdir(exist_ok=False)
    result = {"schema": "hepta.native-paired-minimal-default-build.v3", "commands": [],
              "native_tests_executed": 0, "new_neural_requests": 0,
              "profile_overrides": {}, "default_features_unchanged": True,
              "hostname": platform.node(), "platform": platform.platform()}
    try:
        format_path = WORK / "response-serialize-v2-format/RESULTS.json"
        assert sha(format_path) == "8cb9926095667cca53008269563ac662246c8ec5a679c2840e90b1e665136344"
        formatted = json.loads(format_path.read_bytes())
        assert formatted["status"] == "passed"
        for name, row in formatted["files"].items():
            assert sha(REPO / name) == row["sha256"]
        result["source_files"] = formatted["files"]
        lock = REPO / "codex-rs/Cargo.lock"
        lock_sha = sha(lock)
        nextest = BASE / "native-tools/nextest-0.9.152-musl/cargo-nextest"
        assert sha(nextest) == "48b24b85406132894d2fe89d25fd8397e92afe3027ded337ca99f09f92c783d5"
        env = dict(os.environ)
        assert not any(name.startswith("CARGO_PROFILE_") for name in env), "Inherited profile override"
        env["PATH"] = str(nextest.parent) + ":/home/qian-qi/.cargo/bin:" + env["PATH"]
        env["CARGO_TARGET_DIR"] = str(WORK / "default-target-v2")
        env["CARGO_BUILD_JOBS"] = "2"
        env["NEXTEST_PROFILE"] = "local"
        env["RUST_MIN_STACK"] = "8388608"
        env["TMPDIR"] = str(WORK / "build-tmp-v3")
        pathlib.Path(env["TMPDIR"]).mkdir(mode=0o700)
        result["environment"] = {key: env.get(key) for key in ("PATH", "CARGO_TARGET_DIR", "CARGO_BUILD_JOBS", "TMPDIR")}
        result["nice"] = os.getpriority(os.PRIO_PROCESS, 0)
        cg = pathlib.Path("/proc/self/cgroup").read_text().strip().splitlines()
        unified = [line.split(":", 2)[2] for line in cg if line.startswith("0::")]
        assert len(unified) == 1
        cgroup = pathlib.Path("/sys/fs/cgroup") / unified[0].lstrip("/")
        result["cgroup"] = {name: (cgroup / name).read_text().strip() for name in ("cpu.max", "memory.max")}
        assert result["cgroup"]["cpu.max"] == "200000 100000"
        assert int(result["cgroup"]["memory.max"]) == 8589934592
        result["disk_before"] = dict(zip(("total", "used", "free"), shutil.disk_usage(WORK)))
        help_row = command("NEXTEST_HELP", ["cargo", "nextest", "list", "--help"], env, 30)
        result["commands"].append(help_row)
        assert help_row["exit_code"] == 0
        assert "--cargo-metadata" in (OUTPUT / "NEXTEST_HELP.stdout.log").read_text()
        metadata = command("CARGO_METADATA", ["cargo", "metadata", "--no-deps", "--format-version=1", "--locked"], env, 120)
        result["commands"].append(metadata)
        assert metadata["exit_code"] == 0
        argv = ["cargo", "nextest", "list", "--cargo-metadata", str(OUTPUT / "CARGO_METADATA.stdout.log"),
                "-p", "codex-hepta-supervisor", "--test", "paired_process_product", "--locked",
                "--message-format", "json", "-E", FILTER]
        print(json.dumps({"stage": "default_build_started", "argv": argv, "tests_executed": 0}), flush=True)
        build = command("BUILD", argv, env, 3500)
        result["commands"].append(build)
        assert build["exit_code"] == 0, "Default build failed"
        target = pathlib.Path(env["CARGO_TARGET_DIR"]) / "debug"
        programs = [target / "hepta-supervisor-paired-fixture"]
        programs += [p for p in (target / "deps").glob("paired_process_product-*")
                     if p.is_file() and os.access(p, os.X_OK) and p.open("rb").read(4) == b"\x7fELF"]
        assert len(programs) == 2, [str(p) for p in programs]
        result["programs"] = []
        for program in programs:
            with program.open("rb") as stream:
                assert stream.read(4) == b"\x7fELF"
            item = {"path": str(program), "bytes": program.stat().st_size, "sha256": sha(program)}
            if shutil.which("readelf", path=env["PATH"]):
                sections = subprocess.run(["readelf", "--section-headers", "--wide", str(program)],
                                          capture_output=True, text=True, check=True).stdout
                destination = OUTPUT / (program.name + ".elf-sections.txt")
                destination.write_text(sections)
                item.update(debug_info_section_present=".debug_info" in sections,
                            sections_sha256=sha(destination))
            result["programs"].append(item)
        for name, row in formatted["files"].items():
            assert sha(REPO / name) == row["sha256"]
        assert sha(lock) == lock_sha
        result.update(status="default_profile_build_passed", cargo_lock_sha256=lock_sha,
                      source_unchanged=True, test_execution_pending=True)
    except BaseException as error:
        result.update(status="failed", error=repr(error), traceback=traceback.format_exc())
    result["disk_after"] = dict(zip(("total", "used", "free"), shutil.disk_usage(WORK)))
    (OUTPUT / "RESULTS.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"receipt": str(OUTPUT / "RESULTS.json"), "sha256": sha(OUTPUT / "RESULTS.json"), **result}), flush=True)
    return 0 if result["status"] == "default_profile_build_passed" else 1


if __name__ == "__main__":
    sys.exit(main())

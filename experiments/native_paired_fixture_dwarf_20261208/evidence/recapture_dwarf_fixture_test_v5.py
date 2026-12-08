"""Build the scoped fixture normally and retain LLD's exact link inputs.

The only extra environment variable is the documented LLD_REPRODUCE capture.
No Rust profile, code generation flag, linker argument or source is substituted.
No native test body or neural experiment is executed by this entry.
"""

import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import shlex
import subprocess
import tarfile
import time
import traceback


BASE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586")
WORK = BASE / "native-paired-minimal-fixture-v1"
REPO = WORK / "repo"
OUT = WORK / "dwarf-compression-v5-test-recapture"
FORMAT_SHA = "c644c2df6f131d5241b2f8935da3e85002a5ec8b37b49f73cfb74d1106c17eaa"


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def run(name, argv, env, timeout):
    start = time.monotonic()
    with (OUT / f"{name}.stdout.log").open("wb") as stdout, (OUT / f"{name}.stderr.log").open("wb") as stderr:
        process = subprocess.run(argv, cwd=REPO / "codex-rs", env=env, stdout=stdout, stderr=stderr, timeout=timeout)
    row = {"argv": argv, "cwd": str(REPO / "codex-rs"), "exit_code": process.returncode,
           "wall_seconds": time.monotonic() - start, "stdout_sha256": sha(OUT / f"{name}.stdout.log"),
           "stderr_sha256": sha(OUT / f"{name}.stderr.log")}
    (OUT / f"{name}.json").write_text(json.dumps(row, indent=2) + "\n")
    return row


def main():
    OUT.mkdir(exist_ok=False)
    result = {"schema": "hepta.fixture-dwarf-normal-test-recapture.v5", "status": "failed", "commands": [],
              "native_test_bodies_executed": 0, "new_neural_requests": 0, "profile_overrides": {},
              "default_features_unchanged": True, "hostname": platform.node(), "platform": platform.platform()}
    try:
        formatted = WORK / "dwarf-compression-v5-format/RESULTS.json"
        assert sha(formatted) == FORMAT_SHA
        source = json.loads(formatted.read_bytes())
        assert source["status"] == "passed"
        for name, row in source["files"].items():
            assert sha(REPO / name) == row["sha256"]
        result["source_files"] = source["files"]
        lock = REPO / "codex-rs/Cargo.lock"
        lock_before = sha(lock)
        env = dict(os.environ)
        assert not any(key.startswith("CARGO_PROFILE_") for key in env)
        assert not any(env.get(key) for key in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "LLD_REPRODUCE", "LLD_VERSION"))
        env["PATH"] = str(BASE / "native-tools/nextest-0.9.152-musl") + ":/home/qian-qi/.cargo/bin:" + env["PATH"]
        env["CARGO_TARGET_DIR"] = str(WORK / "default-target-v2")
        env["CARGO_BUILD_JOBS"] = "2"
        env["TMPDIR"] = str(OUT / "tmp")
        Path(env["TMPDIR"]).mkdir(mode=0o700)
        env["LLD_REPRODUCE"] = str(OUT / "fixture-link.tar")
        result["environment"] = {name: env.get(name) for name in ("PATH", "CARGO_TARGET_DIR", "CARGO_BUILD_JOBS", "TMPDIR", "LLD_REPRODUCE")}
        groups = [line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")]
        assert len(groups) == 1
        cgroup = Path("/sys/fs/cgroup") / groups[0].lstrip("/")
        result["cgroup"] = {name: (cgroup / name).read_text().strip() for name in ("cpu.max", "memory.max")}
        assert result["cgroup"] == {"cpu.max": "200000 100000", "memory.max": "8589934592"}
        result["nice"] = os.getpriority(os.PRIO_PROCESS, 0)
        result["disk_free_before"] = shutil.disk_usage(WORK).free
        row = run("RUSTC_VERSION", ["rustc", "-vV"], env, 30)
        result["commands"].append(row)
        assert row["exit_code"] == 0
        row = run("SYSROOT", ["rustc", "--print", "sysroot"], env, 30)
        result["commands"].append(row)
        assert row["exit_code"] == 0
        sysroot = Path((OUT / "SYSROOT.stdout.log").read_text().strip())
        linker = sysroot / "lib/rustlib/x86_64-unknown-linux-gnu/bin/rust-lld"
        assert linker.is_file()
        result["linker"] = {"path": str(linker), "sha256": sha(linker)}
        row = run("LINKER_VERSION", [str(linker), "-flavor", "gnu", "--version"], env, 30)
        result["commands"].append(row)
        assert row["exit_code"] == 0
        # The genuine nextest build uses a different default test dependency
        # feature graph from cargo build. Retain its existing exact bytes, then
        # invalidate only that fixture's generated linked artifacts, not source,
        # other crates, profiles, flags or fingerprints. Cargo will relink it.
        program = Path(env["CARGO_TARGET_DIR"]) / "debug/hepta-supervisor-paired-fixture"
        previous = OUT / "prior-test-profile-fixture"
        prior_sha = sha(program)
        assert prior_sha == "39ec71daf83111e32f9cf4f022447bb0ed2e86cf529cb3aefac62ce63a638dba"
        prior_capture = WORK / "dwarf-compression-v5-test-build/RESULTS.json"
        assert sha(prior_capture) == "3e1632c9235f0069ee50241f5b2d9075958cae25a21670a0225763950323bb17"
        prior_record = json.loads(prior_capture.read_bytes())
        assert prior_record["status"] == "failed" and prior_record["native_test_bodies_executed"] == 0
        assert all(item["exit_code"] == 0 for item in prior_record["commands"])
        result["prior_wrong_target_capture_receipt_sha256"] = sha(prior_capture)
        prior_stat = program.stat()
        shutil.copyfile(program, previous)
        assert sha(previous) == prior_sha
        matching = [path for path in (program.parent / "deps").glob("hepta_supervisor_paired_fixture-*")
                    if path.is_file() and path.stat().st_ino == prior_stat.st_ino and path.stat().st_dev == prior_stat.st_dev]
        assert len(matching) == 1, "Expected one exact same-inode linked fixture artifact"
        artifacts = [program, *matching]
        result["prior_test_profile_fixture"] = {"retained_path": str(previous), "sha256": prior_sha,
            "bytes": prior_stat.st_size, "artifacts": [{"path": str(path), "inode": path.stat().st_ino,
                "mtime_ns": path.stat().st_mtime_ns, "sha256": sha(path)} for path in artifacts]}
        (OUT / "PRIOR_ARTIFACTS.json").write_text(json.dumps(result["prior_test_profile_fixture"], indent=2) + "\n")
        old_list = WORK / "dwarf-compression-v5-test-build/BUILD.stdout.log"
        assert sha(old_list) == "a054406065e353cf1b50914a3687b6e91674e63e5431b6fe6a98ff31fe594490"
        shutil.copyfile(old_list, OUT / "PRIOR_LIST.json")
        for artifact in artifacts:
            artifact.unlink()
        result["invalidated_only_retained_fixture_link_artifacts"] = True
        argv = ["cargo", "nextest", "list", "-p", "codex-hepta-supervisor", "--test", "paired_process_product", "--locked", "--message-format", "json"]
        print(json.dumps({"stage": "default_test_profile_fixture_relink_started", "argv": argv, "native_test_bodies_executed": 0}), flush=True)
        row = run("BUILD", argv, env, 3000)
        result["commands"].append(row)
        assert row["exit_code"] == 0, "Normal default fixture build failed"
        program = Path(env["CARGO_TARGET_DIR"]) / "debug/hepta-supervisor-paired-fixture"
        assert program.is_file()
        result["program"] = {"path": str(program), "bytes": program.stat().st_size, "sha256": sha(program)}
        result["test_profile_capture"] = True
        result["same_current_test_program_bytes_after_pure_capture"] = sha(program) == prior_sha
        assert result["same_current_test_program_bytes_after_pure_capture"], "Capture-only relink changed actual test fixture bytes"
        # Preserve Cargo's original output before any audit-only replay link.
        saved = OUT / "cargo-compressed-fixture"
        shutil.copyfile(program, saved)
        assert sha(saved) == result["program"]["sha256"]
        result["program"]["retained_path"] = str(saved)
        archive = OUT / "fixture-link.tar"
        assert archive.is_file(), "The real linker did not provide its reproduce archive"
        result["reproduce_archive"] = {"path": str(archive), "bytes": archive.stat().st_size, "sha256": sha(archive)}
        inventory = []
        retained = OUT / "link-inputs"
        retained.mkdir()
        seen = set()
        with tarfile.open(archive, "r:") as tar:
            for member in tar:
                name = member.name
                path = Path(name)
                assert name not in seen and not path.is_absolute() and ".." not in path.parts
                seen.add(name)
                assert member.isfile() or member.isdir(), (name, member.type)
                destination = retained / path
                if member.isdir():
                    destination.mkdir(parents=True, exist_ok=True)
                    continue
                destination.parent.mkdir(parents=True, exist_ok=True)
                handle = tar.extractfile(member)
                assert handle is not None
                digest = hashlib.sha256()
                size = 0
                with destination.open("xb") as target:
                    while data := handle.read(1024 * 1024):
                        digest.update(data)
                        target.write(data)
                        size += len(data)
                assert size == member.size
                inventory.append({"path": name, "bytes": size, "sha256": digest.hexdigest()})
        response = [row for row in inventory if Path(row["path"]).name == "response.txt"]
        assert len(response) == 1
        response_path = retained / response[0]["path"]
        response_text = response_path.read_text()
        assert "hepta_supervisor_paired_fixture" in response_text or "hepta-supervisor-paired-fixture" in response_text
        parsed_argv = shlex.split(response_text)
        position = parsed_argv.index("--compress-debug-sections")
        assert parsed_argv[position + 1] == "zlib"
        overrides = [parsed_argv[i + 1] for i, arg in enumerate(parsed_argv) if arg == "--compress-sections"]
        assert overrides == ['.debug_aranges=none', '.debug_abbrev=zlib:9', '.debug_info=zlib:9', '.debug_ranges=zlib:9', '.debug_str=zlib:9', '.debug_line=zlib:9', '.debug_rnglists=zlib:9', '.debug_line_str=zlib:9', '.debug_macro=zlib:9']
        result["response"] = {**response[0], "absolute_path": str(response_path)}
        (OUT / "LINK_INPUTS.json").write_text(json.dumps(inventory, indent=2) + "\n")
        result["link_inputs"] = {"members": len(inventory), "bytes": sum(row["bytes"] for row in inventory), "manifest_sha256": sha(OUT / "LINK_INPUTS.json")}
        for name, row in source["files"].items():
            assert sha(REPO / name) == row["sha256"]
        assert sha(lock) == lock_before
        result.update(status="normal_default_build_and_exact_link_capture_passed", cargo_lock_sha256=lock_before,
                      byte_comparison_pending=True, native_test_execution_pending=True)
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    result["disk_free_after"] = shutil.disk_usage(WORK).free
    destination = OUT / "RESULTS.json"
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"receipt": str(destination), "sha256": sha(destination), "status": result["status"], "error": result.get("error"), "program": result.get("program"), "link_inputs": result.get("link_inputs")}), flush=True)
    return 0 if result["status"] == "normal_default_build_and_exact_link_capture_passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

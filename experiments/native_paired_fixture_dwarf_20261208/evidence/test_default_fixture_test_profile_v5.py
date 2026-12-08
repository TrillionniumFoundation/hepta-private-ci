"""Run the three original default-profile tests after the pinned same-object DWARF gate."""

import hashlib
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import time
import tomllib
import traceback
import xml.etree.ElementTree as ET


BASE = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586")
WORK = BASE / "native-paired-minimal-fixture-v1"
REPO = WORK / "repo"
OUTPUT = WORK / "default-tests-v5-test-profile"
NAMES = (
    "five_real_pairs_adopt_all_ten_children_and_isolate_one_matrix_crash",
    "two_real_pairs_restart_one_without_peer_pid_churn",
    "paired_fixture_survives_a_closed_probe",
)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
    return h.hexdigest()


def main():
    OUTPUT.mkdir(exist_ok=False)
    result = {
        "schema": "hepta.native-paired-minimal-default-tests.v5",
        "status": "failed",
        "new_neural_requests": 0,
        "test_names": list(NAMES),
        "hostname": platform.node(),
        "platform": platform.platform(),
        "profile_overrides": {},
        "default_features_unchanged": True,
        "timeout_overrides": False,
        "automatic_retry_policy_changed": False,
    }
    started = time.monotonic()
    result["started_unix"] = time.time()
    try:
        build_path = WORK / "dwarf-compression-v5-test-recapture/RESULTS.json"
        assert sha(build_path) == "0b71de903458690e70c643172b0080135ea639b98542cbfa82366c3282feec09"
        build = json.loads(build_path.read_bytes())
        assert build["status"] == "normal_default_build_and_exact_link_capture_passed"
        for name, row in build["source_files"].items():
            assert sha(REPO / name) == row["sha256"]
        comparison_path = WORK / "dwarf-compression-v5-test-paired-link/RESULTS.json"
        assert sha(comparison_path) == "84e30bd8ae094aab2b5e5026e934d871abaafc394690070ad37e204e839cc56b"
        comparison = json.loads(comparison_path.read_bytes())
        assert comparison["status"] == "same_object_payload_and_documented_layout_gate_passed"
        program = build["program"]
        assert sha(pathlib.Path(program["path"])) == program["sha256"]
        assert program["sha256"] == "39ec71daf83111e32f9cf4f022447bb0ed2e86cf529cb3aefac62ce63a638dba"
        result["paired_link_receipt_sha256"] = sha(comparison_path)
        config = tomllib.loads((REPO / "codex-rs/.config/nextest.toml").read_text())
        assert config["profile"]["default"]["slow-timeout"] == {"period": "30s", "terminate-after": 2}
        assert config["profile"]["default"]["retries"] == 1
        assert config["test-groups"]["hepta_supervisor_pair_product"] == {"max-threads": 1}
        result["test_group"] = config["test-groups"]["hepta_supervisor_pair_product"]
        result["test_group_rule"] = [r for r in config["profile"]["default"]["overrides"]
                                     if r.get("test-group") == "hepta_supervisor_pair_product"]
        assert len(result["test_group_rule"]) == 1
        nextest = BASE / "native-tools/nextest-0.9.152-musl/cargo-nextest"
        assert sha(nextest) == "48b24b85406132894d2fe89d25fd8397e92afe3027ded337ca99f09f92c783d5"
        env = dict(os.environ)
        assert not any(k.startswith("CARGO_PROFILE_") for k in env)
        assert not any(env.get(key) for key in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "LLD_REPRODUCE", "LLD_VERSION"))
        env["PATH"] = str(nextest.parent) + ":/home/qian-qi/.cargo/bin:" + env["PATH"]
        env["CARGO_TARGET_DIR"] = str(WORK / "default-target-v2")
        env["CARGO_BUILD_JOBS"] = "2"
        env["TMPDIR"] = str(WORK / "test-tmp-v5-test-profile")
        pathlib.Path(env["TMPDIR"]).mkdir(mode=0o700)
        root = pathlib.Path("/home/qian-qi/ha456586")
        assert root.is_dir() and not root.is_symlink()
        assert root.stat().st_uid == os.getuid() and root.stat().st_mode & 0o777 == 0o700
        env["HEPTA_TEST_SOCKET_TMPDIR"] = str(root)
        env["NEXTEST_PROFILE"] = "local"
        env["RUST_MIN_STACK"] = "8388608"
        cg = pathlib.Path("/proc/self/cgroup").read_text().splitlines()
        unified = [line.split(":", 2)[2] for line in cg if line.startswith("0::")]
        assert len(unified) == 1
        cgroup = pathlib.Path("/sys/fs/cgroup") / unified[0].lstrip("/")
        result["cgroup"] = {n: (cgroup / n).read_text().strip() for n in ("cpu.max", "memory.max")}
        assert result["cgroup"] == {"cpu.max": "200000 100000", "memory.max": "8589934592"}
        result["nice"] = os.getpriority(os.PRIO_PROCESS, 0)
        result["environment"] = {k: env[k] for k in ("CARGO_TARGET_DIR", "CARGO_BUILD_JOBS", "TMPDIR", "HEPTA_TEST_SOCKET_TMPDIR", "NEXTEST_PROFILE", "RUST_MIN_STACK")}
        result["build_sha256"] = sha(build_path)
        result["source_files"] = build["source_files"]
        result["programs"] = [program]
        result["disk_before"] = dict(zip(("total", "used", "free"), shutil.disk_usage(WORK)))
        argv = ["/home/qian-qi/.cargo/bin/just", "test", "-p", "codex-hepta-supervisor",
                "--test", "paired_process_product", "--locked", "--test-threads", "1",
                "-E", " | ".join("test(=" + name + ")" for name in NAMES)]
        result["argv"] = argv
        # Compile/list through normal Cargo before the timed test bodies, then
        # prove their fixture still is the byte-gated default-profile ELF.
        compile_argv = ["cargo", "nextest", "list", "-p", "codex-hepta-supervisor", "--test", "paired_process_product", "--locked", "--message-format", "json"]
        compile_start = time.monotonic()
        with (OUTPUT / "LIST.stdout.json").open("wb") as out, (OUTPUT / "LIST.stderr.log").open("wb") as err:
            listed = subprocess.run(compile_argv, cwd=REPO / "codex-rs", env=env, stdout=out, stderr=err, timeout=1200)
        result["compile_list"] = {"argv": compile_argv, "exit_code": listed.returncode, "wall_seconds": time.monotonic() - compile_start}
        assert listed.returncode == 0, "Normal compile/list failed before any native test body"
        assert sha(pathlib.Path(program["path"])) == program["sha256"], "Normal test build changed byte-gated fixture; tests not started"
        result["fixture_identical_after_test_profile_build"] = True
        (OUTPUT / "PLAN.json").write_text(json.dumps(result, indent=2) + "\n")
        prior_junit = REPO / "codex-rs/target/nextest/local/junit.xml"
        if prior_junit.is_file():
            shutil.copyfile(prior_junit, OUTPUT / "prior-v4.junit.xml")
            result["prior_junit_sha256"] = sha(OUTPUT / "prior-v4.junit.xml")
        print(json.dumps({"stage": "default_targeted_tests_started", "argv": argv}), flush=True)
        with (OUTPUT / "TEST.stdout.log").open("wb") as out, (OUTPUT / "TEST.stderr.log").open("wb") as err:
            p = subprocess.run(argv, cwd=REPO / "codex-rs", env=env, stdout=out, stderr=err, timeout=600)
        result["exit_code"] = p.returncode
        junit = REPO / "codex-rs/target/nextest/local/junit.xml"
        if junit.is_file():
            shutil.copyfile(junit, OUTPUT / "junit.xml")
            tree = ET.parse(junit)
            result["junit"] = [{"attributes": dict(case.attrib),
                                "children": [{"tag": c.tag, "attributes": dict(c.attrib), "text": c.text} for c in case]}
                               for case in tree.iter("testcase")]
            assert {c["attributes"]["name"] for c in result["junit"]} == set(NAMES)
        else:
            raise AssertionError("Targeted test JUnit missing")
        for name, row in build["source_files"].items():
            assert sha(REPO / name) == row["sha256"]
        assert sha(REPO / "codex-rs/Cargo.lock") == build["cargo_lock_sha256"]
        assert sha(pathlib.Path(program["path"])) == program["sha256"]
        result["source_and_cargo_lock_unchanged"] = True
        result["fixture_identical_after_actual_tests"] = True
        assert p.returncode == 0, "Targeted default-profile tests failed; original logs retained"
        result["status"] = "passed"
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    result["wall_seconds"] = time.monotonic() - started
    result["finished_unix"] = time.time()
    result["files"] = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p)}
                       for p in sorted(OUTPUT.iterdir()) if p.is_file()}
    destination = OUTPUT / "RESULTS.json"
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"receipt": str(destination), "sha256": sha(destination), "status": result["status"],
                      "exit_code": result.get("exit_code"), "error": result.get("error"), "wall_seconds": result["wall_seconds"]}), flush=True)
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())

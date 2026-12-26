"""One bounded warm Agentd build, preserved execution artifact and the same eight exact cases."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-agentd-neuron-install-qualification-282018167c22-v1")
SOURCE = ROOT / "source_v2"
OUTPUT = ROOT / "run_v2"
AUTH_PATH = ROOT / "transport_v2/AUTH.json"
RETAINED = ROOT / "run_v1"
OBSERVER_SOURCE = Path("/home/qian-qi/.cache/ndu-agentd-warm-observation-282018167c22-v1/source_v1")
OLD_SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1")
PROFILE = Path("/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json")
TREE_MANIFEST = Path("/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/unit29_v5/SOURCE_TREE.json")
CACHE_MANIFEST = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1/dependency_run_v1/CACHE_MANIFEST.json")
SOURCE_COMMIT = "eed3f9e1e63c775135294da4c539c4361befa3c0"
LIMITS = {
    "H_seconds": 1800,
    "work_seconds": 1680,
    "final_seconds": 1760,
    "memory_bytes": 8589934592,
    "cpu_percent": 200,
    "compile_seconds": 1500,
    "list_seconds": 10,
    "test_seconds_each": 30,
    "compile_stream_bytes_each": 16777216,
    "test_stream_bytes_each": 1048576,
    "owner_commands": 10,
    "read_bytes": 8589934592,
    "read_calls": 200000,
    "python_write_bytes": 1073741824,
    "controlled_metadata_bytes": 33554432,
    "new_owned_disk_bytes": 12884901888,
    "free_reserve_bytes": 2147483648,
    "artifact_bytes": 536870912,
    "evidence_files": 64,
    "evidence_bytes": 100663296,
    "source_copy_files": 10492,
    "source_copy_bytes": 110705193,
    "cache_copy_files": 2268,
    "cache_copy_bytes": 343508292
}
EXTERNAL = {
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/byte_inputs.py": {
        "bytes": 9535,
        "sha256": "f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/build_profile.py": {
        "bytes": 1778,
        "sha256": "a07a42939ba5567781128bdc78e203e4fb4a9544d0966b24521e2f2b2b38515e"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/worker_checks.py": {
        "bytes": 15909,
        "sha256": "0cebf7d0c59fdc612c4f9961044eeb140657eb3ba4f1832f64427535589534d1"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/owned_command.py": {
        "bytes": 10535,
        "sha256": "3c367989a3344b7870ff00065ca9ae222977f16e5e3ffac1fce3787bf2302c1e"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/TOOL_PLAN.json": {
        "bytes": 13780,
        "sha256": "208aaae1a26fe569cfcc4760d8608958a13c2c426e58e59d22ada812c2cc6473"
    },
    "/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json": {
        "bytes": 64682,
        "sha256": "76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"
    },
    "/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/empty_git_config": {
        "bytes": 0,
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/worker_inputs.py": {
        "bytes": 74347,
        "sha256": "f09b86c5bb9860e64a0da44023495d819b3b772957c2d1dedaefd8d5e9e62b61"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/CACHE_LINK_PAIRS.json": {
        "bytes": 6302,
        "sha256": "d0286372e5ae848d68ae12ee8c8604b171b2f6beeea8fd0aff70ec6294f8af1a"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/unit29_v5/SOURCE_TREE.json": {
        "bytes": 1788354,
        "sha256": "733e7c83579c490bc589dd2b8a2f1024b59db03d7da0559bf89d7bcbaafa0a60"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1/dependency_run_v1/CACHE_MANIFEST.json": {
        "bytes": 378211,
        "sha256": "d762324f374a96e8388cac45540c7e2ce79ec11e7de7a0d16f657a33139c50c1"
    }
}
SOURCE_NAMES = {"run_agentd_neuron.py", "agentd_warm.py", "agentd_checks.py",
    "owned_command.py", "AGENTD_WARM_PLAN.json", "OWNER_RUNTIME.json",
    "OWNER7_QUALIFICATION.json", "FAILED_H.json"}
OLD_PY = ("byte_inputs.py", "build_profile.py", "worker_checks.py")
OBSERVER_PY = {
    "observe_agentd.py": {"bytes": 34044, "sha256": "d087fcc49114cff02d483ddd25529f02a67e53af85e0fd6e3b808a304dd1abb9"},
    "observe_io.py": {"bytes": 11903, "sha256": "9cd52c543183da1f318a1aa70b124cd444c090af0eba813b230dfab9b98f689d"},
    "observe_process.py": {"bytes": 8028, "sha256": "65c2138c26407b6c414f6aa61ba7b96c1218d06796867a9afb2db458a934566b"},
}
BOOT = {"read_bytes": 0, "read_calls": 0, "write_bytes": 0}
OWNER_METADATA_RESERVED = 10 * (1024 ** 2 + 65536)
OWNER_STREAM_WRITE_RESERVED = 2 * (16 + 9) * 1024 ** 2
META_RESERVED = OWNER_METADATA_RESERVED
START = time.monotonic()
WORK, FINAL = START + 1680, START + 1760
bio = checks = profile_module = warm = test_module = None
LAST_RESULT = None
OUTPUT_CREATED = False


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def boot(path, expected=None):
    need(time.monotonic() < WORK, "bootstrap_deadline")
    st = path.lstat()
    need(path.resolve(strict=True) == path and stat.S_ISREG(st.st_mode) and
        st.st_nlink == 1 and 0 <= st.st_size <= 1024 ** 2, "bounded_bootstrap_regular")
    need(BOOT["read_calls"] < 32 and BOOT["read_bytes"] + st.st_size + 1 <= 4 * 1024 ** 2,
         "bootstrap_total_reservation")
    BOOT["read_calls"] += 1
    with path.open("rb") as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(st), "bootstrap_open_identity")
        raw = stream.read(st.st_size + 1)
        BOOT["read_bytes"] += len(raw)
        need(stamp(os.fstat(stream.fileno())) == stamp(st), "bootstrap_open_after")
    need(len(raw) == st.st_size and stamp(path.lstat()) == stamp(st), "bootstrap_complete")
    if expected is not None:
        need(pin(raw) == expected, "bootstrap_fixed_source:" + path.name)
    return raw


def put(name, value):
    global META_RESERVED
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 12 * 1024 ** 2 and
        len(raw) <= LIMITS["controlled_metadata_bytes"] - META_RESERVED, "evidence_metadata_cap")
    META_RESERVED += len(raw)
    if bio is not None:
        bio.write_new(OUTPUT / name, raw)
    else:
        with (OUTPUT / name).open("xb") as stream:
            count = stream.write(raw)
            BOOT["write_bytes"] += count
            need(count == len(raw), "bootstrap_complete_metadata_write")
            stream.flush()
            os.fsync(stream.fileno())
    return pin(raw)


def read(path, expected, deadline):
    actual, raw, metadata = bio.read_file(path, deadline, expected["bytes"], keep=True)
    need(actual == expected, "fixed_full_input:" + str(path))
    return raw, {"pin": actual, "metadata": metadata}


def ancestor_configs(workspace, files, deadline):
    cwd = workspace / "codex-rs"
    allowed = {workspace / ".cargo/config.toml": ".cargo/config.toml",
               cwd / ".cargo/config.toml": "codex-rs/.cargo/config.toml"}
    rows = []
    for base in (cwd, *cwd.parents):
        for suffix in (".cargo/config", ".cargo/config.toml"):
            bio.check_time(deadline)
            path = base / suffix
            if path in allowed:
                expected = {k: files[allowed[path]][k] for k in ("bytes", "sha256")}
                _, observed = read(path, expected, deadline)
                rows.append({"path": str(path), "fixed": observed})
            else:
                absent = not os.path.lexists(path)
                rows.append({"path": str(path), "absent": absent})
                need(absent, "no_undeclared_ancestor_cargo_config:" + str(path))
    return rows


def main():
    global bio, checks, profile_module, warm, test_module
    global LAST_RESULT, OUTPUT_CREATED
    need(ROOT.resolve(strict=True) == ROOT and stat.S_ISDIR(ROOT.lstat().st_mode),
         "fixed_plain_parent_before_output_creation")
    OUTPUT.mkdir(mode=0o700)
    OUTPUT_CREATED = True
    result = {"schema": "hepta.agentd-neuron.warm-qualification-result.v2", "passed": False,
        "first_error": None, "cleanup_errors": [], "passed_cases": 0,
        "phases": {n: "not_run" for n in ("admission", "warm", "rust")},
        "inputs_before": {}, "inputs_after": {}, "compiler_snapshots": {},
        "old_worker40_replayed": False, "Native35_replayed": False, "CLI_calls": 0,
        "pretrained_weights_used": False, "artifact_before": None, "artifact_after": None,
        "execution_artifact_after": None, "cold_source_copy_calls": 0, "cold_cache_copy_calls": 0}
    LAST_RESULT = result
    freeze = plan = expected_profile = authority = meter = runtime = None
    files = workspace = target = None
    phase = "admission"
    result["phases"][phase] = "started"
    try:
        need(sys.executable == "/usr/bin/python3.14" and len(sys.argv) == 5 and
            sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1 and
            sys.argv[1] == "--source-freeze-sha256" and sys.argv[3] == "--authority-sha256" and
            all(len(v) == 64 and set(v) <= set("0123456789abcdef") for v in (sys.argv[2], sys.argv[4])),
            "fixed_isolated_Python_and_Root_pins")
        need(Path(__file__).resolve() == SOURCE / "run_agentd_neuron.py",
             "canonical_fixed_warm_entry")
        fr, ar = boot(SOURCE / "SOURCE_FREEZE.json"), boot(AUTH_PATH)
        need(pin(fr)["sha256"] == sys.argv[2] and pin(ar)["sha256"] == sys.argv[4],
             "Root_fixed_freeze_authority")
        freeze, authority = json.loads(fr), json.loads(ar)
        need(set(freeze["files"]) == SOURCE_NAMES and
             {p.name for p in SOURCE.iterdir()} == SOURCE_NAMES | {"SOURCE_FREEZE.json"},
             "eight_exact_warm_payloads_and_no_extra_import_file")
        for name, wanted in freeze["files"].items():
            boot(SOURCE / name, wanted)
        plan = json.loads(boot(SOURCE / "AGENTD_WARM_PLAN.json",
                              freeze["files"]["AGENTD_WARM_PLAN.json"]))
        paths = {"root": str(ROOT), "source_root": str(SOURCE), "output_root": str(OUTPUT),
            "authority": str(AUTH_PATH), "retained_source": str(ROOT / "source_v1"),
            "retained_output": str(RETAINED), "workspace": str(RETAINED / "workspace"),
            "cargo_home": str(RETAINED / "cargo_home"), "target": str(RETAINED / "target"),
            "tmp": str(RETAINED / "tmp"), "execution_artifacts": str(OUTPUT / "execution_artifacts"),
            "original_runtime_source": str(OLD_SOURCE), "observer_source": str(OBSERVER_SOURCE),
            "observation_receipts": str(ROOT / "transport_v2/OBSERVATION_RECEIPTS.json")}
        writes = {"Python": [str(OUTPUT)],
            "Cargo_generated": [str(RETAINED / n) for n in ("cargo_home", "target", "tmp")],
            "protected_workspace": str(RETAINED / "workspace"),
            "protected_old_outputs": str(RETAINED),
            "other_tasks_writes": False, "cold_copy_or_overlay": False}
        need(freeze["schema"] == "hepta.agentd-neuron.warm-freeze.v2" and
            plan["schema"] == "hepta.agentd-neuron.warm-plan.v2" and
            freeze["paths"] == plan["paths"] == paths and freeze["limits"] == plan["limits"] == LIMITS and
            freeze["external_files"] == plan["external"] and plan["write_scope"] == writes and
            plan["source_commit"] == SOURCE_COMMIT and
            plan["failed_actual_publication"] == "4f9d3ab5a93027bcc8c20094d8726b2d13cd2ba8" and
            plan["actual"] == {"observation": None, "H": None, "artifact": None, "eight_cases": None},
            "explicit_warm_paths_epoch_write_scope_and_unchanged_limits")
        need(set(authority) == {"schema", "approved", "source_freeze_sha256", "paths", "limits",
            "source_publication", "Cargo_calls", "new_tests", "workspace_commit", "write_scope",
            "bounded_writer_scope_accepted", "execution_from_copy_authorized", "observation_actual"} and
            authority["schema"] == "hepta.agentd-neuron.warm-authority.v2" and
            authority["approved"] is True and authority["source_freeze_sha256"] == sys.argv[2] and
            authority["paths"] == paths and authority["limits"] == LIMITS and
            authority["Cargo_calls"] == 1 and authority["new_tests"] == plan["names"] and
            authority["workspace_commit"] == SOURCE_COMMIT and authority["write_scope"] == writes and
            authority["bounded_writer_scope_accepted"] is True and
            authority["execution_from_copy_authorized"] is True and
            type(authority["source_publication"]) is str and len(authority["source_publication"]) == 40 and
            set(authority["source_publication"]) <= set("0123456789abcdef"),
            "Root_explicit_warm_and_copy_execution_authority")
        for name in OLD_PY:
            boot(OLD_SOURCE / name, EXTERNAL[str(OLD_SOURCE / name)])
        for name, wanted in OBSERVER_PY.items():
            boot(OBSERVER_SOURCE / name, wanted)
        sys.path[:0] = [str(SOURCE), str(OLD_SOURCE), str(OBSERVER_SOURCE)]
        bio = importlib.import_module("byte_inputs")
        profile_module = importlib.import_module("build_profile")
        warm = importlib.import_module("agentd_warm")
        for name in ("byte_inputs", "build_profile"):
            need(Path(sys.modules[name].__file__).resolve() == OLD_SOURCE / (name + ".py"),
                 "original_import_path:" + name)
        for name in OBSERVER_PY:
            need(Path(sys.modules[name[:-3]].__file__).resolve() == OBSERVER_SOURCE / name,
                 "frozen_observer_import_path:" + name)
        need(Path(warm.__file__).resolve() == SOURCE / "agentd_warm.py" and bio.SOURCE == OLD_SOURCE and
            bio.READ_CAP == LIMITS["read_bytes"] and bio.READ_CALL_CAP == LIMITS["read_calls"] and
            bio.WRITE_CAP == LIMITS["python_write_bytes"], "original_primitives_and_new_warm_helper")
        warm.initialize(WORK, BOOT)
        # Disjoint reservations keep the observer reads and compiler/artifact/Owner reads under one 8GiB cap.
        bio.READ_CAP -= warm.READ_RESERVE
        bio.READ_CALL_CAP -= warm.CALL_RESERVE
        bio.WRITE_CAP -= OWNER_STREAM_WRITE_RESERVED
        for path, wanted in {**freeze["external_files"],
                **{str(SOURCE / n): p for n, p in freeze["files"].items()},
                str(SOURCE / "SOURCE_FREEZE.json"): pin(fr), str(AUTH_PATH): pin(ar)}.items():
            warm.take(path, wanted, path in {str(PROFILE), str(SOURCE / "OWNER_RUNTIME.json"),
                str(SOURCE / "OWNER7_QUALIFICATION.json"), str(SOURCE / "FAILED_H.json")})
        runtime = warm.document(SOURCE / "OWNER_RUNTIME.json", freeze["files"]["OWNER_RUNTIME.json"])
        need(runtime["schema"] == "hepta.agentd-warm.Owner7-runtime.v1" and
            runtime["qualified_owner"] == {"bytes": 18154,
                "sha256": "e4c1b17976b1079e768fc92ebabad290b52dbdbbeb918ee3e5f345f911ccda16"} and
            runtime["warm_owner"] == freeze["files"]["owned_command.py"] ==
                {"bytes": 18154, "sha256": "a41289b932d1b8e72a9c40c071e42591404a5c3741f524f8017c1d37d0de9b97"} and
            runtime["cadence_ns"] == 60000000000, "qualified_close_chain_new_cadence_explicit")
        warm.runtime(runtime["files"], "BEFORE")
        # New native dependency contents are bound before importing the Owner that loads ctypes.
        checks = importlib.import_module("worker_checks")
        test_module = importlib.import_module("agentd_checks")
        need(Path(checks.__file__).resolve() == OLD_SOURCE / "worker_checks.py" and
            Path(sys.modules["owned_command"].__file__).resolve() == SOURCE / "owned_command.py" and
            Path(test_module.__file__).resolve() == SOURCE / "agentd_checks.py" and
            sys.modules["owned_command"].DISK_INTERVAL_NS == 60000000000 and
            not checks.OBSERVED and not checks.RESERVATIONS, "unchanged_command_wrapper_new_Owner_pin")
        qualified = warm.document(SOURCE / "OWNER7_QUALIFICATION.json",
                                  freeze["files"]["OWNER7_QUALIFICATION.json"])
        need(qualified["schema"] == "hepta.owner.group-reaping-qualification.v1" and
            qualified["passed"] is True and qualified["first_error"] is None and
            qualified["cleanup_errors"] == [] and qualified["source_equal"] is True and
            qualified["source_before"] == qualified["source_after"] and
            len(qualified["cases"]) == 7 and all(row["passed"] is True for row in qualified["cases"]),
            "retained_seven_qualification_result_not_new_cadence_execution")
        failed = warm.document(SOURCE / "FAILED_H.json", freeze["files"]["FAILED_H.json"])
        old_status, old_dispatch = json.loads(failed["H_STATUS_utf8"]), json.loads(failed["H_DISPATCH_utf8"])
        need(failed["publication"] == plan["failed_actual_publication"] and
            old_status["job_id"] == old_dispatch["start_response"]["job"]["id"] ==
            "1a2b0e9a25c-d253-2cbe5" and old_status["state"] == "failed" and
            old_status["exit_code"] == 1 and old_status["output_complete"] is True and
            old_status["output_durable"] is True and old_status["terminal_publication_confirmed"] is True,
            "fixed_failed_H_retained")
        result["source_freeze"], result["authority"] = pin(fr), pin(ar)
        files = warm.admit(authority)
        workspace, target = RETAINED / "workspace", RETAINED / "target"
        need(plan["names"] == list(test_module.NAMES) and
            plan["compile_argv"] == warm.io.decode(warm.RAW[warm.prior.OLD_SOURCE + "/AGENTD_PLAN.json"])["compile_argv"] and
            files["codex-rs/Cargo.lock"]["sha256"] ==
            "71937635d074a715049bac1a4bbbfd042423414f91c2652e0d758849739dd756",
            "same_locked_workspace_and_exact_Cargo_command")
        result["scope"] = {"source_commit": SOURCE_COMMIT, "source_files": 10492,
            "source_bytes": 110705193, "cache_files": 2268, "cache_bytes": 343508292,
            "new_tests": plan["names"], "actual_package": "codex-hepta-agentd",
            "default_features_retained": True, "matrix_fixture_is_deployment_weights": False,
            "source_or_cache_copies": 0, "old_40_or_Native35_replayed": False,
            "new_full_multimodal_claim": False, "target_cache_hit_is_not_predeclared": True}
        expected_profile = warm.document(PROFILE, EXTERNAL[str(PROFILE)])
        current = profile_module.snapshot(WORK)
        result["compiler_snapshots"]["before"] = put("COMPILER_BEFORE.json", current)
        need(current == expected_profile and current["target"] == "x86_64-unknown-linux-gnu",
             "full_current_compiler_epoch_before")
        meter = test_module.Meter(ROOT)
        result["phases"][phase], phase = "completed", "warm"
        result["phases"][phase] = "started"
        for kind in ("SOURCE", "CACHE", "TARGET", "TMP"):
            warm.snapshot(kind, "BEFORE")
        result["source_tree"] = put("SOURCE_TREE.json", files)
        result["ancestor_configs_before"] = ancestor_configs(workspace, files, WORK)
        toolchain = Path(current["toolchain"])
        env = {"PATH": str(toolchain / "bin") + ":/usr/bin:/bin", "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8", "TMPDIR": str(RETAINED / "tmp"),
            "CARGO_HOME": str(RETAINED / "cargo_home"), "CARGO_TARGET_DIR": str(target),
            "CARGO_NET_OFFLINE": "true", "CARGO_TERM_COLOR": "never", "CARGO_INCREMENTAL": "0",
            "RUST_BACKTRACE": "0", "RUSTC": str(toolchain / "bin/rustc"),
            "RUSTDOC": str(toolchain / "bin/rustdoc"), "CC": "/usr/bin/x86_64-linux-gnu-gcc-13",
            "AR": "/usr/bin/x86_64-linux-gnu-ar",
            "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER": "/usr/bin/x86_64-linux-gnu-gcc-13",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(bio.ROOT / "empty_git_config"),
            "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"}
        need(env == warm.io.decode(warm.RAW[warm.prior.OLD + "/RESULT.json"])["approved_environment"],
             "same_original_actual_Cargo_and_test_environment")
        result["approved_environment"] = env
        meter.sample(ROOT, WORK, strict=True)
        meter.admit_headroom(WORK)
        warm.process("BEFORE_CARGO")
        need(not warm.io.CLEANUP and not bio.CLEANUP, "warm_admission_all_python_closes")
        warm.STATE["admitted"] = True
        result["warm_admission"] = put("WARM_ADMISSION.json", warm.STATE)
        result["phases"][phase], phase = "completed", "rust"
        result["phases"][phase] = "started"
        test_module.run(plan, workspace, OUTPUT, target, env, current, WORK, meter)
        result["phases"][phase], phase = "completed", None
        result["passed"] = True
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        if phase is not None:
            result["phases"][phase] = "incomplete"
    def close_check(name, fn):
        try:
            fn()
        except BaseException as exc:
            error = {"phase": name, "type": type(exc).__name__, "message": str(exc)}
            result["cleanup_errors"].append(error)
            result["first_error"] = result["first_error"] or error
            result["passed"] = False
    if warm is not None:
        warm.io.DEADLINE = FINAL
        if warm.STATE["admitted"]:
            close_check("bounded_process_after", lambda: warm.process("AFTER"))
        if expected_profile is not None:
            def compiler_after():
                actual = profile_module.snapshot(FINAL)
                result["compiler_snapshots"]["after"] = put("COMPILER_AFTER.json", actual)
                need(actual == expected_profile, "full_current_compiler_epoch_after")
            close_check("compiler_after", compiler_after)
        if runtime is not None:
            close_check("Owner7_runtime_after", lambda: warm.runtime(runtime["files"], "AFTER"))
        if files is not None:
            for kind in ("SOURCE", "CACHE", "TARGET", "TMP"):
                if kind + "_BEFORE" in warm.FRESH and warm.FRESH[kind + "_BEFORE"].get("complete"):
                    close_check("warm_" + kind.lower() + "_after",
                                lambda kind=kind: warm.snapshot(kind, "AFTER"))
        if result.get("ancestor_configs_before") is not None:
            def configs_after():
                actual = ancestor_configs(workspace, files, FINAL)
                result["ancestor_configs_after"] = actual
                need(actual == result["ancestor_configs_before"], "same_complete_ancestor_config_gate")
            close_check("configuration_after", configs_after)
        if "old_run_top_before" in warm.STATE:
            close_check("retained_old_run_top", warm.old_top_after)
        close_check("full_inputs_after", warm.inputs_after)
        if test_module is not None and test_module.OBSERVED["artifact_preservation"] is not None:
            result["artifact_before"] = test_module.OBSERVED["artifact"]
            def artifact_after(which, field):
                result[field] = test_module.artifact_final(which, FINAL)
            close_check("original_artifact_after", lambda: artifact_after("source", "artifact_after"))
            close_check("execution_artifact_after", lambda: artifact_after("copy", "execution_artifact_after"))
        close_check("python_cleanup", lambda: need(not bio.CLEANUP and not warm.io.CLEANUP,
                                                   "all_python_closes"))
        warm.STATE["last_file"] = warm.io.LAST_FILE
        warm.STATE["IO"] = dict(warm.io.COUNTS)
        warm.STATE["cleanup_errors"] = list(warm.io.CLEANUP)
        result["inputs_before"], result["inputs_after"] = warm.BEFORE, warm.AFTER
        close_check("save_warm_after", lambda: result.update(warm_after=put("WARM_AFTER.json", warm.STATE)))
    if meter is not None:
        close_check("final_complete_disk_scan", lambda: meter.sample(ROOT, FINAL, strict=True))
        close_check("final_free_reserve", lambda: meter.check_free(FINAL, "final_before_RESULT", force=True))
    result["tests"] = None if test_module is None else test_module.OBSERVED
    result["commands"] = [] if checks is None else checks.OBSERVED
    result["owned_stdout_reservations"] = [] if checks is None else checks.RESERVATIONS
    result["passed_cases"] = 0 if test_module is None else sum(
        row["passed"] is True for row in test_module.OBSERVED["cases"])
    result["passed"] = result["passed"] and result["first_error"] is None and result["passed_cases"] == 8
    result["original_owner_metadata_reservation_bytes"] = OWNER_METADATA_RESERVED
    result["original_owner_stream_write_reservation_bytes"] = OWNER_STREAM_WRITE_RESERVED
    result["IO_before_RESULT"] = None if bio is None else dict(bio.IO)
    result["bootstrap_IO"] = BOOT
    result["warm_reader_IO"] = None if warm is None else dict(warm.io.COUNTS)
    result["combined_read_budget"] = {"bytes": LIMITS["read_bytes"], "calls": LIMITS["read_calls"],
        "reader_reserved_bytes": 0 if warm is None else warm.READ_RESERVE,
        "reader_reserved_calls": 0 if warm is None else warm.CALL_RESERVE,
        "scope": "explicit ordinary reads plus original Owner stdout reservations; not all OS imports"}
    result["python_cleanup"] = [] if bio is None else list(bio.CLEANUP)
    result["disk"] = None if meter is None else meter.report()
    result["wall_ns_before_RESULT"] = int((time.monotonic() - START) * 1000000000)
    frozen = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    snapshot = json.loads(frozen)
    result_pin = put("RESULT.json", snapshot)
    if bio is not None:
        actual = bio.raw_file(OUTPUT / "RESULT.json", FINAL, 12 * 1024 ** 2)
        need(actual == frozen and json.loads(actual) == snapshot, "whole_result_bytes_and_snapshot")
        outputs, json_bytes = {}, 0
        for path in sorted(OUTPUT.iterdir()):
            bio.check_time(FINAL)
            if path.is_dir() and not path.is_symlink():
                need(path.name == "execution_artifacts", "only_declared_artifact_copy_directory")
                row = None if test_module is None else test_module.OBSERVED["artifact_preservation"]
                need(row is not None, "declared_artifact_preservation_state")
                expected_names = {Path(row["copy_path"]).name} if row["copy_created"] else set()
                need({p.name for p in path.iterdir()} == expected_names,
                     "exact_preserved_artifact_name_set")
                continue
            need(not path.is_symlink(), "ordinary_evidence_file")
            outputs[path.name] = bio.file_identity(path, FINAL, 32 * 1024 ** 2)
            if path.suffix == ".json":
                json_bytes += outputs[path.name]["bytes"]
            need(len(outputs) < LIMITS["evidence_files"] and
                 sum(p["bytes"] for p in outputs.values()) <= LIMITS["evidence_bytes"],
                 "retained_evidence_output_count_and_bytes")
        preserved = None if test_module is None else test_module.OBSERVED["artifact_preservation"]
        manifest = put("OUTPUT_MANIFEST.json", {"files": outputs,
            "execution_artifact": preserved,
            "reused_generated_trees": {"workspace": str(RETAINED / "workspace"),
                "cargo_home": str(RETAINED / "cargo_home"), "target": str(RETAINED / "target"),
                "tmp": str(RETAINED / "tmp")},
            "target_other_files": "full metadata observations and disk sampling; not all content-hashed"})
        need(json_bytes + manifest["bytes"] <= LIMITS["controlled_metadata_bytes"] and
             bio.file_identity(OUTPUT / "OUTPUT_MANIFEST.json", FINAL, 12 * 1024 ** 2) == manifest and
             sum(p["bytes"] for p in outputs.values()) + manifest["bytes"] <= LIMITS["evidence_bytes"],
             "complete_evidence_manifest_and_metadata_budget")
        if meter is not None:
            meter.sample(ROOT, FINAL, strict=True)
            meter.check_free(FINAL, "final_after_manifest", force=True)
    print(json.dumps({"passed": snapshot["passed"], "passed_cases": snapshot["passed_cases"],
        "RESULT": result_pin, "first_error": snapshot["first_error"]}, sort_keys=True), flush=True)
    return 0 if snapshot["passed"] else 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException as exc:
        late = {"type": type(exc).__name__, "message": str(exc)}
        failure = {"passed": False, "first_error": (LAST_RESULT or {}).get("first_error") or late,
                   "late_error": late, "output_preserved": OUTPUT_CREATED}
        if OUTPUT_CREATED:
            try:
                put("FINALIZATION_FAILED.json", failure)
            except BaseException:
                pass
        print(json.dumps(failure, sort_keys=True), flush=True)
        code = 1
    raise SystemExit(code)

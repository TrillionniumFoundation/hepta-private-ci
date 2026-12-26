"""One original Owner build and eight actual Agentd lib cases in a private full workspace."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-agentd-neuron-install-qualification-282018167c22-v1")
SOURCE = ROOT / "source_v1"
OUTPUT = ROOT / "run_v1"
AUTH_PATH = ROOT / "transport_v1/AUTH.json"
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
SOURCE_NAMES = {"run_agentd_neuron.py", "agentd_prepare.py", "agentd_checks.py",
    "AGENTD_PLAN.json", "SOURCE_BUNDLE.json", "SOURCE_MAP_01.json", "SOURCE_MAP_02.json",
    "SOURCE_MAP_03.json", "SOURCE_MAP_04.json"}
OLD_PY = ("byte_inputs.py", "build_profile.py", "worker_checks.py", "owned_command.py", "worker_inputs.py")
BOOT = {"read_bytes": 0, "read_calls": 0, "write_bytes": 0}
OWNER_METADATA_RESERVED = 10 * (1024 ** 2 + 65536)
OWNER_STREAM_WRITE_RESERVED = 2 * (16 + 9) * 1024 ** 2
META_RESERVED = OWNER_METADATA_RESERVED
START = time.monotonic()
WORK, FINAL = START + 1680, START + 1760
bio = checks = profile_module = inputs_module = prep_module = test_module = None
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
    global bio, checks, profile_module, inputs_module, prep_module, test_module
    global LAST_RESULT, OUTPUT_CREATED
    need(ROOT.resolve(strict=True) == ROOT and stat.S_ISDIR(ROOT.lstat().st_mode),
         "fixed_plain_parent_before_output_creation")
    OUTPUT.mkdir(mode=0o700)
    OUTPUT_CREATED = True
    result = {"schema": "hepta.agentd-neuron.qualification-result.v1", "passed": False,
        "first_error": None, "cleanup_errors": [], "passed_cases": 0,
        "phases": {n: "not_run" for n in ("admission", "prepare", "rust")},
        "inputs_before": {}, "inputs_after": {}, "compiler_snapshots": {},
        "old_worker40_replayed": False, "Native35_replayed": False, "CLI_calls": 0,
        "pretrained_weights_used": False, "artifact_before": None, "artifact_after": None}
    LAST_RESULT = result
    expected_inputs, raw_inputs = {}, {}
    freeze = plan = expected_profile = authority = meter = preparation = None
    files = members = cache_files = pairs = old_tree = cache_manifest = workspace = expected_tree = None
    phase = "admission"
    result["phases"][phase] = "started"
    try:
        need(sys.executable == "/usr/bin/python3.14" and len(sys.argv) == 5 and
            sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1 and
            sys.argv[1] == "--source-freeze-sha256" and sys.argv[3] == "--authority-sha256" and
            all(len(v) == 64 and set(v) <= set("0123456789abcdef") for v in (sys.argv[2], sys.argv[4])),
            "fixed_isolated_Python_and_Root_pins")
        need(Path(__file__).resolve() == SOURCE / "run_agentd_neuron.py" and
            ROOT.resolve(strict=True) == ROOT, "canonical_fixed_runtime_paths")
        fr, ar = boot(SOURCE / "SOURCE_FREEZE.json"), boot(AUTH_PATH)
        need(pin(fr)["sha256"] == sys.argv[2] and pin(ar)["sha256"] == sys.argv[4],
             "Root_fixed_freeze_authority")
        freeze, authority = json.loads(fr), json.loads(ar)
        need(set(freeze["files"]) == SOURCE_NAMES, "nine_exact_payloads")
        for name, expected in freeze["files"].items():
            boot(SOURCE / name, expected)
        plan = json.loads(boot(SOURCE / "AGENTD_PLAN.json", freeze["files"]["AGENTD_PLAN.json"]))
        paths = {"root": str(ROOT), "source_root": str(SOURCE), "output_root": str(OUTPUT),
            "authority": str(AUTH_PATH), "workspace": str(OUTPUT / "workspace"),
            "cargo_home": str(OUTPUT / "cargo_home"), "target": str(OUTPUT / "target"),
            "tmp": str(OUTPUT / "tmp"), "original_runtime_source": str(OLD_SOURCE),
            "original_workspace": "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/checkout_v1",
            "original_cache": "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/dependency_run_v1/cargo_home"}
        need(freeze["schema"] == "hepta.agentd-neuron.qualification-freeze.v1" and
            plan["schema"] == "hepta.agentd-neuron.qualification-plan.v1" and
            freeze["paths"] == plan["paths"] == paths and plan["limits"] == LIMITS and
            freeze["external_files"] == plan["external"] == EXTERNAL and
            plan["source_commit"] == SOURCE_COMMIT, "exact_paths_inputs_source_and_limits")
        need(set(authority) == {"schema", "approved", "source_freeze_sha256", "paths", "limits",
            "source_publication", "Cargo_calls", "new_tests", "workspace_commit",
            "old_workspace_target_cache_writes_authorized"} and
            authority["schema"] == "hepta.agentd-neuron.qualification-authority.v1" and
            authority["approved"] is True and authority["source_freeze_sha256"] == sys.argv[2] and
            authority["paths"] == paths and authority["limits"] == LIMITS and
            authority["Cargo_calls"] == 1 and authority["new_tests"] == plan["names"] and
            authority["workspace_commit"] == SOURCE_COMMIT and
            authority["old_workspace_target_cache_writes_authorized"] is False and
            type(authority["source_publication"]) is str and len(authority["source_publication"]) == 40 and
            set(authority["source_publication"]) <= set("0123456789abcdef"),
            "only_Root_authorized_exact_stage")
        for name in OLD_PY:
            boot(OLD_SOURCE / name, EXTERNAL[str(OLD_SOURCE / name)])
        sys.path[:0] = [str(SOURCE), str(OLD_SOURCE)]
        bio = importlib.import_module("byte_inputs")
        checks = importlib.import_module("worker_checks")
        profile_module = importlib.import_module("build_profile")
        inputs_module = importlib.import_module("worker_inputs")
        prep_module = importlib.import_module("agentd_prepare")
        test_module = importlib.import_module("agentd_checks")
        for name in ("byte_inputs", "worker_checks", "build_profile", "owned_command", "worker_inputs"):
            need(Path(sys.modules[name].__file__).resolve() == OLD_SOURCE / (name + ".py"),
                 "original_import_path:" + name)
        for name in ("agentd_prepare", "agentd_checks"):
            need(Path(sys.modules[name].__file__).resolve() == SOURCE / (name + ".py"),
                 "new_import_path:" + name)
        need(bio.SOURCE == OLD_SOURCE and not checks.OBSERVED and not checks.RESERVATIONS and
            not inputs_module.CACHE_PASSES and
            str(inputs_module.CACHE) == paths["original_cache"] and
            bio.READ_CAP == LIMITS["read_bytes"] and bio.READ_CALL_CAP == LIMITS["read_calls"] and
            bio.WRITE_CAP == LIMITS["python_write_bytes"], "original_IO_and_fresh_Owner")
        # Bootstrap file reads and Owner stream writes are included without weakening old gates.
        bio.READ_CAP -= BOOT["read_bytes"]
        bio.READ_CALL_CAP -= BOOT["read_calls"]
        bio.WRITE_CAP -= OWNER_STREAM_WRITE_RESERVED
        meter = test_module.Meter(OUTPUT)
        preparation = prep_module.new_work()
        expected_inputs = {**EXTERNAL, **{str(SOURCE / n): p for n, p in freeze["files"].items()},
                           str(SOURCE / "SOURCE_FREEZE.json"): pin(fr), str(AUTH_PATH): pin(ar)}
        for path, expected in expected_inputs.items():
            raw, observed = read(Path(path), expected, WORK)
            raw_inputs[path] = raw
            result["inputs_before"][path] = observed
        result["source_freeze"], result["authority"] = pin(fr), pin(ar)
        old_tree = json.loads(raw_inputs[str(TREE_MANIFEST)])
        cache_manifest = json.loads(raw_inputs[str(CACHE_MANIFEST)])
        files, members, cache_files, pairs = prep_module.admit(plan,
            {n: raw_inputs[str(SOURCE / n)] for n in plan["source_maps"]},
            raw_inputs[str(SOURCE / "SOURCE_BUNDLE.json")], old_tree, cache_manifest,
            raw_inputs[str(OLD_SOURCE / "CACHE_LINK_PAIRS.json")], preparation, WORK)
        workspace = OUTPUT / "workspace"
        expected_tree = {n: {k: r[k] for k in ("mode", "bytes", "sha256")} for n, r in files.items()}
        need(files["codex-rs/Cargo.lock"]["sha256"] ==
            "71937635d074a715049bac1a4bbbfd042423414f91c2652e0d758849739dd756" and
            sum(n.startswith("registry/cache/") and n.endswith(".crate") for n in cache_files) == 1087,
            "same_original_full_workspace_lock_and_registry_archives")
        result["scope"] = {"source_commit": SOURCE_COMMIT, "source_files": 10492,
            "source_bytes": 110705193, "bundle_files": 11, "cache_files": 2268,
            "cache_bytes": 343508292, "new_tests": plan["names"], "actual_package": "codex-hepta-agentd",
            "default_features_retained": True, "matrix_fixture_is_deployment_weights": False,
            "old_40_or_Native35_replayed": False, "new_full_multimodal_claim": False}
        expected_profile = json.loads(raw_inputs[str(PROFILE)])
        current = profile_module.snapshot(WORK)
        result["compiler_snapshots"]["before"] = put("COMPILER_BEFORE.json", current)
        need(current == expected_profile and current["target"] == "x86_64-unknown-linux-gnu",
             "full_current_compiler_epoch_before")
        inputs_module.cache_snapshot(cache_manifest, WORK)
        need(inputs_module.CACHE_PASSES[-1]["complete"] and
             len(inputs_module.CACHE_PASSES[-1]["files"]) == 2268 and
             inputs_module.CACHE_PASSES[-1]["bytes"] == 343508292, "complete_original_cache_before")
        meter.sample(OUTPUT, WORK, strict=True)
        meter.admit_headroom(WORK)
        result["phases"][phase], phase = "completed", "prepare"
        result["phases"][phase] = "started"
        workspace, expected_tree = prep_module.prepare(files, members, cache_files, pairs,
            old_tree, inputs_module.CACHE_PASSES[-1], OUTPUT, preparation, WORK)
        result["source_tree"] = put("SOURCE_TREE.json", expected_tree)
        result["ancestor_configs_before"] = ancestor_configs(workspace, files, WORK)
        result["phases"][phase], phase = "completed", "rust"
        result["phases"][phase] = "started"
        toolchain = Path(current["toolchain"])
        env = {"PATH": str(toolchain / "bin") + ":/usr/bin:/bin", "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8", "TMPDIR": str(OUTPUT / "tmp"),
            "CARGO_HOME": str(OUTPUT / "cargo_home"), "CARGO_TARGET_DIR": str(OUTPUT / "target"),
            "CARGO_NET_OFFLINE": "true", "CARGO_TERM_COLOR": "never", "CARGO_INCREMENTAL": "0",
            "RUST_BACKTRACE": "0", "RUSTC": str(toolchain / "bin/rustc"),
            "RUSTDOC": str(toolchain / "bin/rustdoc"), "CC": "/usr/bin/x86_64-linux-gnu-gcc-13",
            "AR": "/usr/bin/x86_64-linux-gnu-ar",
            "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER": "/usr/bin/x86_64-linux-gnu-gcc-13",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(bio.ROOT / "empty_git_config"),
            "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"}
        result["approved_environment"] = env
        meter.sample(OUTPUT, WORK, strict=True)
        test_module.run(plan, workspace, OUTPUT, env, current, WORK, meter)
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
    if bio is not None:
        if expected_profile is not None:
            def compiler_after():
                actual = profile_module.snapshot(FINAL)
                result["compiler_snapshots"]["after"] = put("COMPILER_AFTER.json", actual)
                need(actual == expected_profile, "full_current_compiler_epoch_after")
            close_check("compiler_after", compiler_after)
        for path, before in result["inputs_before"].items():
            def input_after(path=path, before=before):
                raw, observed = read(Path(path), expected_inputs[path], FINAL)
                result["inputs_after"][path] = observed
                need(raw == raw_inputs[path] and observed == before, "input_full_before_after")
            close_check("input:" + path, input_after)
        if old_tree is not None and preparation is not None and preparation["old_tree_before"] is not None:
            def original_tree_after():
                bio.tree_identities(prep_module.OLD_TREE, old_tree, FINAL)
                actual = prep_module.metadata_digest(prep_module.OLD_TREE, old_tree, FINAL)
                preparation["old_tree_after"] = actual
                need(actual == preparation["old_tree_before"], "original_source_full_metadata_unchanged")
            close_check("original_source_after", original_tree_after)
        if cache_manifest is not None and inputs_module is not None and inputs_module.CACHE_PASSES:
            close_check("original_cache_after", lambda: inputs_module.cache_snapshot(cache_manifest, FINAL))
        if preparation is not None and preparation["workspace_complete"]:
            def workspace_after():
                bio.tree_identities(OUTPUT / "workspace", expected_tree, FINAL)
                preparation["workspace_after_complete"] = True
            close_check("independent_workspace_after", workspace_after)
        if preparation is not None and preparation["private_cache_before"] is not None and \
                preparation["private_cache_before"]["complete"]:
            def cache_after():
                preparation["private_cache_after"] = {"complete": False, "files": {}, "bytes": 0}
                prep_module.private_cache_snapshot(OUTPUT / "cargo_home", cache_files, pairs,
                    preparation["private_cache_before"], preparation["private_cache_after"], FINAL)
            close_check("private_fixed_cache_after", cache_after)
        if result.get("ancestor_configs_before") is not None:
            def configs_after():
                actual = ancestor_configs(workspace, files, FINAL)
                result["ancestor_configs_after"] = actual
                need(actual == result["ancestor_configs_before"], "same_complete_ancestor_config_gate")
            close_check("configuration_after", configs_after)
        if test_module is not None and test_module.OBSERVED["artifact"] is not None:
            artifact = test_module.OBSERVED["artifact"]
            result["artifact_before"] = artifact
            def artifact_after():
                actual, _, metadata = bio.read_file(artifact["path"], FINAL, artifact["pin"]["bytes"])
                result["artifact_after"] = {"path": artifact["path"], "pin": actual, "metadata": metadata}
                need(actual == artifact["pin"] and metadata == artifact["metadata"],
                     "actual_executed_artifact_unchanged")
            close_check("artifact_after", artifact_after)
        close_check("python_cleanup", lambda: need(not bio.CLEANUP, "all_python_closes"))
    if preparation is not None:
        result["preparation_summary"] = {k: preparation[k] for k in (
            "prepared", "source_admission_complete", "active", "directories_created",
            "source_files_copied", "source_bytes_copied", "cache_files_copied", "cache_bytes_copied",
            "old_tree_before", "old_tree_after", "workspace_complete", "workspace_after_complete")}
        result["preparation_summary"].update(write_attempts=len(preparation["writes"]),
            complete_writes=sum(row["complete"] is True for row in preparation["writes"]),
            last_write=None if not preparation["writes"] else preparation["writes"][-1])
        close_check("save_preparation", lambda: result.update(preparation=put("PREPARATION.json", preparation)))
    result["tests"] = None if test_module is None else test_module.OBSERVED
    result["commands"] = [] if checks is None else checks.OBSERVED
    result["owned_stdout_reservations"] = [] if checks is None else checks.RESERVATIONS
    result["cache_snapshots"] = [] if inputs_module is None else inputs_module.CACHE_PASSES
    result["passed_cases"] = 0 if test_module is None else sum(
        row["passed"] is True for row in test_module.OBSERVED["cases"])
    result["passed"] = result["passed"] and result["first_error"] is None and result["passed_cases"] == 8
    result["original_owner_metadata_reservation_bytes"] = OWNER_METADATA_RESERVED
    result["original_owner_stream_write_reservation_bytes"] = OWNER_STREAM_WRITE_RESERVED
    result["IO_before_RESULT"] = None if bio is None else dict(bio.IO)
    result["bootstrap_IO"] = BOOT
    result["python_cleanup"] = [] if bio is None else list(bio.CLEANUP)
    result["disk"] = None if meter is None else meter.report()
    result["wall_ns_before_RESULT"] = int((time.monotonic() - START) * 1000000000)
    frozen = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    snapshot = json.loads(frozen)
    result_pin = put("RESULT.json", snapshot)
    if bio is not None:
        actual = bio.raw_file(OUTPUT / "RESULT.json", FINAL, 12 * 1024 ** 2)
        need(actual == frozen and json.loads(actual) == snapshot, "whole_result_bytes_and_snapshot")
        outputs = {}
        json_bytes = 0
        for path in sorted(OUTPUT.iterdir()):
            bio.check_time(FINAL)
            if path.is_dir() and not path.is_symlink():
                need(path.name in ("workspace", "cargo_home", "target", "tmp"),
                     "only_declared_generated_directories")
                continue
            need(not path.is_symlink(), "ordinary_evidence_file")
            outputs[path.name] = bio.file_identity(path, FINAL, 32 * 1024 ** 2)
            if path.suffix == ".json":
                json_bytes += outputs[path.name]["bytes"]
            need(len(outputs) < LIMITS["evidence_files"] and
                 sum(p["bytes"] for p in outputs.values()) <= LIMITS["evidence_bytes"],
                 "retained_evidence_output_count_and_bytes")
        manifest = put("OUTPUT_MANIFEST.json", {"files": outputs,
            "generated_trees": {"workspace": "SOURCE_TREE.json",
                "cargo_home": "PREPARATION.json/private_cache_before and private_cache_after",
                "target": "RESULT.json/artifact_before"},
            "target_other_files": "disk-sampled build outputs retained; not all content-hashed"})
        need(json_bytes + manifest["bytes"] <= LIMITS["controlled_metadata_bytes"] and
             bio.file_identity(OUTPUT / "OUTPUT_MANIFEST.json", FINAL, 12 * 1024 ** 2) == manifest and
             sum(p["bytes"] for p in outputs.values()) + manifest["bytes"] <= LIMITS["evidence_bytes"],
             "complete_evidence_manifest_and_metadata_budget")
        meter.sample(OUTPUT, FINAL, strict=True)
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

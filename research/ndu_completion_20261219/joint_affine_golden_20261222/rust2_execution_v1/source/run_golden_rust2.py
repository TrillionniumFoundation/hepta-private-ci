"""GoldenRust2: exact original five-crate workspace, local locked sources and two real tests."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-joint-affine-golden-rust-282018167c22-v1")
SOURCE = ROOT / "source_v1"
OUTPUT = ROOT / "run_v1"
AUTH_PATH = ROOT / "transport_v1/AUTH.json"
OLD_SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1")
PROFILE = Path("/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json")
GOLDEN = Path("/home/qian-qi/.cache/ndu-joint-affine-golden-282018167c22-v1/producer_run_v2")
LIMITS = {
    "H_seconds": 600,
    "work_seconds": 540,
    "final_seconds": 580,
    "memory_bytes": 8589934592,
    "cpu_percent": 200,
    "compile_seconds": 420,
    "list_seconds": 10,
    "test_seconds_each": 30,
    "compile_stream_bytes_each": 16777216,
    "test_stream_bytes_each": 1048576,
    "owner_commands": 4,
    "read_bytes": 8589934592,
    "read_calls": 200000,
    "python_write_bytes": 1073741824,
    "controlled_metadata_bytes": 8388608,
    "new_owned_disk_bytes": 2147483648,
    "artifact_bytes": 536870912,
    "archive_inflated_bytes": 134217728,
    "archive_member_bytes": 16777216,
    "archive_files": 10000
}
SOURCE_NAMES = {"run_golden_rust2.py", "golden_prepare.py", "golden_checks.py",
                "GOLDEN_PLAN.json", "ORIGINAL_WORKSPACE.b64", "joint_native_full_tests.rs"}
OLD_PY = ("byte_inputs.py", "build_profile.py", "worker_checks.py", "owned_command.py")
OLD_PINS = {
    "byte_inputs.py": {
        "bytes": 9535,
        "sha256": "f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757"
    },
    "build_profile.py": {
        "bytes": 1778,
        "sha256": "a07a42939ba5567781128bdc78e203e4fb4a9544d0966b24521e2f2b2b38515e"
    },
    "worker_checks.py": {
        "bytes": 15909,
        "sha256": "0cebf7d0c59fdc612c4f9961044eeb140657eb3ba4f1832f64427535589534d1"
    },
    "owned_command.py": {
        "bytes": 10535,
        "sha256": "3c367989a3344b7870ff00065ca9ae222977f16e5e3ffac1fce3787bf2302c1e"
    }
}
BOOT = {"read_bytes": 0, "read_calls": 0, "write_bytes": 0}
OWNER_METADATA_RESERVED = 4 * (1024 ** 2 + 65536)
META_RESERVED = OWNER_METADATA_RESERVED
START = time.monotonic()
WORK, FINAL = START + 540, START + 580
bio = checks = profile_module = prep_module = test_module = None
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
    need(len(raw) <= 6 * 1024 ** 2 and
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


def no_ancestor_configs(cwd, deadline):
    rows = []
    for base in (cwd, *cwd.parents):
        for suffix in (".cargo/config", ".cargo/config.toml"):
            bio.check_time(deadline)
            path = base / suffix
            absent = not os.path.lexists(path)
            rows.append({"path": str(path), "absent": absent})
            need(absent, "no_undeclared_ancestor_cargo_config:" + str(path))
    return rows


def admit_numpy(parent, manifest, plan):
    need(parent["schema"] == "hepta.joint-affine-golden.owner-result.v1" and
        parent["stage"] == "fit11_affine_golden_domain_v2" and parent["source_revision"] == 2 and
        parent["passed"] is True and parent["first_error"] is None and
        parent["final_errors"] == parent["current_epoch"]["cleanup_errors"] == [] and
        parent["source_before"] == parent["source_after"] and
        parent["model_before"] == parent["model_after"] and
        parent["runtime_preflight_status"] == "complete_in_this_H",
        "actual_completed_numpy_producer")
    expected = {n: plan["external"][str(GOLDEN / n)]
        for n in ("RESULT.json", "states_affine.json", "affine_markov.json")}
    need(manifest == expected and parent["outputs"] ==
        {n: expected[n] for n in ("states_affine.json", "affine_markov.json")} and
        parent["model_before"]["pin"] == expected["affine_markov.json"] and
        parent["golden"]["pin"] == expected["states_affine.json"] and
        parent["golden"]["predictions"] == 14 and parent["golden"]["numeric_fields"] == 700,
        "golden_result_model_manifest_join")
    w = parent["producer_progress"]
    need(w["prediction_returns"] == 14 and w["serialized_numeric_fields"] == 700 and
        w["negative_domain_rejections"] == 1 and w["negative_predict_calls"] == 0 and
        w["reverse_calls"] == w["training_updates"] == w["policy_exports"] == 0,
        "preserved_actual_numpy_domain_and_work")
    return {"RESULT": expected["RESULT.json"], "H": plan["producer_H"],
        "predictions": 14, "numeric_fields": 700, "negative_predict_calls": 0,
        "new_numpy_calls": 0, "prior_rust_pass_claim": False}


def main():
    global bio, checks, profile_module, prep_module, test_module, LAST_RESULT, OUTPUT_CREATED
    OUTPUT.mkdir(mode=0o700)
    OUTPUT_CREATED = True
    result = {"schema": "hepta.joint-affine-golden.rust2-result.v1", "passed": False,
        "first_error": None, "cleanup_errors": [], "passed_cases": 0,
        "phases": {n: "not_run" for n in ("admission", "prepare", "rust")},
        "inputs_before": {}, "inputs_after": {}, "compiler_snapshots": {},
        "actual_numpy_calls": 0, "old_worker40_replayed": False,
        "Native35_replayed": False, "artifact_before": None, "artifact_after": None}
    LAST_RESULT = result
    expected_inputs, raw_inputs = {}, {}
    freeze = plan = expected_profile = authority = meter = preparation = None
    vendor_expected = config = workspace = None
    phase = "admission"
    result["phases"][phase] = "started"
    try:
        need(sys.executable == "/usr/bin/python3.14" and len(sys.argv) == 5 and
            sys.argv[1] == "--source-freeze-sha256" and sys.argv[3] == "--authority-sha256" and
            all(len(s) == 64 and set(s) <= set("0123456789abcdef") for s in (sys.argv[2], sys.argv[4])),
            "fixed_python_and_Root_pins")
        need(Path(__file__).resolve() == SOURCE / "run_golden_rust2.py" and
            ROOT.resolve(strict=True) == ROOT, "canonical_fixed_runtime_paths")
        fr, ar = boot(SOURCE / "SOURCE_FREEZE.json"), boot(AUTH_PATH)
        need(pin(fr)["sha256"] == sys.argv[2] and pin(ar)["sha256"] == sys.argv[4],
             "Root_fixed_freeze_authority")
        freeze, authority = json.loads(fr), json.loads(ar)
        need(set(freeze["files"]) == SOURCE_NAMES, "six_exact_payloads")
        for name, expected in freeze["files"].items():
            boot(SOURCE / name, expected)
        plan = json.loads(boot(SOURCE / "GOLDEN_PLAN.json", freeze["files"]["GOLDEN_PLAN.json"]))
        paths = {"root": str(ROOT), "source_root": str(SOURCE), "output_root": str(OUTPUT),
            "authority": str(AUTH_PATH), "workspace": str(OUTPUT / "workspace"),
            "vendor": str(OUTPUT / "vendor"), "cargo_home": str(OUTPUT / "cargo_home"),
            "target": str(OUTPUT / "target"), "golden_dir": str(GOLDEN),
            "original_runtime_source": str(OLD_SOURCE)}
        need(freeze["schema"] == "hepta.joint-affine-golden.rust2-freeze.v1" and
            plan["schema"] == "hepta.joint-affine-golden.rust2-plan.v1" and
            freeze["paths"] == plan["paths"] == paths and plan["limits"] == LIMITS and
            freeze["external_files"] == plan["external"] and len(plan["external"]) == 35,
            "all_current_roots_and_limits_same")
        need(set(authority) == {"schema", "approved", "source_freeze_sha256", "paths", "limits",
            "producer_H", "source_publication", "Cargo_calls", "new_tests"} and
            authority["schema"] == "hepta.joint-affine-golden.rust2-authority.v1" and
            authority["approved"] is True and authority["source_freeze_sha256"] == sys.argv[2] and
            authority["paths"] == paths and authority["limits"] == LIMITS and
            authority["producer_H"] == plan["producer_H"] and authority["Cargo_calls"] == 1 and
            authority["new_tests"] == plan["names"] and type(authority["source_publication"]) is str and
            len(authority["source_publication"]) == 40 and
            set(authority["source_publication"]) <= set("0123456789abcdef"),
            "only_Root_authorized_exact_stage")
        for name in OLD_PY:
            boot(OLD_SOURCE / name, OLD_PINS[name])
            need(plan["external"][str(OLD_SOURCE / name)] == OLD_PINS[name],
                 "retained_original_owner_module_pin")
        sys.path[:0] = [str(SOURCE), str(OLD_SOURCE)]
        bio = importlib.import_module("byte_inputs")
        checks = importlib.import_module("worker_checks")
        profile_module = importlib.import_module("build_profile")
        prep_module = importlib.import_module("golden_prepare")
        test_module = importlib.import_module("golden_checks")
        for name in ("byte_inputs", "worker_checks", "build_profile", "owned_command"):
            need(Path(sys.modules[name].__file__).resolve() == OLD_SOURCE / (name + ".py"),
                 "original_import_path:" + name)
        for name in ("golden_prepare", "golden_checks"):
            need(Path(sys.modules[name].__file__).resolve() == SOURCE / (name + ".py"),
                 "new_import_path:" + name)
        need(bio.SOURCE == OLD_SOURCE and not checks.OBSERVED and not checks.RESERVATIONS and
            bio.READ_CAP == LIMITS["read_bytes"] and bio.READ_CALL_CAP == LIMITS["read_calls"] and
            bio.WRITE_CAP == LIMITS["python_write_bytes"], "original_IO_and_fresh_owner")
        meter = test_module.Meter(OUTPUT)
        preparation = prep_module.new_work()
        expected_inputs = {**plan["external"], **{str(SOURCE / n): p for n, p in freeze["files"].items()},
                           str(SOURCE / "SOURCE_FREEZE.json"): pin(fr), str(AUTH_PATH): pin(ar)}
        for path, expected in expected_inputs.items():
            raw, observed = read(Path(path), expected, WORK)
            raw_inputs[path] = raw
            result["inputs_before"][path] = observed
        result["source_freeze"], result["authority"] = pin(fr), pin(ar)
        result["producer"] = admit_numpy(json.loads(raw_inputs[str(GOLDEN / "RESULT.json")]),
            json.loads(raw_inputs[str(GOLDEN / "MANIFEST.json")]), plan)
        marker = pin((json.dumps(plan["workspace_after"], sort_keys=True, separators=(",", ":"),
                                allow_nan=False) + "\n").encode())["sha256"]
        need(marker == plan["source_binding_digest"], "full_current_source_binding_marker")
        expected_profile = json.loads(raw_inputs[str(PROFILE)])
        current = profile_module.snapshot(WORK)
        result["compiler_snapshots"]["before"] = put("COMPILER_BEFORE.json", current)
        need(current == expected_profile and current["target"] == "x86_64-unknown-linux-gnu",
             "full_current_compiler_epoch_before")
        result["phases"][phase], phase = "completed", "prepare"
        result["phases"][phase] = "started"
        workspace, vendor_expected, config = prep_module.prepare(plan,
            raw_inputs[str(SOURCE / "ORIGINAL_WORKSPACE.b64")],
            raw_inputs[str(SOURCE / "joint_native_full_tests.rs")], raw_inputs,
            OUTPUT, WORK, preparation)
        result["ancestor_configs_before"] = no_ancestor_configs(workspace / "codex-rs", WORK)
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
            "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1",
            "HEPTA_TASK_NATIVE_SOURCE_DIGEST": marker,
            "HEPTA_JOINT_AFFINE_GOLDEN_DIR": str(GOLDEN)}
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
        if preparation is not None and preparation["workspace_after"] is not None:
            close_check("workspace_after", lambda: bio.tree_identities(
                OUTPUT / "workspace", plan["workspace_after"], FINAL))
        if vendor_expected is not None:
            close_check("vendor_after", lambda: bio.tree_identities(OUTPUT / "vendor", vendor_expected, FINAL))
        if config is not None:
            def config_after():
                raw, _ = read(OUTPUT / "cargo_home/config.toml", pin(config), FINAL)
                need(raw == config and not os.path.lexists(OUTPUT / "cargo_home/config"),
                     "unchanged_only_owned_cargo_config")
                result["ancestor_configs_after"] = no_ancestor_configs(workspace / "codex-rs", FINAL)
                need(result["ancestor_configs_after"] == result["ancestor_configs_before"],
                     "same_ancestor_configuration_absence")
            close_check("configuration_after", config_after)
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
        result["preparation_summary"] = {key: preparation[key] for key in
            ("prepared", "directories_created", "inflated_bytes", "payload_bytes",
             "tar_members", "regular_members", "archives", "vendor_packages")}
        result["preparation_summary"].update(
            write_attempts=len(preparation["writes"]),
            complete_writes=sum(row["complete"] is True for row in preparation["writes"]),
            last_write=None if not preparation["writes"] else preparation["writes"][-1])
        close_check("save_preparation", lambda: result.update(
            preparation=put("PREPARATION.json", preparation)))
    result["tests"] = None if test_module is None else test_module.OBSERVED
    result["commands"] = [] if checks is None else checks.OBSERVED
    result["owned_stdout_reservations"] = [] if checks is None else checks.RESERVATIONS
    result["passed_cases"] = 0 if test_module is None else sum(
        row["passed"] is True for row in test_module.OBSERVED["cases"])
    result["passed"] = result["passed"] and result["first_error"] is None and result["passed_cases"] == 2
    result["original_owner_metadata_reservation_bytes"] = OWNER_METADATA_RESERVED
    result["IO_before_RESULT"] = None if bio is None else dict(bio.IO)
    result["bootstrap_IO"] = BOOT
    result["python_cleanup"] = [] if bio is None else list(bio.CLEANUP)
    result["disk"] = None if meter is None else meter.report()
    result["wall_ns_before_RESULT"] = int((time.monotonic() - START) * 1000000000)
    frozen = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    snapshot = json.loads(frozen)
    result_pin = put("RESULT.json", snapshot)
    if bio is not None:
        actual = bio.raw_file(OUTPUT / "RESULT.json", FINAL, 6 * 1024 ** 2)
        need(actual == frozen and json.loads(actual) == snapshot, "whole_result_bytes_and_snapshot")
        files = {}
        json_bytes = 0
        for path in sorted(OUTPUT.iterdir()):
            bio.check_time(FINAL)
            if path.is_dir() and not path.is_symlink():
                need(path.name in ("workspace", "vendor", "cargo_home", "target", "tmp"),
                     "only_declared_generated_directories")
                continue
            need(not path.is_symlink(), "ordinary_evidence_file")
            files[path.name] = bio.file_identity(path, FINAL, 32 * 1024 ** 2)
            if path.suffix == ".json":
                json_bytes += files[path.name]["bytes"]
            need(len(files) <= 64 and sum(p["bytes"] for p in files.values()) <= 64 * 1024 ** 2,
                 "retained_evidence_output_count_and_bytes")
        manifest = put("OUTPUT_MANIFEST.json", {"files": files,
            "generated_trees": {"workspace": "PREPARATION.json/workspace_after",
                "vendor": "PREPARATION.json/vendor_before", "target": "RESULT.json/artifact_before"},
            "target_other_files": "disk-sampled build outputs retained; not all content-hashed"})
        need(json_bytes + manifest["bytes"] <= LIMITS["controlled_metadata_bytes"] and
            bio.file_identity(OUTPUT / "OUTPUT_MANIFEST.json", FINAL, 6 * 1024 ** 2) == manifest,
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

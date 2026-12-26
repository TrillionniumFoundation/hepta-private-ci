"""Isolated HIA portfolio: accepted new machine binding, original Owner, four exact tests."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-pen-portfolio-hia-282018167c22-v1")
SOURCE = ROOT / "source_v2"
OUTPUT = ROOT / "run_v2"
AUTH_PATH = ROOT / "transport_v2/AUTH.json"
OLD_SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1")
PARENT_PORTFOLIO = Path("/home/qian-qi/.cache/ndu-pen-portfolio-isolated-282018167c22-v1/run_v1")
PROFILE = Path("/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json")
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
    "owner_commands": 6,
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
SOURCE_NAMES = {"run_pen_hia.py", "pen_prepare.py", "pen_checks.py", "hia_binding.py",
                "HIA_REQUEST_TEMPLATES.json", "PEN_PLAN.json",
                "SOURCE_BUNDLE_01.json", "SOURCE_BUNDLE_02.json",
                "SOURCE_BUNDLE_03.json", "SOURCE_BUNDLE_04.json"}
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
OWNER_METADATA_RESERVED = 6 * (1024 ** 2 + 65536)
META_RESERVED = OWNER_METADATA_RESERVED
START = time.monotonic()
WORK, FINAL = START + 540, START + 580
bio = checks = profile_module = prep_module = test_module = binding_module = None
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
    caps = {"PREPARATION.json": 786432, "COMPILER_BEFORE.json": 64682,
        "COMPILER_AFTER.json": 64682, "HIA_RECORDS.json": 262144, "RESULT.json": 131072,
        "HIA_ADMISSION.json": 65536, "OUTPUT_MANIFEST.json": 65536, "FINALIZATION_FAILED.json": 65536}
    need(name in caps and len(raw) <= caps[name] and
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


def portfolio_parent_inputs(authority, result, plan):
    binding = authority["portfolio_parent"]
    need(binding == plan["portfolio_parent"]["binding"], "fixed_accepted_portfolio_parent")
    need(type(binding) is dict and set(binding) == {"result", "manifest", "authority", "H", "publication"},
         "complete_Root_actual_portfolio_parent_binding")
    for key in ("result", "manifest", "authority"):
        item = binding[key]
        need(type(item) is dict and set(item) == {"bytes", "sha256"} and
             type(item["bytes"]) is int and 0 < item["bytes"] <= 6 * 1024 ** 2 and
             type(item["sha256"]) is str and len(item["sha256"]) == 64 and
             set(item["sha256"]) <= set("0123456789abcdef"), "bounded_actual_parent_pin")
    h = binding["H"]
    need(type(h) is dict and set(h) == {"job_id", "request_digest", "exit_code", "complete",
         "durable", "terminal", "stdout_eof", "stderr_eof", "cancelled", "timed_out"} and
         type(h["job_id"]) is str and 0 < len(h["job_id"]) <= 128 and
         type(h["request_digest"]) is str and len(h["request_digest"]) == 64 and
         set(h["request_digest"]) <= set("0123456789abcdef") and
         type(h["exit_code"]) is int and h["exit_code"] == 0 and
         all(h[k] is True for k in ("complete", "durable", "terminal", "stdout_eof", "stderr_eof")) and
         all(h[k] is False for k in ("cancelled", "timed_out")) and
         type(binding["publication"]) is str and len(binding["publication"]) == 40 and
         set(binding["publication"]) <= set("0123456789abcdef"),
         "Root_observed_original_portfolio_H_complete_success")
    expected = {PARENT_PORTFOLIO / "RESULT.json": binding["result"],
                PARENT_PORTFOLIO / "OUTPUT_MANIFEST.json": binding["manifest"]}
    need(plan["portfolio_parent"]["output_root"] == str(PARENT_PORTFOLIO),
         "fixed_original_portfolio_output_root")
    result["portfolio_parent"] = {"admitted": False, "binding": binding, "facts": None}
    return {str(path): value for path, value in expected.items()}


def admit_portfolio_parent(raw_inputs, result, plan):
    parent = json.loads(raw_inputs[str(PARENT_PORTFOLIO / "RESULT.json")])
    manifest = json.loads(raw_inputs[str(PARENT_PORTFOLIO / "OUTPUT_MANIFEST.json")])
    contract, binding = plan["portfolio_parent"], result["portfolio_parent"]["binding"]
    need(contract["lock_pin"] == plan["workspace_after"]["codex-rs/Cargo.lock"] and
         contract["root_cargo_pin"] == plan["workspace_after"]["codex-rs/Cargo.toml"],
         "same_frozen_lock_and_profile_workspace_as_actual_portfolio_parent")
    need(parent["schema"] == "hepta.pen-portfolio.isolated-result.v1" and
         parent["passed"] is True and parent["passed_cases"] == 3 and
         parent["first_error"] is None and parent["cleanup_errors"] == parent["python_cleanup"] == [] and
         parent["phases"] == {"admission": "completed", "prepare": "completed", "rust": "completed"} and
         parent["source_freeze"] == contract["source_freeze"] and
         parent["authority"] == binding["authority"] and
         manifest["files"]["RESULT.json"] == binding["result"],
         "actual_portfolio_parent_full_success_and_pins")
    need(len(parent["inputs_before"]) == 43 and
         parent["inputs_before"] == parent["inputs_after"] and
         parent["inputs_before"][str(PROFILE)]["pin"] == plan["compiler_epoch"]["current_profile"] and
         parent["compiler_snapshots"]["before"] == parent["compiler_snapshots"]["after"] and
         manifest["files"]["COMPILER_BEFORE.json"] == parent["compiler_snapshots"]["before"] and
         manifest["files"]["COMPILER_AFTER.json"] == parent["compiler_snapshots"]["after"],
         "actual_portfolio_parent_complete_input_compiler_epoch")
    need(parent["scope"]["source_files"] == 183 and parent["scope"]["source_bytes"] == 1987197 and
         parent["preparation_summary"]["prepared"] is True and
         parent["tests"]["compile"] == parent["tests"]["listing"] == "completed" and
         parent["tests"]["actual_list_names"] and
         set(parent["tests"]["actual_list_names"]) == set(contract["exact_names"]) and
         len(parent["tests"]["actual_list_names"]) == 3 and
         [r["name"] for r in parent["tests"]["cases"]] == contract["exact_names"] and
         all(r["passed"] is True and r["status"] == "completed" and r["first_error"] is None
             for r in parent["tests"]["cases"]) and
         parent["tests"]["portfolio_assertions_complete"] is True and
         parent["scope"]["PEN_source_index"] == contract["source_index"] and
         parent["point_parent"]["admitted"] is True,
         "actual_portfolio_parent_complete_cases_and_source")
    command_names = ["compile_real_pen_portfolio", "pen_portfolio_list",
                     "pen_portfolio_case1", "pen_portfolio_case2", "pen_portfolio_case3"]
    need([r["name"] for r in parent["commands"]] == command_names and
         all(r["complete"] is True for r in parent["commands"]) and
         all(parent["artifact_before"][k] == parent["artifact_after"][k]
             for k in ("path", "pin", "metadata")),
         "actual_portfolio_parent_five_closed_Owners_and_artifact")
    result["portfolio_parent"].update(admitted=True, facts={
        "source_freeze": parent["source_freeze"], "authority": parent["authority"],
        "passed_cases": parent["passed_cases"], "commands": command_names,
        "compiler_snapshots": parent["compiler_snapshots"],
        "artifact": {k: parent["artifact_after"][k] for k in ("path", "pin", "metadata")},
        "workspace_files": 183, "workspace_bytes": 1987197,
        "lock_pin": contract["lock_pin"], "root_cargo_pin": contract["root_cargo_pin"],
        "result_pin": binding["result"], "manifest_pin": binding["manifest"],
        "all_prior_output_bytes_read": False,
        "scope": "Two complete parent files consumed; other parent outputs/H were accepted and pinned by Root."})



def main():
    global bio, checks, profile_module, prep_module, test_module, binding_module, LAST_RESULT, OUTPUT_CREATED
    OUTPUT.mkdir(mode=0o700)
    OUTPUT_CREATED = True
    result = {"schema": "hepta.pen-hia.isolated-result.v1", "passed": False,
        "first_error": None, "cleanup_errors": [], "passed_cases": 0,
        "phases": {n: "not_run" for n in ("admission", "prepare", "rust")},
        "inputs_before": {}, "inputs_after": {}, "compiler_snapshots": {},
        "python_model_calls": 0, "old_worker40_replayed": False,
        "Native35_replayed": False, "artifact_before": None, "artifact_after": None,
        "portfolio_parent": None, "hia_admission": None}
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
        need(Path(__file__).resolve() == SOURCE / "run_pen_hia.py" and
            ROOT.resolve(strict=True) == ROOT, "canonical_fixed_runtime_paths")
        fr, ar = boot(SOURCE / "SOURCE_FREEZE.json"), boot(AUTH_PATH)
        need(pin(fr)["sha256"] == sys.argv[2] and pin(ar)["sha256"] == sys.argv[4],
             "Root_fixed_freeze_authority")
        freeze, authority = json.loads(fr), json.loads(ar)
        need(set(freeze["files"]) == SOURCE_NAMES, "ten_exact_payloads")
        for name, expected in freeze["files"].items():
            boot(SOURCE / name, expected)
        plan = json.loads(boot(SOURCE / "PEN_PLAN.json", freeze["files"]["PEN_PLAN.json"]))
        paths = {"root": str(ROOT), "source_root": str(SOURCE), "output_root": str(OUTPUT),
            "authority": str(AUTH_PATH), "workspace": str(OUTPUT / "workspace"),
            "vendor": str(OUTPUT / "vendor"), "cargo_home": str(OUTPUT / "cargo_home"),
            "target": str(OUTPUT / "target"),
            "original_runtime_source": str(OLD_SOURCE)}
        need(freeze["schema"] == "hepta.pen-hia.isolated-freeze.v1" and
            plan["schema"] == "hepta.pen-hia.isolated-plan.v1" and
            freeze["paths"] == plan["paths"] == paths and plan["limits"] == LIMITS and
            freeze["external_files"] == plan["external"] and len(plan["external"]) == 31,
            "all_current_roots_and_limits_same")
        need(set(authority) == {"schema", "approved", "source_freeze_sha256", "paths", "limits",
            "source_publication", "Cargo_calls", "new_tests", "portfolio_parent", "hia"} and
            authority["schema"] == "hepta.pen-hia.isolated-authority.v1" and
            authority["approved"] is True and authority["source_freeze_sha256"] == sys.argv[2] and
            authority["paths"] == paths and authority["limits"] == LIMITS and
            authority["Cargo_calls"] == 1 and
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
        prep_module = importlib.import_module("pen_prepare")
        test_module = importlib.import_module("pen_checks")
        binding_module = importlib.import_module("hia_binding")
        for name in ("byte_inputs", "worker_checks", "build_profile", "owned_command"):
            need(Path(sys.modules[name].__file__).resolve() == OLD_SOURCE / (name + ".py"),
                 "original_import_path:" + name)
        for name in ("pen_prepare", "pen_checks", "hia_binding"):
            need(Path(sys.modules[name].__file__).resolve() == SOURCE / (name + ".py"),
                 "new_import_path:" + name)
        need(bio.SOURCE == OLD_SOURCE and not checks.OBSERVED and not checks.RESERVATIONS and
            bio.READ_CAP == LIMITS["read_bytes"] and bio.READ_CALL_CAP == LIMITS["read_calls"] and
            bio.WRITE_CAP == LIMITS["python_write_bytes"], "original_IO_and_fresh_owner")
        bio.READ_CAP -= BOOT["read_bytes"]
        bio.READ_CALL_CAP -= BOOT["read_calls"] + LIMITS["owner_commands"]
        result["bootstrap_and_owner_call_reservation"] = {"bootstrap_bytes": BOOT["read_bytes"],
            "bootstrap_calls": BOOT["read_calls"], "owner_returned_stdout_read_calls": LIMITS["owner_commands"]}
        meter = test_module.Meter(OUTPUT)
        preparation = prep_module.new_work()
        expected_inputs = {**plan["external"], **{str(SOURCE / n): p for n, p in freeze["files"].items()},
                           str(SOURCE / "SOURCE_FREEZE.json"): pin(fr), str(AUTH_PATH): pin(ar),
                           **portfolio_parent_inputs(authority, result, plan),
                           **binding_module.inputs(authority, plan)}
        need(len(expected_inputs) == 51, "exact_current_and_actual_parent_inputs")
        for path, expected in expected_inputs.items():
            raw, observed = read(Path(path), expected, WORK)
            raw_inputs[path] = raw
            result["inputs_before"][path] = observed
        admit_portfolio_parent(raw_inputs, result, plan)
        binding_module.admit(raw_inputs, result, plan, authority, WORK)
        admitted = result["hia_admission"]
        result["hia_admission"] = {"admitted": True, "elf": admitted["elf"],
            "evidence": put("HIA_ADMISSION.json", admitted), "publication": admitted["publication"]}
        result["source_freeze"], result["authority"] = pin(fr), pin(ar)
        result["scope"] = {"PEN_source_index": plan["PEN_source_index"], "source_files": 186,
            "source_bytes": 2021952, "new_tests": plan["names"],
            "portfolio": "HIA selects one scalar action over original fixed backups, then the original two-output owner.",
            "new_FFI_if_complete": 80, "old_618_replayed": False,
            "complete_input_already_known": True, "physical_price": None,
            "planned_work_if_all_pass": plan["expected_source_work"],
            "actual_primitive_counter_dump": None, "failed_case_work_unobserved": True,
            "Root_JS_oracle_comparison": None, "real_task_utility": None}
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
            {name: raw_inputs[str(SOURCE / name)] for name in plan["source_bundles"]},
            raw_inputs, OUTPUT, WORK, preparation)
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
            "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"}
        env.update(PEN_HIA_ELF_BYTES=str(authority["hia"]["elf"]["bytes"]),
                   PEN_HIA_ELF_SHA256=authority["hia"]["elf"]["sha256"])
        result["approved_environment"] = env
        meter.sample(OUTPUT, WORK, strict=True)
        elf = {"path": str(binding_module.ELF), "pin": authority["hia"]["elf"],
               "metadata": result["inputs_before"][str(binding_module.ELF)]["metadata"]}
        test_module.run(plan, workspace, OUTPUT, env, current, WORK, meter, elf)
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
    if test_module is not None:
        close_check("save_HIA_records", lambda: result.update(hia_records=put(
            "HIA_RECORDS.json", {"schema": "hepta.pen-hia.observed-records.v1",
                "records": test_module.RECORDS,
                "all_four_accepted": test_module.OBSERVED["hia_assertions_complete"],
                "physical_price": None, "real_task_utility": None})))
    result["tests"] = None if test_module is None else test_module.OBSERVED
    result["commands"] = [] if checks is None else checks.OBSERVED
    result["owned_stdout_reservations"] = [] if checks is None else checks.RESERVATIONS
    result["passed_cases"] = 0 if test_module is None else sum(
        row["passed"] is True for row in test_module.OBSERVED["cases"])
    result["passed"] = result["passed"] and result["first_error"] is None and result["passed_cases"] == 4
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

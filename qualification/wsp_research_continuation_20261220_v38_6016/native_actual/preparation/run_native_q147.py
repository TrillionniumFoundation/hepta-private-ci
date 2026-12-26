"""One actual Q147 native L2 sweep plus exact posterior checking.
The frozen current-session process uses the same private-input limits. This worker
does not build an ELF, recompile the shared problem, create a model, or call DP.
"""
from pathlib import Path
import ctypes
import hashlib
import importlib
import json
import os
import platform
import resource
import stat
import struct
import sys
import time
import traceback

KEY = "wsp601614-q147-native-fixed-sweep-20261220-v1"
ROOT = Path(__file__).resolve().parent
START_CPU = time.process_time()
START_WALL = time.monotonic()
sys.dont_write_bytecode = True
OUT = None
EVIDENCE = None
PROTOCOL = None
ENTRIES = {}
ENTRY_CALL = None
COUNTERS = {"shared_decode_intents": 0, "shared_decodes_returned": 0,
            "exact_postcheck_intents": 0, "exact_postchecks_returned": 0,
            "full196_exact_norm_checks": 0, "full196_norm_summands": 0,
            "model_checkpoints_created": 0, "Actor_body_DP_training_calls": 0,
            "original_QP_or_common_compiler_calls": 0}
NATIVE = {}
SOURCE_MODULES = ("evidence_store", "shared_rows", "dual_layout", "dual_codec",
                  "native_sweep", "exact_projection_check")
LAST = {"stage": "module_loaded", "ordinal": 0}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()

def parse(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            need(key not in value, "duplicate JSON key")
            value[key] = item
        return value
    def bad(_):
        raise ValueError("nonfinite JSON token")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)

def stable_read(path, maximum):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path, "canonical absolute input path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= maximum, "bounded single-link regular input")
        parts = []
        remaining = before.st_size
        while remaining:
            raw = os.read(fd, min(1 << 20, remaining))
            need(raw, "complete input read")
            parts.append(raw)
            remaining -= len(raw)
        need(os.read(fd, 1) == b"", "no input trailing bytes")
        after = os.fstat(fd)
        current = path.lstat()
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns",
                  "st_mode", "st_nlink")
        need(all(getattr(before, n) == getattr(after, n) == getattr(current, n)
                 for n in fields), "input unchanged through complete read")
        return b"".join(parts)
    finally:
        os.close(fd)

def read_pin(root, pin, maximum=4 << 20):
    name = pin["name"]
    need(type(name) is str and Path(name).name == name and name not in (".", ".."),
         "pinned private input leaf")
    need(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= maximum, "input pin byte limit")
    raw = stable_read(root / name, maximum)
    need((len(raw), sha(raw)) == (pin["bytes"], pin["sha256"]), "complete pin: " + name)
    return raw

def budget(stage, ordinal=0):
    LAST.update(stage=stage, ordinal=ordinal)
    need(time.process_time() < 40
         and time.monotonic() - START_WALL < 55, "fixed internal CPU40/wall55 budget")

def event(stage, value):
    if stage.startswith("before_"):
        budget(stage, value.get("ordinal", 0))
    else:
        LAST.update(stage=stage, ordinal=value.get("ordinal", 0))
    record = {"phase": stage, "value": value, "last": dict(LAST),
              "worker_counts": dict(COUNTERS), "native_counts": dict(NATIVE),
              "source_entries": dict(ENTRIES)}
    EVIDENCE.event(canonical(record))

def metadata(name, value):
    return EVIDENCE.metadata(name, canonical(value))

def source_closure(p):
    need(set(p["source_files"]) == {m + ".py" for m in SOURCE_MODULES} | {"run_native_q147.py"},
         "complete closed worker and six source modules")
    pins = []
    for name, pin in sorted(p["source_files"].items()):
        need(name == pin["name"], "source key equals original leaf")
        raw = read_pin(ROOT, pin, 262144)
        pins.append({"name": name, "bytes": len(raw), "sha256": sha(raw)})
    return pins

def prohibit_unexpected_work():
    forbidden = {"numpy", "scipy", "torch", "jax", "tensorflow", "hepta",
                 "colab_cli", "google", "googleapiclient", "kaggle", "requests", "httpx",
                 "compile_same_q147_rows", "train_same_rows_adam", "dual_reference",
                 "functional_cases", "fp_word_oracle"}
    need(not any(name.split(".", 1)[0] in forbidden for name in sys.modules),
         "no numerical/model/SDK module inherited")
    denials = []
    def audit(name, args):
        if name.startswith("socket.") or name in {
                "subprocess.Popen", "os.system", "os.fork", "os.forkpty",
                "os.posix_spawn", "os.exec", "pty.spawn"}:
            denials.append(name)
            raise PermissionError("no additional process or network in native sweep")
        if name == "import" and args and str(args[0]).split(".", 1)[0] in forbidden:
            denials.append("import:" + str(args[0]))
            raise PermissionError("no numerical/model/compiler/SDK framework")
    sys.addaudithook(audit)
    return denials

def load_modules(p):
    modules = {}
    need(not any(name in sys.modules for name in SOURCE_MODULES), "fresh source module cache")
    sys.path.insert(0, str(ROOT))
    for name in SOURCE_MODULES:
        if name == "dual_layout" and name in sys.modules:
            module = sys.modules[name]
        else:
            need(name not in sys.modules, "fresh closed source import: " + name)
            module = importlib.import_module(name)
        need(Path(module.__file__).resolve() == ROOT / (name + ".py"),
             "actual source module origin")
        read_pin(ROOT, p["source_files"][name + ".py"], 262144)
        modules[name] = module
    return modules

def host_profile(p):
    need(platform.system() == "Linux" and platform.machine() == "x86_64",
         "qualified Linux x86_64 native ABI")
    need(sys.byteorder == "little" and sys.maxsize == (1 << 63) - 1,
         "little-endian 64-bit interpreter")
    need(ctypes.sizeof(ctypes.c_void_p) == ctypes.sizeof(ctypes.c_size_t)
         == ctypes.sizeof(ctypes.c_long) == 8, "LP64 pointer/size_t/long")
    glibc = os.confstr("CS_GNU_LIBC_VERSION")
    need(isinstance(glibc, str) and glibc.startswith("glibc "), "glibc fenv ABI")
    need(p["numeric_profile"] == {
        "name": "hia-dual-block-f64-seq-rne-v1",
        "arithmetic_profile_word": 1, "machine": "Linux-x86_64-little-LP64",
        "libc_fenv_layout": "glibc-x86_64-32bytes-MXCSR-at-28",
        "target_MXCSR": 8064, "caller_MXCSR_preserved": True,
        "ratio": "RN64(residual*RN64(1/computed_q)); not RN64 division",
        "kernel_sha256": "47f4415cf7a44cf34f2a255f756f1c805c3f281c76178e453983f5ff9d950f28",
    }, "unchanged qualified numeric profile")
    limits = {resource.RLIMIT_CPU: (45, 46),
              resource.RLIMIT_AS: (1 << 30, 1 << 30),
              resource.RLIMIT_FSIZE: (4 << 20, 4 << 20),
              resource.RLIMIT_NOFILE: (64, 64),
              resource.RLIMIT_CORE: (0, 0)}
    need(all(resource.getrlimit(k) == v for k, v in limits.items()),
         "unchanged normal private scientific-child limits")
    affinity = sorted(os.sched_getaffinity(0))
    need(len(affinity) == 1 and os.getpriority(os.PRIO_PROCESS, 0) == 15,
         "one actual CPU and nice15")
    need(len(list(Path("/proc/self/task").iterdir())) == 1, "one actual process thread")
    return {"Python": sys.version, "executable": str(Path(sys.executable).resolve()),
            "system": platform.system(), "machine": platform.machine(),
            "byteorder": sys.byteorder, "glibc": glibc, "LP64": True,
            "actual_rlimits": {str(k): list(v) for k, v in limits.items()},
            "affinity": affinity, "nice": 15, "actual_threads": 1,
            "fenv_layout_required": "glibc-x86_64-32bytes-MXCSR-at-28",
            "complete_fenv_byte_equality_claimed": False,
            "numeric_profile": p["numeric_profile"],
            "cgroup_aggregate_CPU_or_memory_quota_claimed": False,
            "new_seccomp_installation": False,
            "Python_process_network_framework_audit_enabled": True}

def load_data(p):
    private_root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    need(private_root.is_absolute() and private_root.resolve() == private_root,
         "normal carrier's private-input root")
    roles = p["private_inputs"]
    need(1 <= len(roles) <= 16, "normal private input count")
    names = [v["name"] for v in roles.values()]
    need(len(set(names)) == len(names), "one role per immutable input leaf")
    raw = {role: read_pin(private_root, item) for role, item in roles.items()}
    total = sum(len(b) for b in raw.values())
    need(total <= 8 << 20 and total == p["private_input_total_bytes"],
         "complete actual private-input total")
    required = {"old_H49", "fresh_H49", "fresh_gids", "identities", "rhs", "fixed_words",
                "R3_model", "forced_target", "shared_admission",
                "common_compile_report", "kernel"}
    need(required.issubset(raw), "complete mathematical and provenance roles")
    need(set(raw) - required == set(p["retained_only_input_roles"]),
         "every retained-only original proof role explicit")
    admission = parse(raw["shared_admission"])
    report = parse(raw["common_compile_report"])
    need(admission["schema"] == "hepta.q147.common-rows.native-consumption-admission.v1"
         and admission["complete_shared_compilation_succeeded"] is True
         and admission["lossless_native_row_metadata_admission_passed"] is True,
         "prior actual shared/metadata gates; no rerun here")
    need(admission["common_compile_report"] ==
         {"bytes": len(raw["common_compile_report"]), "sha256": sha(raw["common_compile_report"])},
         "same exact common report")
    required_counts = {"old_comparisons": 19959, "old_active": 8865, "old_constants": 11094,
                       "new_comparisons": 10322, "new_active": 4300, "new_constants": 6022,
                       "all_comparisons": 30281, "all_active": 13165, "all_constants": 17116,
                       "fixed_B_trust_checks": 16404}

    need(all(report[k] == v for k, v in required_counts.items()),
         "all original variable/fixed comparison and B-trust coverage")
    need(report["same_original_C_Q_words_sha256"] ==
         "c735eb651e4b44ed0d8f17b3b70a82da2868b60aca6280c7abae3743f20e4a56"
         and report["witness_selection_calls"] == report["new_interval_log_tanh_exp_calls"] == 0,
         "original independent C commitment and unchanged targets/intervals")
    need(report["actual_Actor_or_value_qualification"] is False
         and report["saved_RN_bound_values_recomputed"] is False,
         "honest retained-bound and quality scope")
    need(admission["R3_model"] ==
         {"bytes": len(raw["R3_model"]), "sha256": sha(raw["R3_model"])}
         and admission["forced_target"] ==
         {"bytes": len(raw["forced_target"]), "sha256": sha(raw["forced_target"])},
         "complete original model and forced-five target bytes")
    return private_root, raw, admission, report

def prepare_entry_counter(p):
    specs = {"shared_rows.py": ("decode_shared_rows", 1),
             "native_sweep.py": ("run_one_sweep", 1),
             "exact_projection_check.py": ("certify_projection_point", 1)}
    fixed = {name + "::" + function: cap for name, (function, cap) in specs.items()}
    fixed.update({"dual_codec.py::make_input": 27, "dual_codec.py::preflight": 27,
                  "dual_codec.py::parse_output": 27})
    need(p["source_entry_caps"] == fixed and sys.getprofile() is None,
         "closed entry caps and no inherited profiler")
    for label, cap in fixed.items():
        ENTRIES[label] = 0
    def invoke(label, function, *args, **kwargs):
        need(label in fixed, "closed explicit source entry")
        name, function_name = label.split("::")
        need(function.__code__.co_filename == str(ROOT / name)
             and function.__code__.co_name == function_name,
             "exact previously pinned source function")
        ENTRIES[label] += 1
        need(ENTRIES[label] <= fixed[label], "frozen source entry cap: " + label)
        return function(*args, **kwargs)
    return invoke

def counted_codec(codec):
    class CodecView:
        pass
    view = CodecView()
    for name in ("BINDING_ROLES", "OUT_MAGIC", "words", "encode_words"):
        setattr(view, name, getattr(codec, name))
    def wrap(name, function):
        def invoke(*args, **kwargs):
            return ENTRY_CALL("dual_codec.py::" + name, function, *args, **kwargs)
        return invoke
    for name in ("make_input", "preflight", "parse_output"):
        setattr(view, name, wrap(name, getattr(codec, name)))
    return view

def exact_radius(checker, x_words, fixed_B49, parent196):
    need(COUNTERS["full196_exact_norm_checks"] == 0, "one complete new-point R4 check")
    candidate_words = struct.unpack("<196Q", x_words + fixed_B49)
    parent_words = struct.unpack("<196Q", parent196)
    numerator = 0
    for candidate, parent in zip(candidate_words, parent_words):
        d = checker.finite_word_grid(candidate) - checker.finite_word_grid(parent)
        numerator += d * d
        COUNTERS["full196_norm_summands"] += 1
    COUNTERS["full196_exact_norm_checks"] += 1
    need(COUNTERS["full196_norm_summands"] == 196, "all original head coordinates")
    return {"full196_parent_norm_squared_exact": checker.exact_number(numerator, 2148),
            "original_R4_pass": numerator <= 16 << 2148,
            "summands": 196, "actual_original_B49_unchanged": True,
            "only_continuous_native_Q147_point": True, "F32_rounding_performed": False}

def decode_and_bind(modules, raw, admission, common_report):
    event("before_shared_byte_decode", {"no_common_compiler": True})
    COUNTERS["shared_decode_intents"] += 1
    components = {name: raw[name] for name in modules["shared_rows"].SIZES}
    expected = admission["decode_expectations"]
    need(expected["dense_A_sha256"] == common_report["A"]["sha256"]
         and expected["dense_rhs_sha256"] == common_report["rhs"]["sha256"]
         and expected["identities_canonical_sha256"] == common_report["identities_sha256"],
         "complete independent dense and row identity commitments")
    for name in ("q0", "lower", "upper"):
        need(common_report[name]["dtype"] == "<f8" and common_report[name]["shape"] == [147]
             and expected["fixed_components"][name] ==
             {k: common_report[name][k] for k in ("bytes", "sha256")},
             "same frozen directed endpoint and initializer words")
    decoded = ENTRY_CALL("shared_rows.py::decode_shared_rows",
                         modules["shared_rows"].decode_shared_rows,
                         components, expected, target="native")
    COUNTERS["shared_decodes_returned"] += 1
    need(decoded["metadata"] == admission["native_metadata"],
         "same actual prior lossless metadata gate; no new row order")
    need(decoded["metadata"]["native_matrix_sha256"] == PROTOCOL["native_matrix_sha256"],
         "fixed complete native problem SHA")
    metadata("DATA_BINDING.json", {"shared_admission_sha256": sha(raw["shared_admission"]),
             "original_common_report": common_report, "native_adapter": decoded["metadata"],
             "all_private_inputs_verified": True,
             "fixed_constant_rows_reused": 17116, "fixed_B_trust_rows_reused": 16404,
             "no_new_model_body_Belief_bound_or_target_computation": True})
    return decoded

def execute_science(modules, private_root, raw, admission, common_report, protocol_raw):
    decoded = decode_and_bind(modules, raw, admission, common_report)
    matrix, v = decoded["matrix"], decoded["v_words"]
    owner_profile = PROTOCOL["research_owner_generation_profile"]
    need(owner_profile["runtime_authenticated_owner_admission"] is False
         and owner_profile["production_owner_or_pointer_mutation"] is False,
         "standalone research binding does not impersonate MCP owner authority")
    need(PROTOCOL["exact_problem_sha256"] == admission["exact_problem_sha256"],
         "fixed complete mathematical problem")
    bindings = {
        "exact_problem_sha256": PROTOCOL["exact_problem_sha256"],
        "run_contract_sha256": sha(protocol_raw),
        "projected_ordered_rows_sha256": sha(matrix), "objective_v_sha256": sha(v),
        "initial_state_sha256": sha(v + v + bytes(13459 * 8)),
        "preceding_output_sha256": "0" * 64, "current_block_rows_sha256": "0" * 64,
        "owner_generation_profile_sha256": sha(canonical(owner_profile)),
    }
    result = ENTRY_CALL("native_sweep.py::run_one_sweep",
        modules["native_sweep"].run_one_sweep,
        private_root / PROTOCOL["private_inputs"]["kernel"]["name"],
        counted_codec(modules["dual_codec"]), matrix, v, bindings,
        NATIVE, event, EVIDENCE.put, stable_read)
    metadata("CALL_RESULTS.json", {"complete_sweep": True, "calls": result["calls"],
                                   "counts": result["counters"]})
    event("before_exact_posterior_check", {"all_native_rows_completed": 13459,
          "point_sha256": sha(result["x_words"]), "lambda_sha256": sha(result["lambda_words"]),
          "native_sweep_is_not_a_feasibility_or_optimality_guarantee": True})
    need(COUNTERS["exact_postcheck_intents"] == 0, "one exact posterior point")
    COUNTERS["exact_postcheck_intents"] += 1
    exact, slacks = ENTRY_CALL("exact_projection_check.py::certify_projection_point",
        modules["exact_projection_check"].certify_projection_point,
        matrix, 147, 13459, v, result["x_words"], result["lambda_words"])
    COUNTERS["exact_postchecks_returned"] += 1
    EVIDENCE.put("exact/all_slacks.signed3200le", slacks)
    radius = exact_radius(modules["exact_projection_check"], result["x_words"],
                          decoded["fixed_B49_words"], decoded["parent196_words"])

    need(exact["matrix_sha256"] == sha(matrix) and exact["point_x_sha256"] == sha(result["x_words"])
         and exact["nonnegative_lambda_sha256"] == sha(result["lambda_words"])
         and exact["counts"]["complete_rows"] == 13459
         and exact["slack_encoding"]["bytes"] == len(slacks) == 5383600,
         "whole actual point and all exact row slacks")
    posterior = {"projection": exact, "original_full196_radius": radius,
                 "fixed_constant_rows_reused": 17116, "fixed_B_trust_rows_reused": 16404,
                 "fixed_gates_require_exact_original_B49_and_saved_common_admission": True,
                 "same_linear_domain_and_radius_admitted":
                     exact["all_rows_exactly_feasible"] and radius["original_R4_pass"],
                 "rounded_F32_candidate_created": False,
                 "original_Linf_objective_equivalence": False,
                 "actual_Actor_value_OOS_or_deployment_qualified": False}
    metadata("POSTCHECK.json", posterior)
    event("exact_posterior_check_returned", {
        "exact_all_rows_feasible": exact["all_rows_exactly_feasible"],
        "negative_row_count": len(exact["negative_row_indices"]),
        "original_R4_pass": radius["original_R4_pass"],
        "exact_KKT": exact["exact_KKT"], "complete_slacks_sha256": sha(slacks)})
    need(ENTRIES == PROTOCOL["source_entry_caps"], "all and only frozen source entries")
    need(COUNTERS["shared_decode_intents"] == COUNTERS["shared_decodes_returned"] == 1
         and COUNTERS["exact_postcheck_intents"] == COUNTERS["exact_postchecks_returned"] == 1
         and NATIVE["target_call_intents"] == NATIVE["target_calls_returned"] == 27,
         "one retained-data decode, one sweep and one exact posterior check")
    return {
        "complete_native_sweep": True, "complete_exact_posterior_check": True,
        "point_x_sha256": sha(result["x_words"]), "lambda_sha256": sha(result["lambda_words"]),
        "last_actual_output_sha256": sha(result["last_actual_output"]),
        "all_rows_exactly_feasible": exact["all_rows_exactly_feasible"],
        "negative_row_count": len(exact["negative_row_indices"]),
        "original_R4_pass": radius["original_R4_pass"], "exact_KKT": exact["exact_KKT"],
        "feasible_objective_gap_upper_exact": exact["feasible_objective_gap_upper_exact"],
        "model_quality_or_production_admission": False,
        "one_sweep_convergence_or_feasibility_assumed": False,
        "full_original_Linf_LP_or_global_NDU_optimality_claimed": False,
    }

def terminal_cost():
    r = resource.getrusage(resource.RUSAGE_SELF)
    return {"process_CPU_seconds_since_process_start": time.process_time(),
            "worker_module_CPU_seconds": time.process_time() - START_CPU,
            "worker_module_wall_seconds": time.monotonic() - START_WALL,
            "self_maxrss_KiB": r.ru_maxrss, "aggregate_cgroup_claimed": False,
            "outer_carrier_or_collection_cost_included": False,
            "measurement_scope": "before terminal serialization and process exit"}

def emergency_result(value, owned_output):
    raw = canonical(value)
    need(len(raw) <= 131072, "bounded emergency terminal")
    if owned_output:
        fd = os.open(OUT / "RESULT.json",
                     os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd, view)
                need(n > 0, "complete emergency result")
                view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
    return raw

def main():
    global OUT, EVIDENCE, PROTOCOL, ENTRY_CALL
    owned_output = False
    profile_before = profile_after = None
    denials = []
    science = None
    manifest_pin = None
    try:
        need(ROOT.name == "native_program" and ROOT.parent == Path.cwd().resolve(),
             "normal carrier work directory")
        OUT = ROOT.parent / "scientific"
        OUT.mkdir(mode=0o700, exist_ok=False)
        owned_output = True
        protocol_raw = stable_read(ROOT / "PROTOCOL_FROZEN.json", 262144)
        PROTOCOL = parse(protocol_raw)
        need(PROTOCOL["schema"] == "hepta.q147-native-single-sweep.protocol.v1"
             and PROTOCOL["scientific_key"] == KEY, "one frozen task identity")
        need(PROTOCOL["target_calls"] == 27 and PROTOCOL["sweeps"] == 1
             and PROTOCOL["dimension"] == 147 and PROTOCOL["rows"] == 13459,
             "one original finite row schedule")
        sources = source_closure(PROTOCOL)
        denials = prohibit_unexpected_work()
        modules = load_modules(PROTOCOL)
        EVIDENCE = modules["evidence_store"].Evidence(OUT)
        expected_names = sorted(
            ["scientific/" + name for name in modules["evidence_store"].PART_NAMES]
            + ["scientific/" + name for name in modules["evidence_store"].META_CAPS]
            + ["local-input-bytes.json", "local-process-resources.json"])
        need(PROTOCOL["collected_artifacts"] == expected_names
             and PROTOCOL["collect_max_bytes"] == 32 << 20,
             "all17 declared artifacts and32MiB total collection")
        profile_before = host_profile(PROTOCOL)
        metadata("HOST_PROFILE.json", profile_before)
        private_root, raw, admission, common_report = load_data(PROTOCOL)

        metadata("SOURCE_MANIFEST.json", {
            "protocol_sha256": sha(protocol_raw), "source_files": sources,
            "private_inputs": PROTOCOL["private_inputs"],
            "private_input_total_bytes": sum(map(len, raw.values())),
            "source_code_carrier": "separate normal source payload, limit262144bytes",
            "retained_only_input_roles": PROTOCOL["retained_only_input_roles"],
            "native_build_or_old_qualification_repeated": False})
        need(PROTOCOL["execution_venue"] == "current_session_local_private_process"
             and PROTOCOL["official_cloud_attestation_claimed"] is False,
             "actual local carrier, no cloud attestation claim")
        ENTRY_CALL = prepare_entry_counter(PROTOCOL)
        event("before_one_native_proposer_sweep", {
            "shared_result_already_retained": True, "new_sweeps": 1,
            "new_target_cap": 27, "original_QP_or_Adam_calls": 0})
        science = execute_science(modules, private_root, raw, admission, common_report, protocol_raw)
        need(source_closure(PROTOCOL) == sources, "all original source bytes preserved")
        for role, item in PROTOCOL["private_inputs"].items():
            need(read_pin(private_root, item) == raw[role], "complete original input preserved")
        profile_after = host_profile(PROTOCOL)
        need(profile_after == profile_before and not denials,
             "host profile preserved and no forbidden action attempted")
        ENTRY_CALL = None
        manifest = EVIDENCE.finish_raw()
        need(manifest["all_objects_complete"] is True
             and manifest["completed_objects"] == 55
             and manifest["actual_raw_bytes"] == 29003840,
             "all original wires/actual outputs/all slacks retained")
        manifest_pin = metadata("PACK_MANIFEST.json", manifest)
        cost = terminal_cost()
        resource_pass = (cost["process_CPU_seconds_since_process_start"] <= 40
                         and cost["worker_module_wall_seconds"] <= 55)
        result = {
            "schema": "hepta.q147-native-single-sweep.result.v1", "scientific_key": KEY,
            "protocol_sha256": sha(protocol_raw), "scientific_steps_completed": True,
            "evidence_complete": True, "resource_gate_passed": resource_pass,
            "resource_gate_scope": "preterminal internal budget; actual outer exit and process attestation also required",
            "execution_completed": resource_pass, "exit_code": 0 if resource_pass else 1,
            "proposal": science, "pack_manifest": manifest_pin,
            "source_entries": dict(ENTRIES), "counts": dict(COUNTERS),
            "native_counts": dict(NATIVE), "cost": cost,
            "input_and_source_bytes_preserved": True, "host_profile_preserved": True,
            "quality_or_production_admission": False, "model_checkpoints_created": 0,
            "native_sweep_is_a_new_L2_proposer_not_the_original_Linf_LP": True,
            "forbidden_action_attempts": denials}
        metadata("RESULT.json", result)
        print(json.dumps({"key": KEY, "exit_code": result["exit_code"],
                          "target_calls_returned": NATIVE["target_calls_returned"],
                          "exact_linear_feasible": science["all_rows_exactly_feasible"],
                          "evidence_complete": True, "quality_admission": False},
                         sort_keys=True), flush=True)
        return result["exit_code"]

    except BaseException as error:
        ENTRY_CALL = None
        failures = []
        if EVIDENCE is not None and not EVIDENCE.closed:
            try:
                partial = EVIDENCE.finish_raw()
                manifest_pin = metadata("PACK_MANIFEST.json", partial)
            except BaseException as retention_error:
                failures.append({"phase": "partial_pack_retention",
                                 "type": type(retention_error).__name__,
                                 "message": str(retention_error)[:2000]})
        value = {
            "schema": "hepta.q147-native-single-sweep.result.v1", "scientific_key": KEY,
            "execution_completed": False, "exit_code": 1,
            "scientific_steps_returned_before_failure": science is not None,
            "evidence_complete": False, "exception_type": type(error).__name__,
            "message": str(error)[:2000], "traceback": traceback.format_exc()[-16000:],
            "last": dict(LAST), "source_entries": dict(ENTRIES),
            "counts": dict(COUNTERS), "native_counts": dict(NATIVE),
            "profile_before": profile_before, "profile_after": profile_after,
            "retention_failures": failures, "pack_manifest": manifest_pin,
            "forbidden_action_attempts": denials, "cost": terminal_cost(),
            "possible_native_calls_bound_by_persisted_intents_not_assumed_zero": True,
            "same_key_read_only_reconciliation_only": True, "automatic_retry_allowed": False,
            "quality_or_production_admission": False, "model_checkpoints_created": 0}
        try:
            if EVIDENCE is not None:
                metadata("RESULT.json", value)
            else:
                emergency_result(value, owned_output)
        except BaseException as final_error:
            failures.append({"phase": "terminal_retention", "type": type(final_error).__name__,
                             "message": str(final_error)[:2000]})
        print(json.dumps({"key": KEY, "exit_code": 1, "last": LAST,
                          "error": type(error).__name__, "message": str(error)[:2000],
                          "counts": COUNTERS, "native_counts": NATIVE,
                          "retention_failures": failures},
                         sort_keys=True), flush=True)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())


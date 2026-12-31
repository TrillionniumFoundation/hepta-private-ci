"""One reviewed exact lift on fixed bytes. No models, numerical packages or retries."""
import base64
import hashlib
import json
import os
import re
import resource
import signal
import stat
import sys
import time
import types
from fractions import Fraction

BOOT = time.monotonic()
SOURCE_NAMES = ("affine_contract.py", "affine_linear.py", "affine_lift.py",
                "wire_process_cleanup_v2.py", "affine_actual_spec.py",
                "affine_actual_inputs.py", "affine_actual_run.py")
FD_OWNED = set()
TRACE = {"schema": "pft.exact-affine.actual-execution-trace.v1",
         "preparation": {}, "core": {}, "core_calls_attempted": 0,
         "core_calls_returned": 0, "module_loads_attempted": 0,
         "module_loads_returned": 0, "output_writes": {}}
IO = {"reads_attempted": 0, "reads_returned": 0, "reads_validated": 0, "bytes_read": 0}


def need(value, code):
    if not value:
        raise ValueError(code)


def error_record(stage, error):
    return {"stage": stage, "type": type(error).__name__, "code": str(error)[:240]}


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def strict_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(type(key) is str and key not in out, "DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    def reject(unused):
        raise ValueError("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def read_bound(path, cap, expected=None):
    IO["reads_attempted"] += 1
    need(IO["bytes_read"] < 2097152, "TOTAL_INPUT_READ_CAP")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    FD_OWNED.add(fd)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "INPUT_REGULAR_CAP")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(cap + 1)
            IO["bytes_read"] += len(raw)
            IO["reads_returned"] += 1
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
             "INPUT_CHANGED_DURING_READ")
        need(len(raw) == before.st_size and len(raw) <= cap and IO["bytes_read"] <= 2097152,
             "INPUT_READ_EXTENT")
        observed = identity(raw)
        if expected is not None:
            need(observed == expected, "INPUT_SHA_OR_BYTES")
        IO["reads_validated"] += 1
        return raw, observed
    finally:
        FD_OWNED.discard(fd)
        os.close(fd)


def load_pinned(name, raw, path):
    need(name not in sys.modules, "MODULE_ALREADY_LOADED")
    TRACE["module_loads_attempted"] += 1
    module = types.ModuleType(name)
    module.__file__ = path
    sys.modules[name] = module
    exec(compile(raw, path, "exec"), module.__dict__)
    need(module.__file__ == path and sys.modules[name] is module, "MODULE_ORIGIN")
    TRACE["module_loads_returned"] += 1
    return module


class ExactJSON(json.JSONEncoder):
    def default(self, value):
        if type(value) is Fraction:
            return {"numerator_hex": format(value.numerator, "x"),
                    "denominator_hex": format(value.denominator, "x")}
        return super().default(value)


def write_json(out, name, value, cap):
    temporary = os.path.join(out, name + ".partial")
    target = os.path.join(out, name)
    need(not os.path.lexists(temporary) and not os.path.lexists(target), "OUTPUT_ALREADY_EXISTS")
    record = {"attempted": 1, "chunks_written": 0, "bytes_written": 0, "completed": 0}
    TRACE["output_writes"][name] = record
    encoder = ExactJSON(sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    digest = hashlib.sha256()
    with open(temporary, "xb") as stream:
        for text in encoder.iterencode(value):
            raw = text.encode("ascii")
            need(record["bytes_written"] + len(raw) + 1 <= cap, "OUTPUT_BYTE_CAP")
            wrote = stream.write(raw)
            record["bytes_written"] += wrote
            need(wrote == len(raw), "OUTPUT_SHORT_WRITE")
            record["chunks_written"] += 1
            digest.update(raw)
        wrote = stream.write(b"\n")
        record["bytes_written"] += wrote
        need(wrote == 1, "OUTPUT_SHORT_NEWLINE")
        digest.update(b"\n")
        stream.flush()
    need(not os.path.lexists(target), "OUTPUT_FINAL_EXISTS")
    os.rename(temporary, target)
    record.update(completed=1, sha256=digest.hexdigest())
    return {"bytes": record["bytes_written"], "sha256": record["sha256"]}


def install_guard(reads, out, names):
    reads = set(reads)
    writes = {os.path.join(out, name + ".partial") for name in names}
    renames = {(os.path.join(out, name + ".partial"), os.path.join(out, name)) for name in names}
    def guard(event, args):
        if event == "open":
            path, unused_mode, flags = args
            # fdopen wraps an already owned descriptor; it opens no new path.
            if type(path) is int:
                need(path in FD_OWNED, "OWNED_DESCRIPTOR_REQUIRED")
                return
            need(type(path) is str, "OPEN_PATH_TYPE")
            path = os.path.abspath(path)
            writing = flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
            if writing:
                need(path in writes and flags & os.O_EXCL and not flags & os.O_APPEND,
                     "WRITE_ROSTER")
            else:
                need(path in reads, "READ_ROSTER")
        if event == "os.rename":
            need((os.path.abspath(args[0]), os.path.abspath(args[1])) in renames,
                 "RENAME_ROSTER")
        if event in ("os.remove", "os.rmdir", "os.mkdir", "os.symlink", "os.link",
                     "subprocess.Popen", "os.system", "os.fork", "os.forkpty",
                     "os.exec", "os.posix_spawn", "os.posix_spawnp", "ctypes.dlopen"):
            raise ValueError("MUTATION_PROCESS_OR_NATIVE_LOAD_FORBIDDEN")
        if event.startswith("socket."):
            raise ValueError("NETWORK_FORBIDDEN")
        if event == "import" and args[0].split(".")[0] in (
                "numpy", "scipy", "torch", "transformers", "safetensors"):
            raise ValueError("NUMERIC_OR_MODEL_IMPORT_FORBIDDEN")
    sys.addaudithook(guard)


def deadline(unused_signal, unused_frame):
    raise TimeoutError("CHILD_CPU_SOFT_OR_COOPERATIVE_WALL")


def observed_limits(spec):
    need(sys.platform.startswith("linux") and hasattr(os, "wait4"), "LINUX_WAIT4_REQUIRED")
    cpu = resource.getrlimit(resource.RLIMIT_CPU)
    memory = resource.getrlimit(resource.RLIMIT_AS)
    file_limit = resource.getrlimit(resource.RLIMIT_FSIZE)
    need(0 < cpu[0] <= 450 and cpu[0] <= cpu[1] <= 460, "CPU_LIMIT_NOT_ENFORCED")
    need(0 < memory[0] <= memory[1] <= 536870912, "AS_LIMIT_NOT_ENFORCED")
    need(0 < file_limit[0] <= file_limit[1] <= spec.LIMITS["witness_bytes"],
         "FILE_LIMIT_NOT_ENFORCED")
    affinity = sorted(os.sched_getaffinity(0))
    need(len(affinity) == 1 and os.nice(0) >= 15, "CPU_AFFINITY_OR_NICE")
    signal.signal(signal.SIGXCPU, deadline)
    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 475 - (time.monotonic() - BOOT)))
    return {"cpu_seconds": list(cpu), "address_space_bytes": list(memory),
            "file_size_bytes": list(file_limit), "cpu_affinity": affinity,
            "nice": os.nice(0), "cooperative_wall_seconds": 475}


def main():
    report = {"schema": "pft.exact-affine.actual-summary.v1", "status": "entered",
              "completed": False, "errors": [], "model_calls": 0, "npz_decodes": 0,
              "checkpoint_reads": 0, "new_f32_casts": 0, "model_parameter_installs": 0,
              "automatic_retry": False, "physical_network_bytes": 0,
              "physical_execution": "one process, four serial physical-coordinate blocks",
              "whole_child_cost_authority": "outer owned-child wait4, not this checkpoint"}
    code, result, spec, sources, before, post_paths = 2, None, None, {}, {}, {}
    out = None
    try:
        need(len(sys.argv) == 5, "ARGUMENT_COUNT")
        base = os.path.abspath(sys.argv[1])
        freeze_path = os.path.abspath(sys.argv[2])
        freeze_sha, out = sys.argv[3], os.path.abspath(sys.argv[4])
        need(os.path.isdir(out) and not os.path.islink(out), "OWNED_OUTPUT_DIRECTORY")
        need(freeze_path == os.path.join(base, "ACTUAL_FREEZE.json"), "FREEZE_PATH")
        freeze_raw, freeze_id = read_bound(freeze_path, 32768)
        need(freeze_id["sha256"] == freeze_sha, "FREEZE_SHA")
        freeze = strict_json(freeze_raw)
        fields = {"schema", "sources", "inputs", "protocol", "core_caps", "limits",
                  "problem", "capsule_identity", "review_manifest", "source_commit",
                  "input_tree", "input_blob"}
        need(type(freeze) is dict and set(freeze) == fields and
             freeze["schema"] == "pft.exact-affine.actual-freeze.v1", "FREEZE_FIELDS")
        need(set(freeze["sources"]) == set(SOURCE_NAMES) and
             set(freeze["inputs"]) == {"AFFINE_INPUT_V1.json"}, "FREEZE_ROSTER")
        for name in SOURCE_NAMES:
            path = os.path.join(base, name)
            raw, ident = read_bound(path, 65536, freeze["sources"][name])
            before["source/" + name], sources[name] = ident, raw
            post_paths["source/" + name] = (path, 65536, ident)
        need(os.path.abspath(__file__) == os.path.join(base, "affine_actual_run.py"),
             "EXECUTING_RUNNER_ORIGIN")
        spec = load_pinned("affine_actual_spec", sources["affine_actual_spec.py"],
                           os.path.join(base, "affine_actual_spec.py"))
        inputs = load_pinned("affine_actual_inputs", sources["affine_actual_inputs.py"],
                             os.path.join(base, "affine_actual_inputs.py"))
        need(tuple(spec.SOURCE_FILES) == SOURCE_NAMES, "SPEC_SOURCE_ROSTER")
        for key in ("core_caps", "limits", "problem"):
            need(inputs.same(freeze[key], getattr(spec, key.upper())), "FREEZE_SEMANTICS_" + key)
        need(freeze["source_commit"] == spec.CORE_COMMIT and
             freeze["input_tree"] == spec.INPUT_TREE and freeze["input_blob"] == spec.INPUT_BLOB,
             "GIT_SOURCE_BINDING")
        for name, expected in spec.CORE_PINS.items():
            need(before["source/" + name] == expected, "QUALIFIED_CORE_BYTES_CHANGED")
        protocol_path = os.path.join(base, "EXECUTION_PROTOCOL.json")
        protocol_raw, protocol_id = read_bound(protocol_path, 32768, freeze["protocol"])
        protocol = strict_json(protocol_raw)
        need(inputs.same(protocol["problem"], spec.PROBLEM) and
             inputs.same(protocol["limits"], spec.LIMITS) and
             inputs.same(protocol["core_caps"], spec.CORE_CAPS) and
             protocol["normal_profile"] == spec.NORMAL_PROFILE and
             protocol["normal_contract_sha256"] == spec.NORMAL_CONTRACT_SHA,
             "PROTOCOL_SEMANTICS")
        input_path = os.path.join(base, "AFFINE_INPUT_V1.json")
        input_raw, input_id = read_bound(input_path, spec.LIMITS["input_file_bytes"], spec.INPUT_PIN)
        before.update(protocol=protocol_id, input=input_id, freeze=freeze_id)
        post_paths.update(protocol=(protocol_path, 32768, protocol_id),
                          input=(input_path, spec.LIMITS["input_file_bytes"], input_id),
                          freeze=(freeze_path, 32768, freeze_id))
        report.update(source_and_input_before=before, frozen_problem=spec.PROBLEM,
                      normal_profile=spec.NORMAL_PROFILE, core_commit=spec.CORE_COMMIT,
                      capsule_identity=spec.CAPSULE_PIN, input_identity=spec.INPUT_PIN,
                      installed_limits=observed_limits(spec),
                      python_runtime={"version": sys.version, "platform": sys.platform,
                                      "byteorder": sys.byteorder})
        core_modules = {}
        for module_name in ("affine_contract", "affine_linear", "affine_lift"):
            core_modules[module_name] = load_pinned(
                module_name, sources[module_name + ".py"], os.path.join(base, module_name + ".py"))
        contract = core_modules["affine_contract"]
        caps = [contract.MAX_D, contract.MAX_M, contract.MAX_K, contract.MAX_BLOCKS,
                contract.INPUT_BITS, contract.BIT_CAP, contract.WORK_CAP, contract.INPUT_HASH_BYTE_CAP]
        need(caps == [128, 44, 3, 16, 2048, 32768, 1500000, 8388608], "CORE_CAPS_CHANGED")
        names = ("CALL_INTENT.json", "AFFINE_WITNESS.private.json",
                 "AFFINE_TRACE.json", "AFFINE_SUMMARY.json")
        install_guard([p[0] for p in post_paths.values()], out, names)
        values = inputs.prepare(input_raw, freeze, TRACE["preparation"])
        K, P, B, Y, binding, stored, lineage = values
        report["binding"] = binding
        report["call_intent_identity"] = write_json(out, "CALL_INTENT.json",
            {"schema": "pft.exact-affine.call-intent.v1", "binding": binding,
             "core_calls_authorized": 1, "note": "pre-call intent is not proof of core entry"},
            spec.LIMITS["intent_bytes"])
        TRACE["core_calls_attempted"] = 1
        result = core_modules["affine_lift"].audit_affine_lift(
            K, P, B, Y, binding, dual=None, stored_f32=stored, trace=TRACE["core"])
        TRACE["core_calls_returned"] = 1
        need(TRACE["core"].get("completed") == 1 and result["all_original_constraints_verified"],
             "CORE_COMPLETION")
        report.update(scientific_outcome="exact_affine_result_returned",
            rank=result["rank"], ideal_optimum_objective=result["optimum_objective"],
            repaired_objective=result["repaired_objective"],
            exact_repaired_minus_optimum_gap=result["exact_optimum_gap"],
            distance_to_optimum_squared=result["distance_to_optimum_squared"],
            correction_squared_norm=result["correction_squared_norm"],
            common_dual_lower=result["dual_lower"], primal_dual_gap=result["primal_dual_gap"],
            physical_block_stationarity_squared=result["physical_block_stationarity_squared"],
            stored_f32_equalities_exact=result["provided_stored_f32"]["equalities_exact"],
            stored_f32_objective=result["provided_stored_f32"]["objective"],
            stored_optimum_gap_only_if_feasible=
                result["provided_stored_f32"]["optimum_gap_only_if_feasible"],
            core_scope_unchanged=result["scope"])
        code = 0
    except BaseException as error:
        report["errors"].append(error_record("run", error))
        if TRACE["core"].get("unreachable_witness_completed") == 1:
            report["scientific_outcome"] = "verified_unreachable_fixed_exact_equalities"
        else:
            report["scientific_outcome"] = "failed_or_incomplete"
    finally:
        report["status"] = "failed"
        after = {}
        for name, (path, cap, expected) in post_paths.items():
            try:
                unused, after[name] = read_bound(path, cap, expected)
            except BaseException as error:
                report["errors"].append(error_record("post_identity:" + name, error))
                code = 2
        report["source_and_input_after"] = after
        report["source_and_input_unchanged"] = len(before) == 10 and before == after
        if not report["source_and_input_unchanged"]:
            code = 2
        if spec is not None and out is not None:
            if result is not None:
                try:
                    report["witness_identity"] = write_json(out, "AFFINE_WITNESS.private.json",
                        {"schema": "pft.exact-affine.full-witness.v1", "result": result,
                         "lineage": lineage, "scope": "fixed exact affine problem; no new stored cast"},
                        spec.LIMITS["witness_bytes"])
                except BaseException as error:
                    report["errors"].append(error_record("witness_write", error))
                    code = 2
            try:
                trace_snapshot = dict(TRACE, output_writes={k: dict(v) for k, v in TRACE["output_writes"].items()},
                                      input_io=dict(IO))
                report["trace_identity"] = write_json(out, "AFFINE_TRACE.json", trace_snapshot,
                                                       spec.LIMITS["trace_bytes"])
            except BaseException as error:
                report["errors"].append(error_record("trace_write", error))
                code = 2
            try:
                usage = resource.getrusage(resource.RUSAGE_SELF)
                cost = {"wall_since_post_import_start_seconds": time.monotonic() - BOOT,
                        "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
                        "peak_rss_kib": usage.ru_maxrss}
            except BaseException as error:
                report["errors"].append(error_record("cost_checkpoint", error))
                cost, code = None, 2
            report.update(completed=code == 0 and not report["errors"],
                          core_calls_attempted=TRACE["core_calls_attempted"],
                          core_calls_returned=TRACE["core_calls_returned"], input_io=dict(IO),
                          output_writes_before_summary={k: dict(v) for k, v in TRACE["output_writes"].items()},
                          cost_before_summary_serialization=cost,
                          limits_of_claim={"softmax_optimality": False, "native_replay": False,
                              "whole_parent_weights_reread": False, "new_candidate_installed": False,
                              "held_out_protection_evaluated": False, "distributed_speedup": False})
            report["status"] = "completed" if report["completed"] else "failed"
            try:
                write_json(out, "AFFINE_SUMMARY.json", report, spec.LIMITS["summary_bytes"])
            except BaseException as error:
                report["errors"].append(error_record("summary_write", error))
                report.update(status="failed", completed=False)
                code = 2
        else:
            code = 2
        # Short fallback always retains failure/count information; full partial files stay owned.
        try:
            fallback = {"schema": report["schema"], "status": report.get("status", "failed"),
                        "completed": report["completed"], "errors": report["errors"][:16],
                        "core_calls_attempted": TRACE["core_calls_attempted"],
                        "core_calls_returned": TRACE["core_calls_returned"],
                        "core_stage": TRACE["core"].get("stage"),
                        "core_work_attempted": TRACE["core"].get("work_attempted")}
            sys.stdout.write(json.dumps(fallback, sort_keys=True, allow_nan=False) + "\n")
            sys.stdout.flush()
        except BaseException:
            code = 2
    return code


if __name__ == "__main__":
    raise SystemExit(main())

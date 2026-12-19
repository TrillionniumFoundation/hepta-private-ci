"""Consume fixed TT q data through native selectors and a verified VM batch.

No physical model, producer, LP, CDF, RNG, old synthetic cohort or new training.
Requires an independently pinned actual-data index and a separate supervisor.
"""
import time
START = time.monotonic()
import argparse
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import stat
import sys
import traceback
import types

BASE_PIN = {"bytes": 21417,
    "sha256": "cc6834cdeb253470d24539ebab0d1388b47ae4439e5aa061153188b79d5103b7",
    "git_blob": "3cd3cb5f164f874353d55e78fa98ab8249f01dde"}
REQUESTS_PIN = {
    "bytes": 11068,
    "sha256": "d1dcbd8febf2371105debf1efd3db0f64caf359cd7baa27c1178e7fbec8cf6af",
    "git_blob": "32882015cf66cdcf6ad7a1299f6af5529c0d5533"
}
PREPARED_PIN = {"bytes":5260,"sha256":"ada2c47ccc7d4d7b19c14da636841912698c8f8a4f20172d446d3e5e4c20437d","git_blob":"8fc44f4a2376ffce497b4a1b90c43a18ce4c32fe"}
ROLES = {20086: "optimistic_Rhi", 20085: "feasible_Rlo"}
CASE_LIMIT = 2 * 1024 ** 2


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def raw_source(path, pin):
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 65536,
         "ordinary bounded bootstrap source")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        raw = stream.read(65537)
        after = os.fstat(stream.fileno())
    key = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    need(key(info) == key(after) == key(path.lstat()) and identity(raw) == pin,
         "same authenticated bootstrap bytes")
    return raw


def loaded(name, raw, path):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    return module


def compact(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def compare(request, odds, entry, execute, host, variant, stream, output):
    row = {"state": request["state"], "role": ROLES[odds], "complete": False,
           "arguments": [str(x) for x in request["arguments"]],
           "expected": [str(x) for x in request["expected"]]}
    actual_vm = None
    try:
        variant["native_call_attempts"] += 1
        value = entry(*request["arguments"])
        variant["native_calls"] += 1
        need(type(value) is int and 0 <= value < 1 << 64, "raw native u64")
        row["native_word"] = str(value)
        n, d, mask, expected = request["expected"]
        need(value == expected and value >> 22 == n
             and ((value >> 5) & ((1 << 17) - 1)) == d and value & 31 == mask,
             "actual native whole-word does not match original host request")
        variant["vm_call_attempts"] += 1
        vm = execute(variant["export"], request["arguments"],
                     max_steps=175, max_heap_bytes=0, max_call_depth=1)
        variant["vm_calls"] += 1
        actual_vm = host.decimal_integers(vm)
        need(vm["status"] == "returned" and type(vm["result"]) is int
             and vm["result"] == value and vm["values"] == [value]
             and vm["steps"] == 175 and vm["word_bits"] == 64
             and all(type(x) is int and x == 0 for x in vm["resources"].values()),
             "actual VM whole-word or resource mismatch")
        template = dict(actual_vm)
        del template["result"], template["values"]
        if "vm_template" not in variant:
            variant["vm_template"] = template
            variant["vm_template_identity"] = host.write_json(
                output / (variant["export"] + ".vm_template.json"), template)
        need(template == variant["vm_template"], "VM non-result metadata changed")
        rebuilt = dict(template, result=str(value), values=[str(value)])
        need(compact(rebuilt) == compact(actual_vm), "lossless actual VM reconstruction")
        row["vm_word"] = str(value)
        row["vm_sha256"] = hashlib.sha256(compact(actual_vm)).hexdigest()
        variant["vm_lossless_reconstructions"] += 1
        row["complete"] = True
    except BaseException as exc:
        row["error"] = {"type": type(exc).__name__, "message": str(exc)}
        if actual_vm is not None:
            row["actual_vm_on_failure"] = actual_vm
        raise
    finally:
        raw = compact(row)
        need(len(raw) <= (768 if row["complete"] else 32768)
             and stream.tell() + len(raw) <= CASE_LIMIT, "bounded complete native evidence")
        stream.write(raw)
        stream.flush()


def run(args, result, deadline):
    base_path, request_path = args.root / "frozen_native_host.py", args.root / "tt_native_requests.py"
    base_raw, request_raw = raw_source(base_path, BASE_PIN), raw_source(request_path, REQUESTS_PIN)
    host = loaded("frozen_native_host", base_raw, base_path)
    request_api = loaded("tt_native_requests", request_raw, request_path)
    result["host_before"] = host.environment()
    own = host.read(Path(__file__).absolute(), cap=65536)
    need(identity(own)["sha256"] == args.worker_sha256, "externally pinned consumer source")
    pins = dict(host.PINS, **{"frozen_native_host.py": BASE_PIN, "tt_native_requests.py": REQUESTS_PIN,
        "TT_PRODUCER_SOURCE_MANIFEST.json": request_api.MATH_MANIFEST,
        "TT_ORIGINAL_INPUT_INDEX.json": request_api.MATH_INDEX,
        "prepared_scalar_batch.py": PREPARED_PIN, "consume_tt_native.py": identity(own)})
    raw = {name: host.read(args.root / name, pin) for name, pin in pins.items()}
    result["source_before"] = {name: identity(value) for name, value in raw.items()}
    index_raw = host.read(args.input_index, cap=65536)
    requests, admission = request_api.admit(args.actual_inputs, index_raw, args.input_index_sha256,
        raw["TT_PRODUCER_SOURCE_MANIFEST.json"], raw["TT_ORIGINAL_INPUT_INDEX.json"], host.read)
    result["input_admission"] = admission
    need(sum(map(len, raw.values())) + len(index_raw)
         + sum(v["bytes"] for v in admission["input_files"].values()) <= 2 * 1024 ** 2,
         "original two-MiB complete input envelope")
    result["old_cohort_calls_attempted"] = 0
    def old_forbidden(*unused_args, **unused_kwargs):
        result["old_cohort_calls_attempted"] += 1
        raise RuntimeError("old synthetic native cohort forbidden")
    host.run = host.main = host.host_rejections = host.compare_case = old_forbidden
    upstream, upstream_pins = host.stage_upstream(raw["upstream_bundle.json"], args.output)
    need(not any(n == "hepta" or n.startswith("hepta.") for n in sys.modules), "fresh Hepta imports")
    loader = host.CheckedModules(upstream, upstream_pins)
    sys.meta_path.insert(0, loader)
    sys.path.insert(0, str(upstream))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import verify_program
    from hepta.hia_program_native import emit_program_machine, compile_program_machine
    prepared_api = loaded("frozen_prepared_scalar_batch", raw["prepared_scalar_batch.py"],
                          args.root / "prepared_scalar_batch.py")
    with (args.output / "actual_request_results.jsonl").open("xb") as stream:
        for odds in (20086, 20085):
            host.tick(deadline)
            name = "bounded_odds_r" + str(odds) + "_b1000"
            variant = {"export": name, "role": ROLES[odds], "odds_numerator": str(odds),
                "odds_denominator": "1000", "native_call_attempts": 0, "native_calls": 0,
                "vm_call_attempts": 0, "vm_calls": 0, "vm_lossless_reconstructions": 0}
            result["variants"].append(variant)
            program = assemble_program(raw[name + ".hia"])
            independent = verify_program(raw[name + ".core.json"])
            need(program.canonical_bytes == independent.canonical_bytes, "unchanged assembly/Core")
            execute_prepared, batch_admission = prepared_api.prepare_scalar_batch(program.canonical_bytes)
            need(batch_admission["schema"] == "hepta.tt-prepared-scalar-batch.admission.v1"
                 and batch_admission["program_sha256"] == program.sha256
                 and batch_admission["input_sha256"] == program.input_sha256
                 and batch_admission["factory_full_verifier_admissions"] == 1
                 and batch_admission["public_verifier_modified"] is False
                 and batch_admission["runtime_result_cache"] is False
                 and batch_admission["fresh_original_machine_each_call"] is True, "prepared admission")
            variant["prepared_admission"] = batch_admission
            host.source_shape(program.as_dict(), name)
            (args.output / (name + ".canonical.json")).write_bytes(program.canonical_bytes)
            image = emit_program_machine(program)
            need(image.exports == (name,) and dict(image.function_frames) == {name: 1536}, "native frame")
            (args.output / (name + ".o")).write_bytes(image.object_bytes)
            library_path, commands, build = args.output / (name + ".so"), [], None
            try:
                build = compile_program_machine(image, program=program, output=library_path,
                    kind="shared", linker="/usr/bin/ld", timeout_seconds=min(15.0, deadline - time.monotonic()),
                    parent_death_guard=True, command_log=commands)
            finally:
                host.write_json(args.output / (name + ".build.json"), {"receipt": build, "commands": commands})
            host.tick(deadline)
            need(build["ok"] is True and build["status"] == "native_emitted_not_executed"
                 and build["toolchain"]["mode"] == "gnu-ld" and build["object_sha256"] == image.sha256
                 and build["parent_death_guarded_linker"] is True and len(commands) == 2
                 and all(c["status"] == "completed" and c["returncode"] == 0 for c in commands), "native build")
            binary = host.read(library_path)
            need(len(binary) == build["artifact_bytes"]
                 and hashlib.sha256(binary).hexdigest() == build["artifact_sha256"], "actual ELF bytes")
            variant["build"] = build
            library = ctypes.CDLL(str(library_path), mode=os.RTLD_NOW | os.RTLD_LOCAL)
            entry = getattr(library, name)
            entry.argtypes, entry.restype = [ctypes.c_uint64] * 6, ctypes.c_uint64
            for request in requests[odds]:
                host.tick(deadline)
                compare(request, odds, entry, execute_prepared, host, variant, stream, args.output)
            need(variant["native_calls"] == variant["vm_calls"]
                 == variant["vm_lossless_reconstructions"] == 1152, "complete actual request variant")
            need(host.read(library_path) == binary, "ELF changed during actual calls")
    result["loaded_modules"] = loader.loaded
    result["upstream_after"] = {n: identity(host.read(upstream / n, p)) for n, p in upstream_pins.items()}
    result["source_after"] = {n: identity(host.read(args.root / n, p)) for n, p in pins.items()}
    result["input_after"] = {n: identity(host.read(args.actual_inputs / n, p, cap=65536))
                             for n, p in admission["input_files"].items()}
    need(result["source_after"] == result["source_before"]
         and result["input_after"] == admission["input_files"]
         and host.read(args.input_index, cap=65536) == index_raw, "immutable original sources and q artifact")
    result["host_after"] = host.environment()
    need(result["old_cohort_calls_attempted"] == 0, "no old cohort replay")
    host.tick(deadline)


def main():
    parser = argparse.ArgumentParser()
    for key in ("root", "actual-inputs", "input-index", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--input-index-sha256", required=True)
    parser.add_argument("--worker-sha256", required=True)
    parser.add_argument("--remaining-seconds", type=float, required=True)
    args = parser.parse_args()
    need(math.isfinite(args.remaining_seconds) and 0 < args.remaining_seconds <= 60, "bounded local duration")
    deadline = START + args.remaining_seconds
    args.output.mkdir()
    result = {"schema": "hepta.teacher.tt-actual-q-native.prepared.v1", "passed": False, "variants": [],
        "native_calls": 0, "vm_calls": 0, "accepted": False, "Q_recomputed": False,
        "LP_calls": 0, "CDF_calls": 0, "actor_calls": 0, "RNG_calls": 0, "old_cohort_replayed": False,
        "scope": {"same_original1152_states": True, "all_inputs_machine_proof": False,
                  "safe_core_refinement_proved": False,
                  "shared85_representability_verified": False, "global_NDU_optimality_verified": False,
                  "F64_physical_sampling_error_verified": False, "policy_update_executed": False, "immutable_prepared_batch": True}}
    try:
        run(args, result, deadline)
        result["passed"] = True
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    for key in ("native_calls", "vm_calls", "native_call_attempts", "vm_call_attempts", "vm_lossless_reconstructions"):
        result[key] = sum(v[key] for v in result["variants"])
    if result["passed"] and not result["native_calls"] == result["vm_calls"] == 2304:
        result.update(passed=False, final_count_error="one complete original request set required")
    result["prepared_factory_admissions"] = sum(v.get("prepared_admission", {}).get(
        "factory_full_verifier_admissions", 0) for v in result["variants"])
    if result["passed"] and result["prepared_factory_admissions"] != 2:
        result.update(passed=False, final_prepared_admission_error="one admission per fixed variant required")
    usage, children = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    result["usage"] = {"self_cpu_seconds": usage.ru_utime + usage.ru_stime,
        "reaped_tool_cpu_seconds": children.ru_utime + children.ru_stime, "maxrss_bytes": usage.ru_maxrss * 1024}
    path = args.output / "verification.json"
    result["elapsed_before_publication"] = time.monotonic() - START
    raw = compact(result)
    need(len(raw) <= 65536, "bounded native completion report")
    with path.open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"passed": result["passed"], "native_calls": result["native_calls"],
                      "vm_calls": result["vm_calls"], "elapsed": time.monotonic() - START}), flush=True)
    if time.monotonic() > deadline:
        result.update(passed=False, late_failure="publication exceeded local remaining duration")
        raw = compact(result)
        need(len(raw) <= 65536, "bounded late-failure report")
        path.write_bytes(raw)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

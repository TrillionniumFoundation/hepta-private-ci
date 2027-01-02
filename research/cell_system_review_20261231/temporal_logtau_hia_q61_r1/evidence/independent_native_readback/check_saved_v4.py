"""Read-only independent verification of saved version-4 artifacts; never executes native code."""
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import traceback

ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
M, F, Q, T, U64 = 1 << 64, 1 << 37, 1 << 27, 86400000000, (1 << 64) - 1
seen_files = {}
result = {"schema": "hepta.logtau.v4.independent-readback.v1", "status": "running",
          "new_native_calls": 0, "new_compiler_invocations": 0, "rust_tests": 0,
          "new_independent_task_samples": 0, "operation": "read saved bytes and recompute exact arithmetic only"}
started = time.perf_counter_ns()

def need(value, description):
    if not value:
        raise AssertionError(description)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def raw(rel):
    path = ROOT / rel
    value = path.read_bytes()
    seen_files[str(rel)] = {"bytes": len(value), "sha256": sha(value)}
    return value

def obj(rel):
    return json.loads(raw(rel))

def trunc(n, d):
    need(d > 0, "positive divisor")
    return (-1 if n < 0 else 1) * (abs(n) // d)

def request(data):
    if len(data) != 80:
        return None
    v, previous, tau, dt, lo, hi, drive, prediction, gl, gh = struct.unpack("<10Q", data)
    state = int.from_bytes(data[32:48], "little", signed=True)
    response = int.from_bytes(data[64:80], "little", signed=True)
    drive = int.from_bytes(data[48:56], "little", signed=True)
    prediction = int.from_bytes(data[56:64], "little", signed=True)
    valid = (v == 4 and previous in (0, 1) and 1 <= tau <= T
             and (dt > 0 if previous else dt == 0)
             and abs(state) <= M and abs(response) <= 2 * M and abs(state + response) <= M
             and abs(drive) <= Q and abs(prediction) <= Q
             and (previous or (state == response == 0)))
    return (valid, previous, tau, dt, state, response, drive, prediction)

def reply_check(data, output, returned):
    fields = request(data)
    valid = fields is not None and fields[0]
    wanted = 0xFFFFFFFF if not valid else (0xFFFFFFFE if len(output) < 152 else 152)
    need(returned == wanted, "status/validation-before-capacity")
    if wanted != 152:
        need(output == bytes([0xA5]) * len(output), "rejected output unchanged")
        return None
    _, prev, tau, dt, state, response, drive, prediction = fields
    state2 = drive * F if not prev else trunc(tau * state + dt * drive * F, tau + dt)
    h2 = state2 if not prev else trunc(tau * (state + response) + dt * state2, tau + dt)
    response2 = h2 - state2
    need(abs(state2) <= M and abs(response2) <= 2 * M and abs(h2) <= M, "joint output domain")
    activation, readout = trunc(state2, F), trunc(response2, F)
    rounds = 204 if prev else 0
    expected = (data + state2.to_bytes(16, "little", signed=True)
                + response2.to_bytes(16, "little", signed=True)
                + struct.pack("<5Q", activation & U64, readout & U64,
                              abs(activation - prediction), int(activation > 0), rounds))
    need(output == expected + bytes([0xA5]) * (len(output) - 152), "full reply and unused suffix")
    return fields, state2, response2, rounds

def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}

try:
    run1 = obj("execution-local-001/EXECUTION_R1.json")
    build1 = obj("execution-local-001/build/BUILD_RESULT.json")
    need(run1["status"] == build1["status"] == "failed", "preserved 001 failure")
    need(len(run1["stages"]) == 1 and run1["stages"][0]["name"] == "build"
         and run1["stages"][0]["exit_code"] == 1, "001 stopped at build")
    need(build1["loaded_source_files"] == [] and "FileNotFoundError" in build1["exception"]
         and "compiler_source/hepta/__init__.py" in build1["traceback"], "001 failed before imports/native")
    result["execution_001"] = {"status": "failed", "native_calls": 0,
                               "failure": "missing original compiler_source/hepta/__init__.py"}
    run = obj("execution-local-002/EXECUTION_R1.json")
    need(run["status"] == "passed" and run["wire_version"] == 4, "002 passed version4")
    for execution, dirname in [(run1, "execution-local-001"), (run, "execution-local-002")]:
        for stage in execution["stages"]:
            for stream in ("stdout", "stderr"):
                need(sha(raw(dirname + "/" + stage["name"] + "." + stream)) == stage[stream + "_sha256"],
                     "stage log digest")
    for pin in run["input_sources"]:
        value = raw(pin["path"])
        need(len(value) == pin["bytes"] and sha(value) == pin["sha256"], "as-run source digest")
    need([s["exit_code"] for s in run["stages"]] == [0, 0, 0], "002 stage exit statuses")
    exported = obj("reference/COMPILER_SOURCE_EXPORT.json")
    lock = obj("reference/toolchain.json")
    need(exported["commit"] == lock["revision"] == "dc7c2d68440cc030426054e19665b6f20a85290a", "compiler revision")
    need(len(exported["files"]) == 257 and len({p["path"] for p in exported["files"]}) == 257, "257 unique compiler files")
    for pin in exported["files"]:
        value = raw("compiler_source/" + pin["path"])
        blob = hashlib.sha1(b"blob " + str(len(value)).encode() + b"\0" + value).hexdigest()
        need(len(value) == pin["bytes"] and sha(value) == pin["sha256"] and blob == pin["git_blob"], "compiler export bytes")
    build = obj("execution-local-002/build/BUILD_RESULT.json")
    need(build["status"] == "passed" and build["kernel_functions"] == 14, "14-function build")
    need(build["kernel_source_sha256"] == sha(raw("kernel/temporal_logtau_q61.hepta")), "kernel identity")
    source = raw("kernel/temporal_logtau_q61.hepta")
    prepared = raw("execution-local-002/build/prepared_kernel.hepta")
    need(prepared == b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + source.split(b"\n", 1)[1], "exact header-only projection")
    need(sha(prepared) == build["prepared_source_sha256"], "prepared source identity")
    need(sha(raw("execution-local-002/build/checked_core.json")) == build["checked_core_sha256"], "checked Core identity")
    image = raw("execution-local-002/build/temporal_logtau_q61.image.bin")
    need(sha(image) == build["image_sha256"] == "a6be9c260c9c8613faea3a48d98b2d6ace55418286d50b8b0011b12f7f66b1ae", "image identity")
    object_bytes = raw("execution-local-002/build/temporal_logtau_q61.o")
    inv = build["object_inventory"]
    need(sha(object_bytes) == inv["object_sha256"], "object identity")
    need(object_bytes[inv["text_offset"]:inv["text_offset"] + inv["text_bytes"]] == image, "object-to-image exact text")
    need(inv["undefined_symbols"] == [] and inv["external_relocations"] == [], "standalone object")
    for generation in build["generations"]:
        name = generation["case"]
        need(name in ("B1", "B2", "B3") and generation["status"] == "returned" and generation["abi_status"] == 0, "native bootstrap status")
        produced = raw("execution-local-002/build/bootstrap/" + name + ".image.bin")
        need(sha(produced) == generation["produced_sha256"] == lock["bootstrap_sha256"], "B1/B2/B3 locked bytes")
    for loaded in build["loaded_source_files"]:
        need(loaded["matches_fixed_source"] is True and sha(raw("compiler_source/" + loaded["path"])) == loaded["sha256"], "loaded compiler module pin")
    native = obj("execution-local-002/native/RESULT_NATIVE.json")
    need(native["status"] == "passed" and native["build_result_sha256"] == sha(raw("execution-local-002/build/BUILD_RESULT.json")), "native-build binding")
    ledger = raw("execution-local-002/native/NATIVE_CALLS.bin")
    need(sha(ledger) == native["native_call_ledger_sha256"] and len(ledger) == native["native_call_ledger_bytes"], "ledger identity")
    cursor, rows, statuses = 0, [], Counter()
    wall_sum = cpu_sum = rounds_sum = seeds = 0
    while cursor < len(ledger):
        need(cursor + 32 <= len(ledger), "complete ledger header")
        inlen, outlen, returned, wall, cpu = struct.unpack_from("<IIQQQ", ledger, cursor)
        cursor += 32
        need(cursor + inlen + outlen <= len(ledger), "complete ledger payload")
        data, output = ledger[cursor:cursor + inlen], ledger[cursor + inlen:cursor + inlen + outlen]
        cursor += inlen + outlen
        checked = reply_check(data, output, returned)
        rows.append((data, output, returned, checked))
        statuses[str(returned)] += 1
        wall_sum += wall
        cpu_sum += cpu
        if checked is not None:
            rounds_sum += checked[3]
            seeds += int(checked[0][1] == 0)
    need(cursor == len(ledger) and len(rows) == native["physical_scalar_calls"] == run["main_native_calls"] == 4697, "complete 4697-call ledger")
    need(statuses == {"152": 4671, "4294967295": 24, "4294967294": 2}, "all native status counts")
    need(wall_sum == native["native_ffi_wall_ns"] and cpu_sum == native["native_ffi_process_cpu_ns"], "all measured FFI durations")
    need(seeds == 60 and rounds_sum == native["division_rounds"] == 940644, "60 seeds and 4611*204 logical rounds")
    case_names = ["zero", "constant_positive", "alternating", "impulse", "staircase", "sub_q24", "irregular"]
    def case_drive(name, i):
        if name == "zero": return 0
        if name == "constant_positive": return Q
        if name == "alternating": return Q if i % 2 == 0 else -Q
        if name == "impulse": return Q if i == 4 else 0
        if name == "staircase": return -Q + (2 * Q * i) // 23
        if name == "sub_q24": return [0, 1, 0, -1][i % 4]
        return ((i * 104729 + 13) ** 3 % (2 * Q + 1)) - Q
    offset, prefixes = 30 + 2940 + 1024, 0
    for index, recorded in enumerate(native["histories"]):
        name, tau = case_names[index // 4], [1, 7, 65537, T][index % 4]
        need(recorded["history"] == name and recorded["tau_micros"] == tau and recorded["events"] == 24, "history protocol identity")
        old = old_g = 0
        y = g = B = C = max_y = max_g = Fraction(0)
        clock = 1
        for event in range(24):
            data, output, returned, checked = rows[offset]
            offset += 1
            need(returned == 152, "history success")
            fields, state2, response2, rounds = checked
            _, prev, actual_tau, dt, state, response, drive, prediction = fields
            wanted_dt = 0 if event == 0 else [1, 2, 7, 65537, 4294967313][(event - 1) % 5]
            need((prev, actual_tau, dt, state, response, drive, prediction) ==
                 (int(event > 0), tau, wanted_dt, old, old_g, case_drive(name, event), 0), "complete prefix causal join")
            if not event:
                y, g = Fraction(drive), Fraction(0)
            else:
                a = Fraction(tau, tau + dt)
                g = a * g + a * (1 - a) * (y - drive)
                y = a * y + (1 - a) * drive
                C = a * C + a * (1 - a) * B + (a + 1) / F
                B = a * B + Fraction(1, F)
                clock += dt
            ey, eg = abs(Fraction(state2, F) - y), abs(Fraction(response2, F) - g)
            need(ey <= B <= Fraction(tau + 1, F) and eg <= C <= Fraction(3 * tau + 1, F), "independent online shadow bound")
            need(clock <= U64, "legal complete prefix clock")
            old, old_g = state2, response2
            max_y, max_g = max(max_y, ey), max(max_g, eg)
            prefixes += 1
        need(recorded["max_trace_error_q24_words"] == rational(max_y)
             and recorded["max_response_error_q24_words"] == rational(max_g), "saved history maxima")
        need(recorded["final"] == {"state_q61": str(old), "response_q61": str(old_g),
             "shadow_response_q24_words": rational(g), "response_bound_q24_words": rational(C)}, "saved history final fields")
    need(offset == 4666 and prefixes == 672, "all recorded complete histories checked")
    observer = obj("execution-local-002/original_observer/ORIGINAL_OBSERVER_RESULT.json")
    need(observer["status"] == "passed" and observer["physical_native_calls"] == run["original_observer_native_calls"] == 10, "10 original observer calls")
    need(observer["image_sha256"] == build["image_sha256"] and observer["real_owner_input_prefixes"] == 0, "observer image/scope")
    observer_statuses = Counter()
    unique_observer_abi_inputs = set()
    observer_prefix = "execution-local-002/original_observer/"
    for observed in observer["observations"]:
        name = observed["case"]
        receipt = obj(observer_prefix + name + ".receipt.json")
        need(receipt == observed, "full observer receipt matches aggregation")
        data, output = raw(observer_prefix + name + ".input.bin"), raw(observer_prefix + name + ".output.bin")
        need(sha(data) == receipt["input_sha256"] == receipt["source_sha256"] and sha(output) == receipt["output_sha256"], "observer full I/O identities")
        need(receipt["status"] == "returned" and receipt["abi_status"] == 0
             and receipt["result_u64"] == receipt["core_u32"] and receipt["source_unchanged"] is True
             and receipt["forbidden_compiler_modules_loaded"] == [], "observer return status")
        need(receipt["image_sha256"] == receipt["artifact_sha256"] == build["image_sha256"], "observer exact image")
        need(receipt["limits"]["output_capacity"] == len(output), "observer capacity identity")
        need(all(v == int.from_bytes(bytes([0x3C]) * 8, "little") for v in receipt["workspace_header"].values()), "observer workspace header")
        reply_check(data, output, receipt["result_u64"])
        runner_pins = [p for p in exported["files"] if p["sha256"] == receipt["runner_sha256"]]
        need(len(runner_pins) == 1, "original observer runner pinned")
        observer_statuses[str(receipt["result_u64"])] += 1
        unique_observer_abi_inputs.add((data, len(output)))
    need(observer_statuses == {"152": 8, "4294967294": 1, "4294967295": 1}, "observer status counts")
    result.update(status="passed", execution_id=run["execution_id"], image_sha256=build["image_sha256"],
                  compiler_export_files=257, loaded_compiler_modules=len(build["loaded_source_files"]),
                  saved_main_calls=len(rows), saved_success_calls=4671, saved_rejections=26,
                  saved_main_statuses=dict(statuses), saved_seed_calls=seeds,
                  saved_division_rounds=rounds_sum, saved_main_ffi_wall_ns=wall_sum,
                  saved_main_ffi_cpu_ns=cpu_sum, saved_history_prefixes_rechecked=prefixes,
                  saved_observer_calls=10, saved_observer_statuses=dict(observer_statuses),
                  observer_unique_request_capacity_pairs=len(unique_observer_abi_inputs),
                  bootstrap_native_compilations_separate_from_kernel_calls=4,
                  remaining_limits=["guard bytes are checked by the original completed runner, not stored in the ledger",
                                    "204 is a source-derived logical loop count, not NDU or measured machine instructions",
                                    "no Cell owner/real input/checkpoint/selection/credit admission is established"])
except Exception as error:
    result.update(status="failed", exception=repr(error), traceback=traceback.format_exc())
result["elapsed_ns"] = time.perf_counter_ns() - started
result["read_artifacts"] = seen_files
result["checker_sha256"] = sha(Path(__file__).read_bytes())
with OUT.open("x", encoding="utf-8") as stream:
    stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
print(json.dumps({key: value for key, value in result.items() if key not in ("read_artifacts", "traceback")}, indent=2))
if result["status"] != "passed":
    print(result["traceback"])
raise SystemExit(0 if result["status"] == "passed" else 1)

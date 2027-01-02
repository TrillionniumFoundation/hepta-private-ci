"""Audit saved v5 evidence with integer residuals. No FFI, subprocess or runner import."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import random
import re
import struct
import time
from v5_history_readback_r1 import verify_histories

F, H, M, U64, T = 1 << 37, 1 << 27, 1 << 64, (1 << 64) - 1, 86_400_000_000
HEAD_IMAGE = "caf5b0b1036637a27e99a7831e2fa2c14c1aeb2c34999ab4bca459f3f01f7a9b"
LEDGER = "0493d25dbeb4827e321043b3dd4c95c03e20940c2f4652e73c33f4655c337324"
OLD_LEDGER = "69bbf8ef4cff5df36b1f85d2790cce1048f51f64146953beb1de4ac367fb983f"
OLD_TAYLOR = "412dff82a5d26d11335d908fba08d2304eeec1caf67524c4ebed40ab9a05ba61"
KERNEL = "b94076cd09ec32e6eef2a5ce75edee5a1e470e7b62809af0dc302a1e7e6ee667"
BOOT = "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a"
SNAPSHOT = {}

def need(value, message):
    if not value:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def identity(data):
    return {"bytes": len(data), "sha256": sha(data),
            "git_blob_sha1": hashlib.sha1(("blob " + str(len(data)) + "\0").encode() + data).hexdigest()}

def read(path, expected=None):
    raw = path.read_bytes()
    if expected:
        need(sha(raw) == expected, "fixed hash: " + str(path))
    name, pin = str(path.resolve()), identity(raw)
    need(name not in SNAPSHOT or SNAPSHOT[name] == pin, "input changed during read")
    SNAPSHOT[name] = pin
    return raw

def document(path, expected=None):
    return json.loads(read(path, expected))

def signed(raw):
    return int.from_bytes(raw, "little", signed=True)

def projection(value):
    return -(abs(value) // F) if value < 0 else value // F

def residual_admits(target, denominator, result):
    residual = target - denominator * result
    if result > 0:
        return 0 <= residual < denominator
    if result < 0:
        return -denominator < residual <= 0
    return -denominator < residual < denominator

def ledger_rows(raw, count):
    position, rows = 0, []
    while position < len(raw):
        need(len(raw) - position >= 32, "ledger header truncation")
        n, c, status, wall, cpu = struct.unpack_from("<IIQQQ", raw, position)
        need(n <= 89 and c <= 215, "ledger bounded frame")
        position += 32
        need(position + n + c <= len(raw), "ledger body truncation")
        request, output = raw[position:position+n], raw[position+n:position+n+c]
        position += n + c
        rows.append({"request": request, "output": output, "status": status, "wall": wall, "cpu": cpu,
                     "request_sha256": sha(request)})
    need(position == len(raw) and len(rows) == count, "complete ledger extent")
    return rows

def admit(row):
    raw, output = row["request"], row["output"]
    valid = len(raw) == 88
    if valid:
        version, previous, tau, dt = struct.unpack_from("<4Q", raw)
        old, response = signed(raw[32:48]), signed(raw[64:80])
        drive, prediction, candidate = signed(raw[48:56]), signed(raw[56:64]), struct.unpack_from("<Q", raw, 80)[0]
        valid = (version == 5 and previous in (0, 1) and 1 <= tau <= T and 1 <= candidate <= T
                 and abs(old) <= M and abs(response) <= 2 * M and abs(old + response) <= M
                 and abs(drive) <= H and abs(prediction) <= H
                 and ((previous == 1 and dt > 0) or (previous == 0 and dt == old == response == 0)))
    wanted = 0xFFFFFFFF if not valid else 0xFFFFFFFE if len(output) < 192 else 192
    need(row["status"] == wanted, "validation-before-capacity status")
    if wanted != 192:
        need(output == bytes([0xA5]) * len(output), "transactional rejection output")
        return "invalid" if not valid else "short"
    need(output[:88] == raw and output[192:] == bytes([0xA5]) * (len(output) - 192),
         "full echo and untouched suffix")
    state, new_response = signed(output[88:104]), signed(output[104:120])
    cascaded = state + new_response
    need(abs(state) <= M and abs(cascaded) <= M and abs(new_response) <= 2 * M, "joint output bounds")
    if previous:
        need(residual_admits(tau * old + dt * F * drive, tau + dt, state), "whole-value state residual")
        need(residual_admits(candidate * (old + response) + dt * state, candidate + dt, cascaded),
             "whole-value cascade residual")
    else:
        need(state == F * drive and new_response == 0, "fresh seed")
    activation, projected_response = signed(output[120:128]), signed(output[128:136])
    error, active, rounds = struct.unpack_from("<3Q", output, 136)
    numerator, denominator = signed(output[160:176]), signed(output[176:192])
    need((activation, projected_response) == (projection(state), projection(new_response)), "Q24 projection")
    need((error, active, rounds) == (abs(activation - prediction), int(activation > 0), 204 if previous else 0),
         "error, active and source loop count")
    need(numerator == (candidate - tau) * new_response and denominator == F * candidate,
         "exact signed128 numerator and positive denominator")
    need(abs(numerator) <= 2 * (T - 1) * M and 0 < denominator <= F * T, "ratio integer bounds")
    row.update(previous=previous, tau=tau, candidate=candidate, dt=dt, old_state=old,
               old_response=response, drive=drive, prediction=prediction, next_state=state,
               next_response=new_response, activation=activation, numerator=numerator,
               denominator=denominator, rounds=rounds)
    return "success"

def verify_grid(rows):
    at = 0
    for drive, prediction, tau, candidate in itertools.product([-H, -1, 0, 1, H], [-H, 0, H], [1, T], [1, T]):
        r = rows[at]; at += 1
        need((r["drive"], r["prediction"], r["tau"], r["candidate"], r["previous"])
             == (drive, prediction, tau, candidate, 0), "seed grid order")
    states = [-M, -M + 1, -1, 0, 1, M - 1, M]
    for old, old_h, drive, tau, candidate, dt in itertools.product(states, states, [-H, 0, H], [1, T], [1, T], [1, U64]):
        r = rows[at]; at += 1
        need((r["old_state"], r["old_response"], r["drive"], r["tau"], r["candidate"], r["dt"])
             == (old, old_h-old, drive, tau, candidate, dt), "joint boundary grid order")
    rng = random.Random(0xD053500)
    for _ in range(512):
        old, old_h = rng.randint(-M, M), rng.randint(-M, M)
        expected = old, old_h-old, rng.randint(-H, H), rng.randint(-H, H), rng.randint(1, T), rng.randint(1, T), rng.randint(1, U64)
        r = rows[at]; at += 1
        need(tuple(r[k] for k in ("old_state", "old_response", "drive", "prediction", "tau", "candidate", "dt"))
             == expected, "frozen random input identity")
    need(at == 1748, "complete initial grid extent")

def functions(source):
    return {name: body for body, name in re.findall(r"(?ms)^(fn ([A-Za-z_][A-Za-z_0-9]*)\(.*?^end(?:\n|$))", source.decode())}

def source_and_build(root, prior, compiler, execution, build):
    for item in execution["input_sources"]:
        data = read(root / item["path"], item["sha256"])
        need(len(data) == item["bytes"], "execution source size")
    need(len(execution["input_sources"]) == 9, "input-source inventory")
    kernel = read(root / "kernel/temporal_secant_q61.hepta", KERNEL)
    old = read(prior / "kernel/temporal_logtau_q61.hepta",
               "a91fc1dbac9e1494430e27bb4350d1cf1402af201cc717bf0a2a38858e64b814")
    current, previous = functions(kernel), functions(old)
    common = ["magnitude", "pair_add", "pair_negate", "pair_subtract", "wide_less_equal",
              "multiply_wide", "divide_102", "drive_state", "project_q24", "integrate_state", "integrate_q61"]
    need(len(current) == 15 and all(current[n] == previous[n] for n in common), "unchanged arithmetic functions")
    failed = document(root / "execution-local-001/EXECUTION_R1.json")
    failed_build = document(root / "execution-local-001/build/BUILD_RESULT.json")
    need(failed["status"] == failed_build["status"] == "failed", "original failed execution retained")
    need(len(failed["stages"]) == 1 and failed["stages"][0]["exit_code"] == 1, "failed build did not launch native stage")
    authored = read(root / "execution-local-001/input/temporal_secant_q61.hepta",
                    "3670d1eda7488060a31d13db74c10ead2834ef64e819125b66fa0f5baca1b0c6")
    authored_functions = functions(authored)
    need(all(current[n] == authored_functions[n] for n in current if n not in ("finite_ratio", "emit")),
         "arity repair only changes ratio and emit")
    repair = read(root / "RETURN_ARITY_REPAIR.diff",
                  "cd5799658b9a800ec4cf63708b9aeef64bd55418362a3892609f93090f0f61a6")
    lock = document(root / "reference/toolchain.json")
    exported = document(root / "reference/COMPILER_SOURCE_EXPORT.json")
    need(exported["commit"] == lock["revision"] == build["compiler_revision"]
         == "dc7c2d68440cc030426054e19665b6f20a85290a", "compiler revision binding")
    need(exported["git_checkout_claim"] is False and build["source_tree_complete"] is False,
         "partial-source qualification scope")
    need(lock["bootstrap_sha256"] == BOOT and len(exported["files"]) == 257, "compiler export scope")
    pin_map = {}
    for item in exported["files"]:
        data = read(compiler / item["path"], item["sha256"])
        need(identity(data)["git_blob_sha1"] == item["git_blob"] and len(data) == item["bytes"], "compiler file pin")
        pin_map[item["path"]] = item["sha256"]
    for item in build["loaded_source_files"]:
        need(item["matches_fixed_source"] is True and pin_map[item["path"]] == item["sha256"], "loaded compiler module")
    own = read(compiler / "examples/hia_bootstrap/selfhost.hepta", build["compiler_selfhost_source_sha256"])
    for directory, receipt in [(root / "execution-local-001/build", failed_build),
                               (root / "execution-local-002/build", build)]:
        need(receipt["fresh_B1_B2_B3_match_locked_bytes"] is True, "actual fixed point")
        need([g["case"] for g in receipt["generations"]] == ["B1", "B2", "B3"], "bootstrap sequence")
        for g in receipt["generations"]:
            image = read(directory / "bootstrap" / (g["case"] + ".image.bin"), BOOT)
            need(g["status"] == "returned" and g["produced_sha256"] == BOOT
                 and g["produced_bytes"] == len(image) and g["source_sha256"] == sha(own)
                 and g["forbidden_compiler_modules_loaded"] == [], "bootstrap original receipt")
    directory = root / "execution-local-002/build"
    prepared = read(directory / "prepared_kernel.hepta", build["prepared_source_sha256"])
    need(prepared == b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + kernel.split(b"\n", 1)[1], "header-only projection")
    read(directory / "checked_core.json", build["checked_core_sha256"])
    obj = read(directory / "temporal_secant_q61.o", build["object_inventory"]["object_sha256"])
    image = read(directory / build["image_file"], HEAD_IMAGE)
    inv = build["object_inventory"]
    need(obj[inv["text_offset"]:inv["text_offset"] + inv["text_bytes"]] == image, "actual ELF text image")
    need(obj[:6] == b"\x7fELF\x02\x01" and inv["exports"] == ["f0"] and not inv["undefined_symbols"]
         and not inv["external_relocations"], "ELF fixed entry inventory")
    need(build["status"] == "passed" and build["kernel_source_sha256"] == KERNEL
         and build["image_sha256"] == HEAD_IMAGE and len(image) == build["image_bytes"] == 16664, "build binding")
    return {"compiler_export_files_rehashed": len(pin_map),
            "loaded_compiler_modules_matched": len(build["loaded_source_files"]),
            "shared_v4_arithmetic_functions_byte_equal": common,
            "failed_001_retained": True, "failed_001_kernel_calls": 0,
            "actual_B1_B2_B3_bytes_match_for_both_build_attempts": True,
            "source_tree_complete": False, "cargo_native_link_receipt": False,
            "source_repair_changes_numerator_return_arity_and_denominator_call_site_only": True}

def observer_check(directory, original):
    labels = ["maximum-clock-prefix-1", "maximum-clock-prefix-2", "plateau-tau-one-1", "plateau-tau-one-2",
              "plateau-tau-two-1", "plateau-tau-two-2", "whole-value-negative-remainder",
              "whole-value-positive-remainder", "short-output", "joint-invalid-before-short"]
    need([x["case"] for x in original["observations"]] == labels, "observer inventory")
    calls = {}
    kinds = Counter()
    for observation in original["observations"]:
        label = observation["case"]
        req = document(directory / (label + ".request.json"))
        receipt = document(directory / (label + ".receipt.json"))
        child = document(directory / (label + ".stdout.log"))
        need(observation == receipt and all(receipt[k] == v for k, v in child.items()), "saved child stdout/receipt")
        raw = read(directory / (label + ".input.bin"), receipt["source_sha256"])
        output = read(directory / (label + ".output.bin"), receipt["output_sha256"])
        need(read(directory / (label + ".stderr.log")) == b"", "observer stderr")
        row = {"request": raw, "output": output, "status": receipt["core_u32"], "request_sha256": sha(raw)}
        kinds[admit(row)] += 1
        need(receipt["image_sha256"] == req["image_sha256"] == HEAD_IMAGE and receipt["abi_status"] == 0
             and receipt["status"] == "returned" and receipt["source_unchanged"] is True
             and receipt["forbidden_compiler_modules_loaded"] == [], "observer reported isolation")
        need(req["capacity"] == len(output) and req["workspace_size"] == 17 and req["workspace_fill"] == 60,
             "observer declared buffers")
        need(all(x == int.from_bytes(b"\x3c" * 8, "little") for x in receipt["workspace_header"].values()),
             "observer reported workspace header")
        calls[label] = row
    prefixes = [("maximum-clock-prefix", original["maximum_original_clock_prefix"]),
                ("plateau-tau-one", original["plateau_prefixes"][0]),
                ("plateau-tau-two", original["plateau_prefixes"][1])]
    for name, prefix in prefixes:
        old = response = clock = 0
        for i, ((now, drive), state) in enumerate(zip(prefix["events"], prefix["states"], strict=True), 1):
            r = calls[name + "-" + str(i)]
            need(clock < now <= U64, "observer positive absolute clocks")
            need((r["old_state"], r["old_response"], r["drive"], r["tau"], r["candidate"], r["dt"])
                 == (old, response, drive, prefix["tau"], prefix["candidate"], now-clock if clock else 0),
                 "observer complete prefix")
            old, response, clock = r["next_state"], r["next_response"], now
            need(state == {"trace_q61": str(old), "response_q61": str(response)}, "observer saved prefix state")
    need(kinds == {"success": 8, "short": 1, "invalid": 1}, "observer outcome counts")
    return {"saved_calls_read": 10, "outcomes": dict(kinds), "complete_two_event_prefixes": 3,
            "maximum_reachable_positive_clock_dt": U64 - 1,
            "all_original_child_output_files_and_receipts_match": True}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--prior-root", type=Path, required=True)
    parser.add_argument("--compiler-root", type=Path, required=True)
    parser.add_argument("--old-taylor-result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    root, execution_dir = args.root, args.root / "execution-local-002"
    execution = document(execution_dir / "EXECUTION_R1.json")
    build_raw = read(execution_dir / "build/BUILD_RESULT.json")
    build = json.loads(build_raw)
    native = document(execution_dir / "native/RESULT_NATIVE.json",
                      "040777deaa11f39334d3f5f85bc6d1d6c8ceea7047b122e7d990274101b3a4bd")
    observer = document(execution_dir / "original_observer/ORIGINAL_OBSERVER_RESULT.json",
                        "8fb632541a37495527785eb306454ea42475bb8c18b5598275a5c4a316d14faa")
    need(execution["status"] == native["status"] == observer["status"] == "passed", "source execution outcomes")
    need(execution["execution_id"] == native["execution_id"] == "cell-rsi-d053-secant-q61-r1-local-002",
         "source execution identity")
    for stage in execution["stages"]:
        need(stage["exit_code"] == 0 and stage["status"] == "passed", "stage outcome")
        read(execution_dir / (stage["name"] + ".stdout"), stage["stdout_sha256"])
        read(execution_dir / (stage["name"] + ".stderr"), stage["stderr_sha256"])
    provenance = source_and_build(root, args.prior_root, args.compiler_root, execution, build)
    raw = read(execution_dir / "native/NATIVE_CALLS.bin", LEDGER)
    need(len(raw) == native["native_call_ledger_bytes"] == 1838512, "native ledger size")
    rows = ledger_rows(raw, 5490)
    outcomes = Counter(admit(row) for row in rows)
    need(outcomes == {"success": 5460, "invalid": 28, "short": 2}, "main raw outcome counts")
    need(sum(r.get("rounds", 0) for r in rows) == native["division_rounds"] == 204 * 5256, "source loop count")
    need(sum(r["wall"] for r in rows) == native["native_ffi_wall_ns"], "saved wall sum")
    need(sum(r["cpu"] for r in rows) == native["native_ffi_process_cpu_ns"], "saved CPU sum")
    need(native["build_result_sha256"] == sha(build_raw), "native/build record identity")
    need(native["image_sha256"] == HEAD_IMAGE and native["kernel_source_sha256"] == KERNEL, "runtime image binding")
    verify_grid(rows)
    old_raw = read(args.prior_root / "execution-local-002/native/NATIVE_CALLS.bin", OLD_LEDGER)
    parent_rows = ledger_rows(old_raw, 4697)
    old_native = document(args.prior_root / "execution-local-002/native/RESULT_NATIVE.json",
                          "1b3e7f9b186098a2a160d63637d5866bab8898d90e783341204c41a019f809f5")
    taylor = document(args.old_taylor_result, OLD_TAYLOR)
    need(taylor["original_ledger_sha256"] == OLD_LEDGER and taylor["status"] == old_native["status"] == "passed",
         "original Taylor evidence identity")
    histories = verify_histories(rows, parent_rows, native["finite_response_panel"], taylor)
    observed = observer_check(execution_dir / "original_observer", observer)
    for path, pin in SNAPSHOT.items():
        need(identity(Path(path).read_bytes()) == pin, "input changed after review: " + path)
    report = {"schema": "hepta.temporal-secant.independent-saved-byte-readback.v1", "status": "passed",
              "review_execution_id": "cell-rsi-d053-secant-q61-local-002-independent-readback-r1",
              "original_execution_id": execution["execution_id"], "elapsed_ns": time.perf_counter_ns() - started,
              "main_ledger": identity(raw), "main_saved_calls": len(rows), "main_outcomes": dict(outcomes),
              "main_saved_loop_rounds": native["division_rounds"],
              "saved_ffi_wall_ns": native["native_ffi_wall_ns"], "saved_ffi_process_cpu_ns": native["native_ffi_process_cpu_ns"],
              "provenance": provenance, "histories": histories, "original_observer": observed,
              "input_files_unchanged": True, "input_files": [{"path": p, **v} for p, v in sorted(SNAPSHOT.items())],
              "scope": {"new_native_calls": 0, "new_compiler_executions": 0, "new_model_calls": 0,
                        "new_independent_task_samples": 0, "production_owner_adoptions": 0,
                        "original_cell_cost_receipt": None, "original_owner_charged_ndu": None,
                        "main_guard_checks_remain_original_runner_assertions": True,
                        "observer_source_and_workspace_statuses_are_original_child_receipts": True,
                        "no_import_of_original_runner_or_compiler": True,
                        "no_reconstruction_of_lost_math_R0_rows": True}}
    encoded = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()
    with args.output.open("xb") as stream:
        stream.write(encoded)
    print(json.dumps({"status": "passed", "report": str(args.output), "report_identity": identity(encoded),
                      "main_calls": len(rows), "observer_calls": 10, "histories": histories}, ensure_ascii=False))

if __name__ == "__main__":
    main()


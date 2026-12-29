"""Execute the frozen readout ELF and retain every request and return."""
import argparse
import ctypes
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import struct
import sys
import time
from fractions import Fraction

REJECT = (1 << 64) - 1
OFFSET = 1 << 55
SCALE = 1 << 51
WEIGHTS = (9015750, 8992902)
BIAS = 16617873


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_read(path):
    return json.loads(path.read_bytes())


def save_json(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True) + "\n")


def word_argument(value):
    if type(value) is not int or not 0 <= value <= REJECT:
        raise ValueError("ABI input is not an exact unsigned 64-bit integer")
    return value


def decoded_state(state):
    if state >> 34:
        return None
    values = struct.unpack("<hh", struct.pack("<I", state & 0xffffffff))
    flags = ((state >> 32) & 1, (state >> 33) & 1)
    if any(abs(value) > 4096 or (not flag and value != 0)
           for value, flag in zip(values, flags)):
        return None
    return values


def reference(state, address):
    values = decoded_state(state)
    if values is None or address not in (0, 1):
        return REJECT
    return OFFSET + ((WEIGHTS[address] * values[address] + BIAS) << 16)


def pack(values, flags):
    low = struct.unpack("<I", struct.pack("<hh", *values))[0]
    return low | (flags[0] << 32) | (flags[1] << 33)


def engineering_cases():
    for slot in (0, 1):
        for present in (0, 1):
            for bits in range(1 << 16):
                state = (bits << (slot * 16)) | (present << (32 + slot))
                yield state, slot, "full_single_slot_word_and_validity"
    options = [(0, 0)] + [(value, 1) for value in (-4096, -1, 0, 1, 4096)]
    for first, flag0 in options:
        for second, flag1 in options:
            for address in (0, 1):
                yield pack((first, second), (flag0, flag1)), address, "cross_slot_boundary"
    bases = [0, pack((0, 0), (1, 1)), pack((-1234, 4096), (1, 1))]
    for bit in range(34, 64):
        for base in bases:
            for address in (0, 1):
                yield base | (1 << bit), address, "reserved_bit"
    for address in (2, 3, 1 << 32, 1 << 63, REJECT):
        for base in bases:
            yield base, address, "invalid_address"
    for slot in (0, 1):
        for present in (0, 1):
            for bits in (4097, 32767, 32768, 61439):
                state = (bits << (slot * 16)) | (present << (32 + slot))
                yield state, 1 - slot, "invalid_unselected_slot"
        for bits in (1, 65535):
            yield bits << (slot * 16), 1 - slot, "nonzero_unselected_empty_slot"


def episode_cases(layout):
    for profile in layout["profiles"]:
        for episode in profile["episodes"]:
            yield profile["profile"], episode


def compress_parts(path):
    raw = path.read_bytes()
    compressed = gzip.compress(raw, mtime=0)
    parts = []
    for index, start in enumerate(range(0, len(compressed), 384000)):
        block = compressed[start:start + 384000]
        name = path.name + ".gz.part" + str(index).zfill(3)
        with (path.parent / name).open("xb") as stream:
            stream.write(block)
        parts.append(dict(file=name, bytes=len(block), sha256=sha(block)))
    return dict(bytes=len(raw), sha256=sha(raw), compressed_bytes=len(compressed),
                compressed_sha256=sha(compressed), parts=parts)


def execute(root, output):
    evidence = root / "research/cell_rsi_audit_20261228/native_memory_readout"
    freeze_path = evidence / "execution_1/EXECUTION_FREEZE.json"
    frozen = json_read(freeze_path)
    for item in frozen["files"]:
        data = (root / item["path"]).read_bytes()
        need(len(data) == item["bytes"] and sha(data) == item["sha256"],
             "frozen file mismatch: " + item["path"])
    gate = json_read(evidence / "inputs/MODEL.json")["gate"]
    need(tuple(Fraction(x) for x in gate["read_weight"]) ==
         tuple(Fraction(x, 1 << 23) for x in WEIGHTS), "frozen read weights differ")
    need(Fraction(gate["read_bias"]) == Fraction(BIAS, 1 << 35), "frozen read bias differs")
    layout = json_read(evidence / "inputs/EPISODE_LAYOUT.json")
    image = evidence / "candidate_1/READOUT.so"
    need(sha(image.read_bytes()) == frozen["native_image_sha256"], "ELF mismatch")
    output.mkdir(parents=True, exist_ok=False)
    library = ctypes.CDLL(str(image.resolve()))
    native = library.hmem_readout_q51_u64
    native.argtypes = [ctypes.c_uint64, ctypes.c_uint64]
    native.restype = ctypes.c_uint64
    counts = dict(attempted=0, returned=0, journaled=0, legal=0, rejected=0,
                  mismatch=0, float64_checks=0, float64_mismatch=0, host_rejected=0)
    categories = {}
    queries = []
    request_path, return_path = output / "REQUESTS.bin", output / "RETURNS.bin"
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    error = None
    with request_path.open("xb") as requests, return_path.open("xb") as returns:
        def call(state, address, category):
            state, address = word_argument(state), word_argument(address)
            wanted = reference(state, address)
            requests.write(struct.pack("<QQ", state, address))
            counts["attempted"] += 1
            actual = int(native(state, address))
            counts["returned"] += 1
            returns.write(struct.pack("<Q", actual))
            counts["journaled"] += 1
            categories[category] = categories.get(category, 0) + 1
            counts["mismatch"] += actual != wanted
            counts["rejected" if actual == REJECT else "legal"] += 1
            need(actual == wanted, "native return differs from independent integer reference")
            if actual != REJECT:
                values = decoded_state(state)
                old_read = (values[address] / 4096.0) * gate["read_weight"][address] + gate["read_bias"]
                new_read = (actual - OFFSET) / SCALE
                equal = struct.pack("<d", old_read) == struct.pack("<d", new_read)
                counts["float64_checks"] += 1
                counts["float64_mismatch"] += not equal
                need(equal, "decoded result differs from original frozen F64 affine read")
            return actual
        try:
            for item in engineering_cases():
                call(*item)
            for profile, episode in episode_cases(layout):
                state, address = episode["final_packed_state"], episode["query_address"]
                got = call(state, address, "saved_episode_query")
                values = decoded_state(state)
                need(values[address] == episode["final_selected_payload_q12"], "saved state/payload disagreement")
                predicted = Fraction(got - OFFSET, SCALE)
                target = Fraction(episode["legitimate_target_q12"], 4096)
                queries.append(dict(profile=profile, base_episode=episode["base_episode"],
                    state=state, address=address, returned=got,
                    prediction_numerator=predicted.numerator, prediction_denominator=predicted.denominator,
                    prediction_float64=float(predicted), target_float64=float(target),
                    squared_error=float((predicted - target) ** 2),
                    selected_payload_correct=values[address] == episode["legitimate_target_q12"]))
            for bad in (-1, 1 << 64, 0.0, True, "0", None):
                for arguments in ((bad, 0), (0, bad)):
                    try:
                        tuple(word_argument(v) for v in arguments)
                    except ValueError:
                        counts["host_rejected"] += 1
                    else:
                        raise ValueError("invalid host argument was accepted")
            need(counts["attempted"] == frozen["planned_native_calls"], "call count differs from preexecution plan")
            need(counts["host_rejected"] == 12, "host rejection count differs")
        except BaseException as exc:
            error = dict(type=type(exc).__name__, message=str(exc))
        finally:
            for stream in (requests, returns):
                stream.flush()
                os.fsync(stream.fileno())
    elapsed, elapsed_cpu = time.perf_counter_ns() - wall, time.process_time_ns() - cpu
    result = dict(schema="hepta.cell.native-readout.actual-execution.v1", ok=error is None,
        error=error, freeze_sha256=sha(freeze_path.read_bytes()), counts=counts,
        categories=categories, queries=queries, wall_ns=elapsed, cpu_ns=elapsed_cpu,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        python=sys.version, machine=platform.machine(), libc=platform.libc_ver(),
        native_image_sha256=sha(image.read_bytes()),
        request_journal=compress_parts(request_path), return_journal=compress_parts(return_path),
        new_training=0, new_independent_scientific_samples=0,
        saved_episode_queries=len(queries), planned_saved_episode_queries=12,
        saved_episode_query_calls=categories.get("saved_episode_query", 0),
        external_costs_complete=False)
    save_json(output / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True))
    if error is not None:
        raise RuntimeError("native qualification failed; RESULT.json retains the failure")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    execute(args.root.resolve(), args.output.resolve())

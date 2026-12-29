"""Call only the pinned new ELF on the original 352724 saved ABI requests."""
import argparse
import ctypes
import gzip
import hashlib
import json
import os
import platform
import resource
import struct
import sys
import time
from pathlib import Path

REQUEST = struct.Struct("<QQQQ")
RETURN = struct.Struct("<Q")
REJECT = (1 << 64) - 1


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned_bytes(path, expected):
    data = path.read_bytes()
    if len(data) != expected["bytes"] or digest(data) != expected["sha256"]:
        raise ValueError("Input identity mismatch: " + path.name)
    return data


def logical_input(directory, spec):
    compressed = b"".join(pinned_bytes(directory / p["file"], p) for p in spec["parts"])
    data = gzip.decompress(compressed)
    if len(data) != spec["bytes"] or digest(data) != spec["sha256"]:
        raise ValueError("Original logical input identity mismatch")
    return data


def publish_journal(path):
    raw = path.read_bytes()
    compressed = gzip.compress(raw, compresslevel=9, mtime=0)
    parts = []
    for i, start in enumerate(range(0, len(compressed), 400000)):
        data = compressed[start:start + 400000]
        part = path.with_name(path.name + ".gz.part%03d" % i)
        with part.open("xb") as stream:
            stream.write(data)
        parts.append({"file": part.name, "bytes": len(data), "sha256": digest(data)})
    return {"encoding": "gzip", "bytes": len(raw), "sha256": digest(raw), "parts": parts}


def run(freeze_path, inputs, image, output):
    freeze = json.loads(freeze_path.read_text())
    if digest(Path(__file__).read_bytes()) != freeze["replay_source_sha256"]:
        raise ValueError("Replay source changed after freeze")
    image_bytes = pinned_bytes(image, freeze["native_image"])
    requests = logical_input(inputs, freeze["requests"])
    expected = logical_input(inputs, freeze["returns"])
    count = freeze["expected_calls"]
    if len(requests) != count * REQUEST.size or len(expected) != count * RETURN.size:
        raise ValueError("Unexpected frozen record count")
    if platform.machine() not in ("x86_64", "AMD64") or sys.byteorder != "little":
        raise RuntimeError("Pinned ELF requires little-endian x86-64")
    output.mkdir(parents=True, exist_ok=False)
    library = ctypes.CDLL(str(image.resolve()), mode=os.RTLD_LOCAL | os.RTLD_NOW)
    function = getattr(library, freeze["symbol"])
    function.argtypes = [ctypes.c_uint64] * 4
    function.restype = ctypes.c_uint64
    attempted = returned = journaled = mismatches = rejected = 0
    first_mismatches = []
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    with (output / "REQUESTS.bin").open("xb", buffering=0) as reqlog, \
         (output / "RETURNS.bin").open("xb", buffering=0) as retlog:
        for index in range(count):
            raw = requests[index * REQUEST.size:(index + 1) * REQUEST.size]
            words = REQUEST.unpack(raw)
            actual_arguments = REQUEST.pack(*words)
            if reqlog.write(actual_arguments) != REQUEST.size:
                raise IOError("Short native request journal write")
            attempted += 1
            result = int(function(*words))
            returned += 1
            actual_return = RETURN.pack(result)
            if retlog.write(actual_return) != RETURN.size:
                raise IOError("Short native return journal write")
            journaled += 1
            old_return = expected[index * RETURN.size:(index + 1) * RETURN.size]
            if actual_return != old_return:
                mismatches += 1
                if len(first_mismatches) < 16:
                    first_mismatches.append({"index": index,
                        "arguments_hex": actual_arguments.hex(),
                        "actual_return_hex": actual_return.hex(),
                        "old_return_hex": old_return.hex()})
            rejected += result == REJECT
        os.fsync(reqlog.fileno())
        os.fsync(retlog.fileno())
    elapsed, cpu = time.perf_counter() - started_wall, time.process_time() - started_cpu
    if image.read_bytes() != image_bytes:
        raise ValueError("Image identity changed during execution")
    request_log = publish_journal(output / "REQUESTS.bin")
    return_log = publish_journal(output / "RETURNS.bin")
    result = {"schema": "hepta.mem-unsigned.frozen-differential.v1",
        "comparison": "new unsigned ELF versus saved signed-ELF returns at identical 32-byte ABI inputs",
        "native_image_sha256": digest(image_bytes),
        "replay_source_sha256": freeze["replay_source_sha256"],
        "freeze_sha256": digest(freeze_path.read_bytes()),
        "original_request_sha256": freeze["requests"]["sha256"],
        "original_return_sha256": freeze["returns"]["sha256"],
        "expected_calls": count, "attempted_calls": attempted,
        "returned_calls": returned, "journaled_calls": journaled,
        "mismatch_count": mismatches, "first_mismatches": first_mismatches,
        "sentinel_returns": rejected, "accepted_returns": count - rejected,
        "request_journal": request_log, "return_journal": return_log,
        "actual_request_bytes_equal_original": request_log["sha256"] == freeze["requests"]["sha256"],
        "actual_return_bytes_equal_original": return_log["sha256"] == freeze["returns"]["sha256"],
        "native_execution_observed": True, "new_training_calls": 0,
        "new_scientific_samples": 0, "production_adopted": False,
        "all_input_proof_source": "separate exact supplied-ELF SMT result; this replay is finite engineering evidence",
        "state_source": "exact frozen request words; no request generation or payload conversion",
        "elapsed_native_replay_seconds": elapsed, "cpu_native_replay_seconds": cpu,
        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "environment": {"python": platform.python_version(),
                        "implementation": platform.python_implementation(),
                        "machine": platform.machine(), "system": platform.system(),
                        "kernel": platform.release(), "libc": platform.libc_ver()},
        "ok": mismatches == 0 and attempted == returned == journaled == count}
    with (output / "RESULT.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    options = parser.parse_args()
    raise SystemExit(run(options.freeze, options.inputs, options.image, options.output))

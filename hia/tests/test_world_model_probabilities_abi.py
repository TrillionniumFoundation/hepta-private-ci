"""Full original numerical oracle and guarded raw ABI for world-model probabilities."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import threading
import time

from world_model_probabilities_original import ROOT, build_original, require, sha
from test_network_host_abi import native_inputs, recheck_inputs

MODULE = "world_model_probabilities"
INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
SCALE = 1 << 32
MAX_SAMPLES = 65536
MAX_BRANCHES = 1024
CURRENT_INPUTS = (
    "codex-rs/hepta-bellman-operator/Cargo.toml",
    "codex-rs/hepta-bellman-operator/src/world_model.rs",
    "codex-rs/hepta-bellman-operator/src/world_model_tests.rs",
    "codex-rs/hepta-bellman-operator/src/world_model_probabilities_native.rs",
    "codex-rs/hepta-bellman-operator/src/world_model_probabilities_native_tests.rs",
    "codex-rs/utils/hia-native/Cargo.toml",
    "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/lib.rs",
    "codex-rs/utils/hia-native/src/world_probabilities.rs",
    "hia/tests/world_model_probabilities_original.py",
    "hia/tests/fixtures/world_model_probabilities/world_model.rs.txt",
    "hia/tests/test_world_model_probabilities_abi.py",
    "hia/toolchain.json",
    "hia/joint_module_roles.json",
    "hia/validate.py",
)


def current_sources(source, report):
    contract_path = ROOT / "hia/world_model_probabilities.buffer_contract.json"
    document = json.loads(contract_path.read_bytes())
    require(document["schema"] == "codex.hia.world-model-probabilities-buffer-contract.v1",
            "world-model probability contract schema differs")
    require(source.resolve() == (ROOT / "hia/world_model_probabilities.hepta").resolve(),
            "probability source path differs")
    require(document["source_sha256"] == sha(source)
            and document["source_bytes"] == source.stat().st_size,
            "probability source bytes differ")
    require(document["compiler_revision"] == "dc7c2d68440cc030426054e19665b6f20a85290a"
            and document["compiler_sha256"] ==
            "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a",
            "probability compiler pin differs")
    rows = document["qualification_sources"]
    require(type(rows) is list and tuple(row["path"] for row in rows) == CURRENT_INPUTS,
            "probability current-source inventory differs")
    bound = {str(contract_path): sha(contract_path), str(source): sha(source)}
    for row in rows:
        require(set(row) == {"path", "bytes", "sha256", "git_blob"},
                "probability current-source field shape differs")
        path = ROOT / row["path"]
        require(path.is_file() and not path.is_symlink(), "current source is not a regular file")
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(type(row["bytes"]) is int and row["bytes"] == len(raw)
                and row["sha256"] == digest and row["git_blob"] == blob,
                "probability current source changed: " + row["path"])
        bound[str(path)] = digest
    report["current_qualification_sources"] = {
        "contract": str(contract_path), "contract_sha256": sha(contract_path),
        "count": len(rows), "paths": list(CURRENT_INPUTS), "checked": True,
    }
    return bound


def frame(counts):
    return struct.pack("<4Q", 1, sum(counts), len(counts), 0) + struct.pack(
        "<" + "Q" * len(counts), *counts)


def corpus():
    yield "singleton-one", [1]
    yield "singleton-maximum", [MAX_SAMPLES]
    for total in range(2, MAX_SAMPLES + 1):
        yield "denominator-forward-" + str(total), [1, total - 1]
    for total in range(3, MAX_SAMPLES + 1):
        yield "denominator-reverse-" + str(total), [total - 1, 1]
    for total in range(1, 13):
        for mask in range(1 << (total - 1)):
            counts, run = [], 1
            for bit in range(total - 1):
                if mask & (1 << bit):
                    counts.append(run)
                    run = 1
                else:
                    run += 1
            counts.append(run)
            yield f"composition-{total}-{mask}", counts
    for n in range(1, MAX_BRANCHES + 1):
        yield "tie-population-" + str(n), [1] * n
        quotient, remainder = divmod(MAX_SAMPLES, n)
        yield "full-sample-population-" + str(n), [
            quotient + (index < remainder) for index in range(n)]
    yield "full-population-heavy-first", [64513] + [1] * 1023
    yield "full-population-heavy-last", [1] * 1023 + [64513]
    rng = random.Random(0x574D5052)
    for index in range(512):
        n = rng.randint(1, MAX_BRANCHES)
        total = rng.randint(n, MAX_SAMPLES)
        cuts = sorted(rng.sample(range(1, total), n - 1))
        points = [0, *cuts, total]
        yield "bounded-random-" + str(index), [
            points[i + 1] - points[i] for i in range(n)]


def read_frames(path):
    with path.open("rb") as stream:
        while True:
            length = stream.read(4)
            if not length:
                return
            require(len(length) == 4, "truncated original frame header")
            size = struct.unpack("<I", length)[0]
            raw = stream.read(size)
            require(len(raw) == size, "truncated original frame body")
            yield raw


class Guard:
    def __init__(self, raw, length, fill):
        self.prefix = 33
        self.suffix = 49
        self.length = length
        initial = bytes([0xD3]) * self.prefix + bytes([fill]) * length + bytes([0xE7]) * self.suffix
        self.storage = (ctypes.c_ubyte * len(initial)).from_buffer_copy(initial)
        if raw:
            ctypes.memmove(ctypes.byref(self.storage, self.prefix), raw, len(raw))
        self.before = bytes(self.storage)

    def pointer(self):
        return ctypes.cast(ctypes.byref(self.storage, self.prefix), ctypes.POINTER(ctypes.c_ubyte))

    def contents(self):
        return bytes(self.storage)[self.prefix:self.prefix + self.length]

    def guards(self):
        now = bytes(self.storage)
        require(now[:self.prefix] == self.before[:self.prefix]
                and now[self.prefix + self.length:] == self.before[self.prefix + self.length:],
                "native call changed a buffer guard")


def call(function, raw, output_capacity, workspace_capacity, expected, status):
    source = Guard(raw, len(raw), 0)
    output = Guard(None, output_capacity, 0xA5)
    workspace = Guard(None, workspace_capacity, 0x5A)
    result = int(function(source.pointer(), len(raw), output.pointer(), output_capacity,
                          workspace.pointer(), workspace_capacity))
    require(result == status, f"native status differs: expected {status}, got {result}")
    for buffer in (source, output, workspace):
        buffer.guards()
    require(bytes(source.storage) == source.before, "native call changed read-only input")
    if expected is None:
        require(bytes(output.storage) == output.before and bytes(workspace.storage) == workspace.before,
                "native refusal changed an output or workspace byte")
    else:
        require(output.contents()[:len(expected)] == expected, "native output differs from original Rust")
        require(output.contents()[len(expected):] == bytes([0xA5]) * (output_capacity - len(expected)),
                "native call changed output suffix")
        n = struct.unpack_from("<Q", raw, 16)[0]
        workspace_extent = n * 24
        require(workspace.contents()[workspace_extent:] ==
                bytes([0x5A]) * (workspace_capacity - workspace_extent),
                "native call changed workspace suffix")
    return output.contents()[:status] if expected is not None else b""


def malformed_inputs():
    canonical = frame([1, 2])
    for size in range(32):
        yield "header-extent-" + str(size), canonical[:size]
    for offset, values in ((0, (0, 2, (1 << 64) - 1)),
                           (8, (0, 65537, (1 << 64) - 1)),
                           (16, (0, 1025, (1 << 64) - 1)),
                           (24, (1, (1 << 64) - 1)),
                           (32, (0, 4, (1 << 64) - 1)),
                           (40, (1, 3, (1 << 64) - 1))):
        for value in values:
            raw = bytearray(canonical)
            struct.pack_into("<Q", raw, offset, value)
            yield f"field-{offset}-{value}", bytes(raw)
    yield "missing-count-byte", canonical[:-1]
    yield "extra-input-byte", canonical + b"\0"
    yield "population-exceeds-total", struct.pack("<4Q2Q", 1, 1, 2, 0, 1, 1)


def run_boundaries(function, canonical, expected):
    records = []
    for name, raw in malformed_inputs():
        call(function, raw, 81, 67, None, INVALID)
        records.append({"case": name, "return": INVALID, "all_buffers_unchanged": True})
    for capacity in (0, 1, 7, 31, 63):
        call(function, canonical, capacity, 67, None, SHORT)
        records.append({"case": "short-output-" + str(capacity), "return": SHORT,
                        "all_buffers_unchanged": True})
    for capacity in (0, 1, 7, 23, 47):
        call(function, canonical, 81, capacity, None, SHORT)
        records.append({"case": "short-workspace-" + str(capacity), "return": SHORT,
                        "all_buffers_unchanged": True})
    invalid = bytes(8) + canonical[8:]
    for output_capacity, workspace_capacity in ((0, 0), (63, 47), (81, 67)):
        call(function, invalid, output_capacity, workspace_capacity, None, INVALID)
        records.append({"case": f"invalid-before-capacity-{output_capacity}-{workspace_capacity}",
                        "return": INVALID, "all_buffers_unchanged": True})
    for output_capacity, workspace_capacity in ((64, 48), (81, 67)):
        call(function, canonical, output_capacity, workspace_capacity, expected, len(expected))
        records.append({"case": f"valid-capacity-{output_capacity}-{workspace_capacity}",
                        "return": len(expected), "all_guards_and_suffixes_unchanged": True})
    return records


def execute(arguments, report):
    source = (ROOT / "hia/world_model_probabilities.hepta").resolve(strict=True)
    current = current_sources(source, report)
    directory = Path(arguments.library_dir).resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  "current-locked", report)
    report["inputs"].update(current)
    build = json.loads((directory / "build.json").read_bytes())
    component = build["modules"][MODULE]
    require(component["source_sha256"] == sha(source), "probability build source differs")
    work = Path(arguments.report).resolve().with_suffix("")
    work = work.parent / (work.name + "-artifacts")
    work.mkdir(parents=True, exist_ok=False)
    report["evidence_directory"] = str(work)
    oracle, oracle_inputs = build_original(work / "original", arguments.rustc, report)
    report["inputs"].update(oracle_inputs)
    original_input = work / "original-input.bin"
    original_output = work / "original-output.bin"
    count = 0
    with original_input.open("xb") as stream:
        for _, counts in corpus():
            raw = frame(counts)
            stream.write(struct.pack("<I", len(raw)) + raw)
            count += 1
    report["original_case_count"] = count
    require(count == 137728 and sha(original_input) ==
            "22ff08ada0bd1c5ad9fd185f491972e33c027fc0223de05c1519240f224f6901",
            "complete frozen probability corpus differs")
    with original_input.open("rb") as input_stream, original_output.open("xb") as output_stream:
        try:
            result = subprocess.run([str(oracle)], stdin=input_stream, stdout=output_stream,
                                    stderr=subprocess.PIPE, timeout=120)
        except subprocess.TimeoutExpired as error:
            (work / "original-run.stderr").write_bytes(error.stderr or b"")
            report["original"]["run_returncode"] = None
            report["original"]["run_timed_out"] = True
            report["original"]["run_timeout_seconds"] = 120
            raise
    (work / "original-run.stderr").write_bytes(result.stderr)
    report["original"]["run_returncode"] = result.returncode
    report["original"]["run_timeout_seconds"] = 120
    require(result.returncode == 0, "original probability projection corpus failed")
    report["inputs"][str(original_input)] = sha(original_input)
    report["inputs"][str(original_output)] = sha(original_output)
    examples = []
    expected_canonical = None
    canonical = frame([1, 2])
    original_rows = iter(read_frames(original_output))
    for index, raw in enumerate(read_frames(original_input)):
        expected = next(original_rows, None)
        require(expected is not None, "original output contains too few frames")
        require(len(expected) == 32 + 16 * struct.unpack_from("<Q", raw, 16)[0],
                "original output extent differs")
        if len(examples) < 64:
            examples.append((raw, expected))
        if raw == canonical:
            expected_canonical = expected
    require(index + 1 == count and next(original_rows, None) is None,
            "original output case count differs")
    require(expected_canonical is not None and len(examples) == 64, "oracle control rows are missing")
    report["entries"] = []
    counter_lock = threading.Lock()
    for filename, symbol, expected_sha in (
            (MODULE + ".so", "f0", component["library_sha256"]),
            ("libcodex_hia_" + MODULE + ".so", "codex_hia_" + MODULE,
             component["codex_link_abi"]["library_sha256"])):
        library_path = directory / filename
        require(sha(library_path) == expected_sha, "probability native library identity differs")
        report["inputs"][str(library_path)] = expected_sha
        library = ctypes.CDLL(str(library_path))
        function = getattr(library, symbol)
        pointer = ctypes.POINTER(ctypes.c_ubyte)
        function.argtypes = [pointer, ctypes.c_uint64, pointer, ctypes.c_uint64,
                             pointer, ctypes.c_uint64]
        function.restype = ctypes.c_uint64

        def invoke(*values):
            with counter_lock:
                report["native_calls"] += 1
            result = function(*values)
            report["machine_code_execution"] = True
            return result

        output_path = work / (symbol + "-output.bin")
        observed_cases = 0
        with output_path.open("xb") as stream:
            inputs = iter(read_frames(original_input))
            expected_rows = iter(read_frames(original_output))
            for raw in inputs:
                expected = next(expected_rows, None)
                require(expected is not None, "original row missing during native comparison")
                n = struct.unpack_from("<Q", raw, 16)[0]
                actual = call(invoke, raw, len(expected) + 17, n * 24 + 19, expected, len(expected))
                stream.write(struct.pack("<I", len(actual)) + actual)
                observed_cases += 1
            require(next(expected_rows, None) is None, "original has trailing frames")
        require(observed_cases == count and sha(output_path) == sha(original_output),
                "complete native and original output traces differ")
        boundary = run_boundaries(invoke, canonical, expected_canonical)

        def concurrent(item):
            index, (raw, expected) = item
            n = struct.unpack_from("<Q", raw, 16)[0]
            actual = call(invoke, raw, len(expected) + (index % 7) + 1,
                          n * 24 + (index % 11) + 1, expected, len(expected))
            return {"case": index, "input_sha256": hashlib.sha256(raw).hexdigest(),
                    "output_sha256": hashlib.sha256(actual).hexdigest(), "passed": True}

        with ThreadPoolExecutor(max_workers=8) as pool:
            concurrent_records = list(pool.map(concurrent, enumerate(examples)))
        require(len(concurrent_records) == 64, "concurrent coverage differs")
        boundary_path = work / (symbol + "-boundary.json")
        concurrent_path = work / (symbol + "-concurrent.json")
        boundary_path.write_text(json.dumps(boundary, indent=2) + "\n")
        concurrent_path.write_text(json.dumps(concurrent_records, indent=2) + "\n")
        report["entries"].append({
            "library": str(library_path), "library_sha256": expected_sha, "symbol": symbol,
            "original_cases": observed_cases, "boundary_cases": len(boundary),
            "concurrent_cases": 64, "concurrent_workers": 8,
            "output_trace": str(output_path), "output_trace_sha256": sha(output_path),
            "boundary_trace": str(boundary_path), "boundary_trace_sha256": sha(boundary_path),
            "concurrent_trace": str(concurrent_path), "concurrent_trace_sha256": sha(concurrent_path),
            "native_calls": observed_cases + len(boundary) + 64,
        })
    require(report["native_calls"] == sum(item["native_calls"] for item in report["entries"]),
            "native call accounting differs")
    require(recheck_inputs(report), "qualification input changed during probability ABI gate")
    report["inputs_unchanged"] = True
    report["passed"] = True
    report["status"] = "passed"
    report["machine_code_execution"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--rustc", required=True)
    parser.add_argument("--report", required=True)
    arguments = parser.parse_args()
    require(__debug__, "Python optimized execution is forbidden for this gate")
    destination = Path(arguments.report).resolve()
    require(not destination.exists(), "probability report path already exists")
    destination.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    report = {
        "schema": "codex.hia.world-model-probabilities-abi.v1", "module": MODULE,
        "passed": False, "status": "running", "native_calls": 0,
        "skipped": 0, "retries": 0, "whole_product_qualified": False,
        "machine_code_execution": False,
    }
    try:
        execute(arguments, report)
    except Exception as error:
        report["status"] = "failed"
        report["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        destination.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()

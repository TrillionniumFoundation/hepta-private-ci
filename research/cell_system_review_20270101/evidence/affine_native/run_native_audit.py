"""Run a hash-pinned HIA artifact in one disposable child and retain every byte.

This independent ABI audit is separate from canonical hia_evaluate and from the
current-locked product qualification. It never compiles or adopts a candidate.
"""
import argparse
from collections import Counter
import ctypes
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import struct
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, data):
    Path(path).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


class Guard:
    """Intentionally unaligned, live and disjoint foreign buffers."""

    def __init__(self, data, tag):
        self.data = data
        self.prefix = bytes((tag + i) % 256 for i in range(33))
        self.suffix = bytes((tag + 97 + i) % 256 for i in range(49))
        self.before = self.prefix + data + self.suffix
        self.memory = (ctypes.c_ubyte * len(self.before)).from_buffer_copy(self.before)
        self.pointer = ctypes.cast(ctypes.byref(self.memory, 33), ctypes.c_void_p)

    def snapshot(self, expected_body):
        actual = bytes(self.memory)
        expected = self.prefix + expected_body + self.suffix
        return {"before_complete_hex": self.before.hex(), "after_complete_hex": actual.hex(),
                "expected_complete_hex": expected.hex(), "body_offset": 33,
                "body_bytes": len(self.data), "matched": actual == expected}


def child(args):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024 * 1024, 32 * 1024 * 1024))
    oracle_path = Path(__file__).with_name("prepare_affine_audit.py")
    spec = importlib.util.spec_from_file_location("independent_row_oracle", oracle_path)
    oracle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oracle)
    paths = {"native": args.native, "workload": args.workload, "expected": args.expected,
             "oracle": oracle_path, "harness": Path(__file__), "source": args.source}
    identities = {name: sha(path) for name, path in paths.items()}
    assert identities["native"] == args.native_sha256
    assert identities["source"] == "dd5ea84872edd38ec646112694f108b8de7dc36a71163e46edf69d1c2fcce148"
    assert identities["oracle"] == "7caf627432f3be3d4db687e530049783d4b574a82f26680626041b0c5f082470"
    assert identities["workload"] == "de96fca7c219d1dea88d3d683644ad3ffcfba9cf727a16e46af54e339ad3a0fd"
    workload = json.loads(args.workload.read_bytes())
    expected = json.loads(args.expected.read_bytes())
    assert expected["workload_sha256"] == identities["workload"]
    assert len(workload["cases"]) == len(expected["cases"]) == 136
    library = ctypes.CDLL(str(args.native.resolve()))
    function = library.f0
    function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    function.restype = ctypes.c_uint64  # Observe the whole register, including upper 32 bits.
    attempts = passed = 0
    return_counts = Counter()
    reply_status_counts = Counter()
    zero_extended_returns = 0
    failures = []
    started = time.monotonic()
    transcript = args.report_dir / "native_full136_transcript.jsonl"
    with transcript.open("x") as log:
        for index, (case, wanted) in enumerate(zip(workload["cases"], expected["cases"])):
            assert case["function"] == "f0" and index == wanted["index"]
            source, output, workspace = [bytes.fromhex(row["bytes_hex"]) for row in case["arguments"]]
            code_expected, output_expected = oracle.oracle(source, output, workspace)
            assert code_expected == case["expected"]["values"][0] == wanted["return_u32"]
            assert output_expected.hex() == wanted["expected_output_hex"]
            guards = [Guard(raw, (index * 11 + k * 47) % 256)
                      for k, raw in enumerate((source, output, workspace))]
            attempts += 1
            raw_return = int(function(guards[0].pointer, len(source), guards[1].pointer,
                                      len(output), guards[2].pointer, len(workspace)))
            snapshots = [guard.snapshot(body) for guard, body in
                         zip(guards, (source, output_expected, workspace))]
            # The public return type is u32; high bits are retained as an
            # implementation observation, not an additional C ABI obligation.
            return_u32 = raw_return & ((1 << 32) - 1)
            matched = return_u32 == code_expected and all(row["matched"] for row in snapshots)
            record = {"index": index, "label": wanted["label"], "symbol": "f0",
                      "raw_return_u64": raw_return, "return_u32": return_u32,
                      "upper_return_bits_zero": raw_return >> 32 == 0,
                      "expected_return_u32": code_expected,
                      "matched": matched, "buffers": snapshots}
            log.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
            log.flush()
            return_counts[str(raw_return)] += 1
            zero_extended_returns += raw_return >> 32 == 0
            if return_u32 == 32 and len(output) >= 32:
                actual_body = bytes(guards[1].memory)[33:33 + len(output)]
                reply_status_counts[str(struct.unpack_from("<Q", actual_body, 16)[0])] += 1
            passed += int(matched)
            if not matched:
                failures.append({"index": index, "label": wanted["label"]})
    elapsed = time.monotonic() - started
    after = {name: sha(path) for name, path in paths.items()}
    report = {"schema": "hepta.cell.affine-independent-native.v1", "identities": identities,
              "input_identities_unchanged": identities == after, "after_identities": after,
              "native_symbol": "f0", "native_attempts": attempts, "native_passed": passed,
              "raw_u64_return_counts": dict(return_counts), "failures": failures,
              "semantic_reply_status_counts": dict(reply_status_counts),
              "observed_zero_extended_returns": zero_extended_returns,
              "upper_return_bits_are_abi_obligation": False,
              "passed": passed == attempts == 136 and identities == after,
              "transcript_sha256": sha(transcript), "transcript_bytes": transcript.stat().st_size,
              "elapsed_seconds_including_snapshot_io": elapsed,
              "runtime": {"platform": platform.platform(), "python": platform.python_version(),
                          "machine": platform.machine(), "pointer_bits": ctypes.sizeof(ctypes.c_void_p) * 8,
                          "byteorder": sys.byteorder},
              "resource_limits": {"cpu_seconds": 30, "address_space_bytes": 512 * 1024 * 1024,
                                  "output_file_bytes": 32 * 1024 * 1024, "core_dump_bytes": 0},
              "canonical_hia_evaluate": False, "all_input_refinement_proved": False,
              "product_qualification": False, "performance_benefit_measured": False,
              "candidate_adopted": False}
    dump(args.report_dir / "native_child_result.json", report)
    print(json.dumps({"native_attempts": attempts, "native_passed": passed, "passed": report["passed"]}))
    return 0 if report["passed"] else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--native-sha256", required=True)
    parser.add_argument("--workload", type=Path, required=True)
    parser.add_argument("--expected", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--report-dir", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if args.child:
        return child(args)
    args.report_dir.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--child"]
    for name in ("native", "native_sha256", "workload", "expected", "source", "report_dir"):
        value = getattr(args, name)
        command.extend(["--" + name.replace("_", "-"), str(value.resolve()) if isinstance(value, Path) else value])
    started = time.monotonic()
    try:
        run = subprocess.run(command, cwd=args.report_dir, env={"LANG": "C.UTF-8"},
                             close_fds=True, capture_output=True, timeout=45)
        returncode, stdout, stderr, timed_out = run.returncode, run.stdout, run.stderr, False
    except subprocess.TimeoutExpired as error:
        returncode, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    (args.report_dir / "child_stdout.log").write_bytes(stdout)
    (args.report_dir / "child_stderr.log").write_bytes(stderr)
    child_result = args.report_dir / "native_child_result.json"
    result = json.loads(child_result.read_bytes()) if child_result.exists() else None
    report = {"schema": "hepta.cell.affine-native-supervision.v1", "command": command,
              "returncode": returncode, "timed_out": timed_out,
              "stdout_sha256": sha(args.report_dir / "child_stdout.log"),
              "stderr_sha256": sha(args.report_dir / "child_stderr.log"),
              "elapsed_seconds": time.monotonic() - started,
              "child_result": result, "passed": returncode == 0 and result is not None and result["passed"]}
    raw = args.report_dir / "native_full136_transcript.jsonl"
    if raw.exists():
        with (args.report_dir / "native_full136_transcript.jsonl.gz").open("xb") as target:
            with gzip.GzipFile(filename="", fileobj=target, mode="wb", mtime=0) as compressed:
                compressed.write(raw.read_bytes())
        report["compressed_transcript_sha256"] = sha(args.report_dir / "native_full136_transcript.jsonl.gz")
    dump(args.report_dir / "native_full136_result.json", report)
    print(json.dumps({"passed": report["passed"], "returncode": returncode, "timed_out": timed_out,
                      "result": str(args.report_dir / "native_full136_result.json")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

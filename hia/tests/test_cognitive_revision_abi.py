#!/usr/bin/env python3
"""Compare the borrowed ABI with frozen original cognitive revision decisions."""

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
import traceback

from cognitive_revision_cases import cases, draft, transition
from cognitive_revision_codec import encode, result
from cognitive_revision_original import FIXTURES, ROOT, build_original, require, sha


def run(artifacts, report_path, dependency_target=None, development_build=None,
        root=ROOT, fixtures=FIXTURES):
    root = Path(root).resolve()
    report_path = Path(report_path).resolve()
    require(not report_path.exists(), "ABI report already exists")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    work = report_path.parent / (report_path.stem + "-work")
    require(not work.exists(), "ABI work directory already exists")
    work.mkdir()
    report = {
        "schema": "codex.hia.cognitive-revision-abi.v1",
        "passed": False, "skipped": 0, "failed": 0,
        "production_admission": False, "native_calls": 0,
        "original_cases": 0, "checks": 0, "errors": [],
        "whole_cognitive_store_migrated": False,
        "scope": "Original draft validation and post-query/decode/authorization revision decision; SQL, leases, receipts, persistence and recovery remain in their existing owners.",
    }
    started = time.monotonic()
    bound_files = {}
    formal = development_build is None
    try:
        if formal:
            require(artifacts is not None, "formal native artifacts are required")
            artifacts = Path(artifacts).resolve()
            sys.path.insert(0, str(root / "hia/tests"))
            from test_network_host_abi import native_inputs, recheck_inputs
            native_inputs(artifacts / "network_host.so", root / "hia/network_host.hepta",
                          "current-locked", report)
            library = artifacts / "libcodex_hia_cognitive_revision.so"
            source = root / "hia/cognitive_revision.hepta"
            report["production_admission"] = True
        else:
            artifacts = Path(development_build).resolve()
            build_report = artifacts / "report.json"
            build = json.loads(build_report.read_bytes())
            require(build["passed"] and not build["production_admission"],
                    "development build receipt is not a successful isolated build")
            library = artifacts / "cognitive_revision.native.so"
            source = artifacts / "cognitive_revision.hepta"
            require(sha(source.read_bytes()) == build["source_sha256"], "development source drift")
            for name, row in build["files"].items():
                require(sha((artifacts / name).read_bytes()) == row["sha256"],
                        "development build artifact changed: " + name)
            bound_files[str(build_report)] = sha(build_report.read_bytes())
            report["development_build_receipt"] = str(build_report)
        bound_files.update({str(path): sha(path.read_bytes()) for path in (library, source)})
        report["native_source_sha256"] = bound_files[str(source)]
        report["native_library_sha256"] = bound_files[str(library)]
        oracle, receipt = build_original(work / "original", dependency_target, fixtures, root)
        report["oracle"] = receipt
        workspace = receipt.get("dependency_workspace")
        if workspace is not None:
            bound_files.update(workspace["fixture_inputs"])
            bound_files.update(workspace["files"])
        inputs = work / "inputs.jsonl"
        labels = []
        input_hash = hashlib.sha256()
        with inputs.open("wb") as stream:
            for index, (label, value) in enumerate(cases()):
                raw = (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
                stream.write(raw)
                input_hash.update(raw)
                labels.append((index, label))
        require(len(labels) > 0 and inputs.stat().st_size <= 32 * 1024**2,
                "original observation corpus is empty or exceeds its recorded output bound")
        oracle_output = work / "original-results.jsonl"
        oracle_stderr = work / "original.stderr"
        with inputs.open("rb") as stdin, oracle_output.open("wb") as stdout, oracle_stderr.open("wb") as stderr:
            completed = subprocess.run([str(oracle)], stdin=stdin, stdout=stdout, stderr=stderr, timeout=300)
        require(completed.returncode == 0, "frozen original oracle execution failed")
        report["original_exit_code"] = completed.returncode
        report["input_sha256"] = input_hash.hexdigest()
        report["original_output_sha256"] = sha(oracle_output.read_bytes())
        handle = ctypes.CDLL(str(library))
        function = handle.codex_hia_cognitive_revision
        function.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p,
                             ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64]
        # The borrowed ABI returns zero-extended u32 in a full machine u64.
        function.restype = ctypes.c_uint64

        def check(condition, description):
            report["checks"] += 1
            if not condition:
                report["failed"] += 1
                if len(report["errors"]) < 100:
                    report["errors"].append(description)

        def invoke(raw, capacity=64, workspace_length=0, fill=0xA5):
            # Guards cover writes beyond logical extents; distinct allocations preserve ABI ownership.
            source_buffer = ctypes.create_string_buffer(b"\xD3" * 16 + raw + b"\xD3" * 16)
            output_buffer = ctypes.create_string_buffer(bytes([fill]) * (16 + max(capacity, 64) + 16))
            workspace_buffer = ctypes.create_string_buffer(b"\xE7" * (16 + workspace_length + 16))
            source_before = bytes(source_buffer)
            output_before = bytes(output_buffer)
            workspace_before = bytes(workspace_buffer)
            width = function(ctypes.addressof(source_buffer) + 16, len(raw),
                             ctypes.addressof(output_buffer) + 16, capacity,
                             ctypes.addressof(workspace_buffer) + 16, workspace_length)
            report["native_calls"] += 1
            output_after = bytes(output_buffer)
            require(bytes(source_buffer) == source_before, "native modified borrowed source")
            require(bytes(workspace_buffer) == workspace_before, "native modified empty workspace/guards")
            require(output_after[:16] == output_before[:16], "native modified output prefix guard")
            require(output_after[16 + capacity:] == output_before[16 + capacity:],
                    "native wrote beyond output capacity")
            if width in (0xFFFFFFFF, 0xFFFFFFFE):
                require(output_after == output_before, "native wrote output on ABI rejection")
            elif width == 64:
                require(output_after[80:] == output_before[80:], "native wrote after its exact result")
            return width, output_after[16:80]

        with inputs.open() as source_stream, oracle_output.open() as expected_stream:
            for index, label in labels:
                observation = json.loads(next(source_stream))
                expected_line = expected_stream.readline()
                require(bool(expected_line), "original oracle omitted a result")
                expected = json.loads(expected_line)
                source_frame = encode(observation)
                for fill, capacity in ((0x00, 64), (0xA5, 80)):
                    width, response = invoke(source_frame, capacity=capacity, fill=fill)
                    check(width == 64, {"case": index, "label": label, "returned_width": width})
                    if width == 64:
                        actual = result(source_frame, response)
                        check(actual == expected, {"case": index, "label": label,
                                                  "original": expected, "native": actual})
                report["original_cases"] += 1
            require(not source_stream.read() and not expected_stream.read(), "original result count differs")

        good = encode(draft())
        for length in range(512):
            check(invoke(good[:length])[0] == 0xFFFFFFFF, {"truncated_source": length})
        for length in (513, 1024):
            check(invoke(good + b"\0" * (length - 512))[0] == 0xFFFFFFFF, {"oversized_source": length})
        for capacity in range(64):
            check(invoke(good, capacity=capacity)[0] == 0xFFFFFFFE, {"short_output": capacity})
        for length in (1, 8, 512):
            check(invoke(good, workspace_length=length)[0] == 0xFFFFFFFF, {"nonempty_workspace": length})
        malformed = []
        for offset, values in ((0, (0, 2, (1 << 64) - 1)), (8, (2, (1 << 64) - 1)),
                               (32, (2,)), (40, (1,)), (48, (2,)), (56, (1,))):
            for value in values:
                raw = bytearray(good)
                struct.pack_into("<Q", raw, offset, value)
                malformed.append((f"draft-word-{offset}-{value}", bytes(raw)))
        for offset in range(64, 512):
            raw = bytearray(good)
            raw[offset] = 1
            malformed.append((f"draft-reserved-{offset}", bytes(raw)))
        state = encode(transition())
        for offset in (*range(16, 48), *range(56, 64), *range(250, 512),
                       *range(112, 240), *range(246, 250)):
            raw = bytearray(state)
            raw[offset] = 1
            malformed.append((f"transition-reserved-{offset}", bytes(raw)))
        for offset, value in ((80, 2), (88, 2), (104, 1), (48, 2)):
            raw = bytearray(state)
            struct.pack_into("<Q", raw, offset, value)
            malformed.append((f"transition-word-{offset}", bytes(raw)))
        for label, raw in malformed:
            for capacity in (0, 64):
                check(invoke(raw, capacity=capacity)[0] == 0xFFFFFFFF,
                      {"malformed_frame": label, "capacity": capacity})
        require(all(sha(Path(path).read_bytes()) == expected for path, expected in bound_files.items()),
                "native source or artifact changed during ABI qualification")
        require(sha(oracle.read_bytes()) == receipt["executable_sha256"], "original oracle changed")
        if formal:
            require(recheck_inputs(report), "native build inputs changed during ABI qualification")
        report["source_and_native_inputs_unchanged"] = True
        report["checks"] += 1
        report["passed"] = report["failed"] == 0 and report["original_cases"] == len(labels) > 0
    except BaseException as error:
        report["failed"] += 1
        report["error"] = repr(error)
        report["traceback"] = traceback.format_exc()
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        report_path.write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--artifacts", "--library-dir", dest="artifacts", type=Path)
    mode.add_argument("--development-build", type=Path,
                      help="explicit development receipt; never grants production admission")
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked",
                        help="formal admission always binds the complete current module inventory")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--original-dependency-target", type=Path)
    args = parser.parse_args()
    report = run(args.artifacts, args.report, args.original_dependency_target, args.development_build)
    print(json.dumps({key: value for key, value in report.items()
                      if key not in ("oracle", "native_inputs", "errors", "traceback")}))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

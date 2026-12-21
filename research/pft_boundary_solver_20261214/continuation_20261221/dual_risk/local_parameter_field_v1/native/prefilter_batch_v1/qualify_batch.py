"""Compile a new direct HIA gate33 and compare it with integer Python oracles."""
import argparse
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import struct
import subprocess
import sys
import time
import traceback

COMPILER = "5d680b82367d77337b17fabf0f61dec6d2edb057"
MAX_DISTANCE2 = 549739036800
CAP = MAX_DISTANCE2+1


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def qualify(function):
    categories = {}
    count = 0

    def check(query, centers, thresholds, category):
        nonlocal count
        packed_query = struct.pack("<128h", *query)
        records = b"".join(struct.pack("<128hQ", *center, threshold)
                           for center, threshold in zip(centers, thresholds))
        q = ctypes.create_string_buffer(b"Q"+packed_query+b"q")
        c = ctypes.create_string_buffer(b"C"+records+b"c")
        expected = 0
        for center, threshold in zip(centers, thresholds):
            if not 0 <= threshold <= CAP:
                expected = 2
                break
            if sum((int(a)-int(b))**2 for a, b in zip(query, center)) < threshold:
                expected = 1
                break
        actual = int(function(ctypes.addressof(q)+1, 256, ctypes.addressof(c)+1,
                              len(records), len(centers)))
        if actual != expected:
            raise AssertionError({"category": category, "expected": expected, "actual": actual})
        if q.raw[:-1] != b"Q"+packed_query+b"q" or c.raw[:-1] != b"C"+records+b"c":
            raise AssertionError("native mutated a read-only input or its canary")
        count += 1
        categories[category] = categories.get(category, 0)+1

    zero = [0]*128
    for cells in (1, 2, 33):
        for query, center in [(zero, zero), ([-32768]*128, [32767]*128)]:
            d = sum((a-b)**2 for a, b in zip(query, center))
            for threshold in (0, d, d+1, CAP):
                check(query, [center]*cells, [threshold]*cells, "extreme_tie")
    for position in range(33):
        for coordinate in (0, 1, 63, 127):
            for value in (-32768, 32767):
                centers = [zero.copy() for _ in range(33)]
                centers[position][coordinate] = value
                for threshold in (value*value, value*value+1):
                    thresholds = [0]*33
                    thresholds[position] = threshold
                    check(zero, centers, thresholds, "every_record_position")
        for invalid in (CAP+1, 1 << 40, 1 << 48, 1 << 56, (1 << 64)-1):
            thresholds = [0]*33
            thresholds[position] = invalid
            check(zero, [zero]*33, thresholds, "invalid_threshold_position")
    rng = random.Random(20261221)
    for index in range(256):
        cells = (1, 2, 7, 33)[index % 4]
        query = [rng.randrange(-32768, 32768) for _ in range(128)]
        centers = [[rng.randrange(-32768, 32768) for _ in range(128)] for _ in range(cells)]
        thresholds = [sum((a-b)**2 for a, b in zip(query, center)) for center in centers]
        if index % 2:
            thresholds[index % cells] += 1
        check(query, centers, thresholds, "fixed_random")
    check(zero, [zero, zero], [1, (1 << 64)-1], "early_uncertain_still_falls_back")
    q = ctypes.create_string_buffer(bytes(256), 256)
    c = ctypes.create_string_buffer(bytes(264), 264)
    cases = [((q, 256, c, 264, 0), 2), ((q, 256, c, 264, 34), 2),
             ((q, 256, c, 264, -1), 2), ((q, 256, c, 264, (1 << 63)-1), 2),
             ((q, 256, c, 263, 1), 2), ((q, 255, c, 264, 1), 2),
             ((None, 0, c, 264, 1), 2), ((None, 256, c, 264, 1), 2 << 32),
             ((q, 256, None, 264, 1), 2 << 32), ((None, 8713, c, 264, 1), 1 << 32),
             ((q, 256, None, 8713, 33), 1 << 32), ((q, 256, c, 264, 1), 0)]
    for arguments, expected in cases:
        if int(function(*arguments)) != expected:
            raise AssertionError("native ABI boundary mismatch")
    return {"passed": True, "integer_oracle_calls": count, "categories": categories,
            "direct_abi_calls": len(cases), "read_only_canaries_unchanged": True,
            "native_computes_every_visited_center_and_all_128_coordinates": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-source-manifest-sha256", required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu_started = time.monotonic(), time.process_time()
    report = {"schema": "pft.hia-gate33.native-qualification.v1", "passed": False,
              "compiler_commit": COMPILER, "model_calls": 0, "real_panel_reads": 0,
              "installed_runtime_modified": False, "original_gate128_modified": False}
    fd = None
    try:
        root = Path(__file__).resolve().parent
        manifest_path = root/"SOURCE_MANIFEST.json"
        if identity(manifest_path)["sha256"] != args.expected_source_manifest_sha256:
            raise ValueError("source manifest mismatch")
        manifest = json.loads(manifest_path.read_text())
        for name, expected in manifest["files"].items():
            if identity(root/name) != expected:
                raise ValueError("source file mismatch: "+name)
        report["source_manifest"] = identity(manifest_path)
        snapshot = args.output/"source_snapshot"
        snapshot.mkdir()
        (snapshot/"SOURCE_MANIFEST.json").write_bytes(manifest_path.read_bytes())
        for name in manifest["files"]:
            (snapshot/name).write_bytes((root/name).read_bytes())
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=args.compiler, text=True).strip()
        if head != COMPILER:
            raise ValueError("compiler pin mismatch")
        byte_abi = identity(args.compiler/"hepta/hia_native_byte_abi.py")
        if byte_abi["sha256"] != "65393efd9d0fee950b45e06976f07c917e77843ad6ba151e39f20c763e54be39":
            raise ValueError("borrowed-buffer backend source changed")
        sys.path.insert(0, str(args.compiler))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_native import emit_program_machine, compile_program_machine
        source = (root/"gate33.hepta").read_bytes()
        program = assemble_program(source)
        image = emit_program_machine(program, foreign_buffer_exports=(("pft_gate33", 8712),))
        build = compile_program_machine(image, program=program, output=args.output/"gate33.so",
                                        linker="ld", timeout_seconds=30)
        (args.output/"BUILD_RECEIPT.private.json").write_text(json.dumps(build, indent=2, sort_keys=True)+"\n")
        raw = (args.output/"gate33.so").read_bytes()
        fd = os.memfd_create("pft-gate33-qualification", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
        if os.write(fd, raw) != len(raw):
            raise OSError("native image write incomplete")
        fcntl.fcntl(fd, fcntl.F_ADD_SEALS, fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK |
                    fcntl.F_SEAL_WRITE | fcntl.F_SEAL_SEAL)
        library = ctypes.CDLL("/proc/self/fd/"+str(fd))
        function = library.pft_gate33
        function.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p,
                             ctypes.c_uint64, ctypes.c_int64]
        function.restype = ctypes.c_uint64
        report.update(qualify(function))
        report.update(artifact=identity(args.output/"gate33.so"), source=identity(root/"gate33.hepta"),
                      backend_source=byte_abi, core_sha256=build.get("core_sha256"),
                      machine_profile=image.profile, exported_functions=list(image.exports),
                      build_claims=build["claims"], max_borrowed_extent_bytes=8712,
                      python=platform.python_version(), platform=platform.platform())
    except Exception as error:
        report.update(error_type=type(error).__name__, error=str(error))
        (args.output/"FAILURE.txt").write_text(traceback.format_exc())
    finally:
        if fd is not None:
            os.close(fd)
        report["wall_seconds"] = time.monotonic()-started
        report["own_process_cpu_seconds"] = time.process_time()-cpu_started
        (args.output/"QUALIFICATION.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    print(json.dumps({k: report.get(k) for k in ("passed", "error", "integer_oracle_calls",
                                                "direct_abi_calls", "wall_seconds")}))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

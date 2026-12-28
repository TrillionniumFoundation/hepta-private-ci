#!/usr/bin/env python3
"""Compare complete candidate admission with verbatim frozen Rust gate blocks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
import os
from pathlib import Path
import traceback

from ndu_candidate_admission_cases import cases, invalid_frames, words
from ndu_candidate_admission_original import ROOT, compare_original, require, sha

GUARD = bytes(range(1, 34))
MODULE = "ndu_candidate_admission"
INVALID, SHORT = 0xffffffff, 0xfffffffe


class Probe:
    def __init__(self, library, symbol):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, source, expected, capacity=32, workspace=0, fill=0xa5):
        bodies = [source, bytes([fill]) * capacity, bytes([fill ^ 0xff]) * workspace]
        buffers = [bytearray(GUARD + body + GUARD) for body in bodies]
        before = [bytes(buffer) for buffer in buffers]
        arrays = [(ctypes.c_ubyte * len(buffer)).from_buffer(buffer) for buffer in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p)
                    for array in arrays]
        status = self.function(pointers[0], len(source), pointers[1], capacity,
                               pointers[2], workspace)
        require(status == (len(expected) if isinstance(expected, bytes) else expected),
                "candidate admission ABI return differs")
        require(bytes(buffers[0]) == before[0], "candidate source or guard changed")
        require(bytes(buffers[2]) == before[2], "unused workspace or guard changed")
        wanted = bytearray(before[1])
        if isinstance(expected, bytes):
            wanted[len(GUARD):len(GUARD) + len(expected)] = expected
        require(buffers[1] == wanted, "candidate reply, output tail or guard differs")


def run(args):
    path = args.report.resolve()
    require(not path.exists(), "candidate admission report already exists")
    work = path.parent / (path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.ndu-candidate-admission-abi.v1", "module": MODULE,
              "passed": False, "production_admission": False, "native_calls": 0,
              "original_projection_cases": 0, "failed": 0, "skipped": 0,
              "typed_consumer_qualified": False, "full_rust_crate_oracle": False,
              "whole_product_qualified": False, "historical_success_transferred": False}
    try:
        source = ROOT / "hia" / (MODULE + ".hepta")
        contract_path = ROOT / "hia" / (MODULE + ".buffer_contract.json")
        contract = json.loads(contract_path.read_bytes())
        require(contract["source_sha256"] == sha(source)
                and contract["source_bytes"] == source.stat().st_size,
                "candidate admission source differs from its contract")
        inputs = {str(p): sha(p) for p in (source, contract_path, Path(__file__).resolve(),
                  Path(__file__).with_name("ndu_candidate_admission_cases.py"))}
        for row in contract["qualification_sources"]:
            current = ROOT / row["path"]
            require(current.stat().st_size == row["bytes"] and sha(current) == row["sha256"],
                    "current candidate admission qualification source differs: " + row["path"])
            inputs[str(current)] = row["sha256"]
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                          args.build_profile, report)
            library = directory / ("libcodex_hia_" + MODULE + ".so")
            build = json.loads((directory / "build.json").read_bytes())
            component = build["modules"][MODULE]
            require(component["source_sha256"] == sha(source)
                    and component["codex_link_abi"]["library_sha256"] == sha(library),
                    "candidate admission source or library differs from the complete build")
            symbol = "codex_hia_" + MODULE
            report["production_admission"] = True
        else:
            library = args.development_library.resolve()
            symbol = args.development_symbol
            report["development_scope"] = "Isolated native gate comparison without current-build or product admission."
        inputs[str(library)] = sha(library)
        report["source_and_library"] = inputs
        corpus = list(cases())
        payload = b"".join(words(len(frame)) + frame for frame in corpus)
        expected, original_inputs = compare_original(work / "original", payload, args.rustc, report)
        require(len(expected) == len(corpus) * 32, "original candidate reply stream is incomplete")
        probe = Probe(library, symbol)
        for index, frame in enumerate(corpus):
            reply = expected[index * 32:(index + 1) * 32]
            probe.call(frame, reply, 32 if index % 2 == 0 else 71, index % 17, index % 256)
            report["native_calls"] += 1
            report["original_projection_cases"] += 1
        malformed = list(invalid_frames())
        for frame in malformed:
            for capacity in (0, 31, 32, 70):
                probe.call(frame, INVALID, capacity, 33)
                report["native_calls"] += 1
        for capacity in range(32):
            probe.call(corpus[-1], SHORT, capacity, 71)
            report["native_calls"] += 1
        samples = list(range(0, len(corpus), max(1, len(corpus) // 64)))

        def concurrent(index):
            probe.call(corpus[index], expected[index * 32:(index + 1) * 32], 67, 15, index % 256)

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(concurrent, samples))
        report["native_calls"] += len(samples)
        report.update(invalid_calls=4 * len(malformed), short_calls=32,
                      concurrent_calls=len(samples), source_and_guards_unchanged=True,
                      workspace_and_output_tails_unchanged=True,
                      maximum_shape={"organs": 32, "risk": 32, "resource": 32, "utility": 8},
                      full_width_signed_values=True,
                      nan_representation="No floating-point values; every raw i64 bit pattern is a value.")
        require(all(sha(p) == digest for group in (inputs, original_inputs)
                    for p, digest in group.items()), "candidate gate inputs changed during execution")
        if args.library_dir is not None:
            require(recheck_inputs(report), "complete current native build inputs changed")
        report["passed"] = True
    except Exception:
        report["failed"] += 1
        report["error"] = traceback.format_exc()
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--library-dir", type=Path)
    group.add_argument("--development-library", type=Path)
    parser.add_argument("--development-symbol", default="f0")
    parser.add_argument("--build-profile", default="current-locked")
    parser.add_argument("--rustc", default=os.environ.get("RUSTC", "rustc"))
    parser.add_argument("--report", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))

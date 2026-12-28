"""Record real B3 HIA calls separately from exact finite probability trees."""

import argparse
import ctypes
import json
from pathlib import Path
import platform
import struct
import sys
import time
import traceback

from build import COMPILER_SHA, SOURCES, require, sha, write
from generate_source import MODULE, render
from probability_tree import qualify_probability
from reference import update
from verify_cases import qualify


def expected_frame(source, output, workspace):
    if (len(source), len(output), len(workspace)) != (64, 32, 0):
        return 0xFFFFFFFF, output
    try:
        result = update(list(struct.unpack("<8Q", source)))
    except ValueError:
        return 0xFFFFFFFF, output
    return 32, struct.pack("<4Q", *result)


class Native:
    def __init__(self, build, trace):
        receipt = json.loads((build / "BUILD_RESULT.json").read_bytes())
        self.source = Path(__file__).resolve().parent
        require(receipt["status"] == "PASS" and receipt["compiler_sha256"] == COMPILER_SHA, "real B3 build")
        self.frozen = {name: sha(self.source / name) for name in SOURCES}
        require(receipt["source_files"] == self.frozen, "complete frozen inputs")
        require((self.source / (MODULE + ".hepta")).read_bytes() == render().encode(), "source identity")
        self.path = build / receipt["library"]
        self.library_sha256 = receipt["library_sha256"]
        require(sha(self.path) == self.library_sha256, "library identity")
        self.library = ctypes.CDLL(str(self.path.resolve()))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint32
        self.calls = self.rejections = self.call_wall_ns = 0
        self.trace = trace

    def invoke(self, label, source, output, workspace):
        expected, expected_output = expected_frame(source, output, workspace)
        originals, guard = (source, output, workspace), b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in originals]
        args = [value for buffer, raw in zip(buffers, originals, strict=True)
                for value in (ctypes.addressof(buffer) + 16, len(raw))]
        require(self.calls < 2096, "frozen physical native call cap")
        self.calls += 1
        self.trace.write(json.dumps(dict(phase="before", call=self.calls, label=label,
                                        source=source.hex(), output=output.hex(), workspace=workspace.hex())) + "\n")
        self.trace.flush()
        started = time.perf_counter_ns()
        status = self.function(*args)
        elapsed = time.perf_counter_ns() - started
        self.call_wall_ns += elapsed
        after = [bytes(buffer)[16:16 + len(raw)] for buffer, raw in zip(buffers, originals, strict=True)]
        guards = all(bytes(buffer)[:16] == guard and bytes(buffer)[16+len(raw):32+len(raw)] == guard
                     for buffer, raw in zip(buffers, originals, strict=True))
        unchanged = after[0] == source and after[2] == workspace
        self.trace.write(json.dumps(dict(phase="after", call=self.calls, status=status,
                                        expected_status=expected, output=after[1].hex(),
                                        guards_unchanged=guards, inputs_unchanged=unchanged,
                                        ctypes_call_wall_ns=elapsed)) + "\n")
        self.trace.flush()
        require(guards and unchanged, "input or guard changed")
        require((status, after[1]) == (expected, expected_output), "whole-frame exact parity")
        self.rejections += status == 0xFFFFFFFF
        return status, after[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu, native = time.perf_counter_ns(), time.process_time_ns(), None
    report = dict(schema="hepta.joint-sequential.qualification.v1", status="FAIL", argv=sys.argv,
                  python=sys.version, platform=platform.platform(), model_or_T_C_S_D_E_reads=0,
                  training_updates=0, production_selection_or_owner_calls=0,
                  declared_abi_bytes=dict(input=64, output=32, workspace=0),
                  memory_scope="logical ABI only; native stack/registers/loader/Python not inferred")
    try:
        require(__debug__ and sys.flags.optimize == 0, "Python optimization forbidden")
        with (args.output / "NATIVE_TRACE.jsonl").open("x") as trace:
            native = Native(args.build, trace)
            report.update(qualify(native, require))
        probability_started = time.perf_counter_ns()
        probability = qualify_probability(require, lambda i, row: write(args.output / f"TREE_{i}.json", row))
        write(args.output / "EXACT_PROBABILITY_TREES.json", probability)
        report.update(probability_tree_wall_ns=time.perf_counter_ns()-probability_started,
                      probability_tree_nodes=sum(t["enumerated_nodes"] for t in probability["trees"]),
                      probability_reference_transitions=sum(t["nonabsorbed_reference_transitions"] for t in probability["trees"]))
        require(native.frozen == {name: sha(native.source / name) for name in SOURCES}, "source changed")
        require(sha(native.path) == native.library_sha256, "library changed")
        report.update(status="PASS", source_files=native.frozen, library_sha256=native.library_sha256,
                      scope="finite Q24 statistics, ABI and mathematical nulls; no Hepta gain, independent evaluation or RSI result")
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        if native is not None:
            report.update(native_calls=native.calls, zero_write_rejections=native.rejections,
                          ctypes_call_wall_ns=native.call_wall_ns)
        report.update(wall_ns=time.perf_counter_ns()-started, process_cpu_ns=time.process_time_ns()-cpu)
        write(args.output / "QUALIFICATION.json", report)
        print(json.dumps({key: report[key] for key in ("status", "native_calls", "zero_write_rejections",
                         "probability_tree_nodes", "ctypes_call_wall_ns", "wall_ns", "error") if key in report}))


if __name__ == "__main__":
    main()

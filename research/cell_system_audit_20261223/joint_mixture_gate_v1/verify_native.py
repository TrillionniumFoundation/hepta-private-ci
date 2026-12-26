"""Record both real B3 kernels on frozen mathematical frames and paths."""

import argparse
from collections import Counter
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
from reference import old_single_update, update
from verify_cases import qualify

OLD_LIBRARY_SHA = "0836437e8232a774be2215215ea2d65f058c8044f580372d24f6edc41f74e611"
OLD_BUILD_SHA = "5607754b2c349291c554eac02d662caf82e6518aab70950ef79efffb8c6fdb9d"


def expected_frame(kind, source, output, workspace):
    sizes = (128, 96, 0) if kind == "mixture" else (64, 32, 0)
    if tuple(map(len, (source, output, workspace))) != sizes:
        return 0xFFFFFFFF, output
    try:
        words = list(struct.unpack("<" + "Q" * (sizes[0] // 8), source))
        result = update(words) if kind == "mixture" else old_single_update(words)
    except ValueError:
        return 0xFFFFFFFF, output
    return sizes[1], struct.pack("<" + "Q" * len(result), *result)


class Native:
    def __init__(self, build, baseline, trace):
        self.source = Path(__file__).resolve().parent
        receipt = json.loads((build / "BUILD_RESULT.json").read_bytes())
        self.frozen = {name: sha(self.source / name) for name in SOURCES}
        require(receipt["status"] == "PASS" and receipt["compiler_sha256"] == COMPILER_SHA,
                "actual recovered B3 build")
        require(receipt["source_files"] == self.frozen
                and (self.source / (MODULE + ".hepta")).read_bytes() == render().encode(), "frozen source")
        require(sha(baseline / "BUILD_RESULT.json") == OLD_BUILD_SHA, "original published V1 receipt")
        self.paths = {"mixture": build / receipt["library"],
                      "single": baseline / "libcell_joint_sequential_q24.so"}
        self.library_sha = {"mixture": receipt["library_sha256"], "single": OLD_LIBRARY_SHA}
        self.libraries, self.functions = {}, {}
        for kind, path in self.paths.items():
            require(sha(path) == self.library_sha[kind], "original exact ELF bytes")
            self.libraries[kind] = ctypes.CDLL(str(path.resolve()))
            function = self.libraries[kind].f0
            function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
            function.restype = ctypes.c_uint32
            self.functions[kind] = function
        self.calls, self.rejections, self.call_wall_ns = 0, 0, 0
        self.by_library, self.wall_by_library, self.trace = Counter(), Counter(), trace

    def invoke(self, kind, label, source, output, workspace):
        require(kind in self.functions, "fixed library role")
        expected, expected_output = expected_frame(kind, source, output, workspace)
        originals, guard = (source, output, workspace), b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in originals]
        args = [value for buffer, raw in zip(buffers, originals, strict=True)
                for value in (ctypes.addressof(buffer) + 16, len(raw))]
        require(self.calls < 8192, "frozen combined physical native cap")
        self.calls += 1
        self.by_library[kind] += 1
        self.trace.write(json.dumps(dict(phase="before", call=self.calls, kind=kind, label=label,
                                        source=source.hex(), output=output.hex(), workspace=workspace.hex())) + "\n")
        self.trace.flush()
        started = time.perf_counter_ns()
        status = self.functions[kind](*args)
        elapsed = time.perf_counter_ns() - started
        self.call_wall_ns += elapsed
        self.wall_by_library[kind] += elapsed
        after = [bytes(buffer)[16:16 + len(raw)] for buffer, raw in zip(buffers, originals, strict=True)]
        guards = all(bytes(buffer)[:16] == guard and bytes(buffer)[16+len(raw):32+len(raw)] == guard
                     for buffer, raw in zip(buffers, originals, strict=True))
        unchanged = after[0] == source and after[2] == workspace
        self.trace.write(json.dumps(dict(phase="after", call=self.calls, kind=kind, status=status,
                                        expected_status=expected, output=after[1].hex(),
                                        guards_unchanged=guards, inputs_unchanged=unchanged,
                                        ctypes_call_wall_ns=elapsed)) + "\n")
        self.trace.flush()
        require(guards and unchanged and (status, after[1]) == (expected, expected_output),
                "complete guarded exact parity")
        self.rejections += status == 0xFFFFFFFF
        return status, after[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu, native = time.perf_counter_ns(), time.process_time_ns(), None
    report = dict(schema="hepta.joint-mixture.qualification.v1", status="FAIL", argv=sys.argv,
                  python=sys.version, platform=platform.platform(), model_or_T_C_S_D_E_reads=0,
                  training_updates=0, production_selection_or_owner_calls=0,
                  declared_abi_bytes=dict(mixture=dict(input=128, output=96, workspace=0),
                                          single=dict(input=64, output=32, workspace=0)),
                  memory_scope="logical ABI only; stack/registers/loader/Python not inferred",
                  timing_scope="recorded qualification costs; fixed-order calls are not an unbiased performance benchmark")
    try:
        require(__debug__ and sys.flags.optimize == 0, "Python optimization forbidden")
        with (args.output / "NATIVE_TRACE.jsonl").open("x") as trace:
            native = Native(args.build, args.baseline, trace)
            report.update(qualify(native, require))
        probability_started = time.perf_counter_ns()
        probability = qualify_probability(require, lambda i, row: write(args.output / f"TREE_{i}.json", row))
        write(args.output / "EXACT_PROBABILITY_TREES.json", probability)
        report.update(probability_tree_wall_ns=time.perf_counter_ns()-probability_started,
                      probability_tree_nodes=sum(t["enumerated_nodes"] for t in probability["trees"]),
                      probability_reference_vector_transitions=sum(t["nonabsorbed_reference_vector_transitions"]
                                                                   for t in probability["trees"]))
        require(native.frozen == {name: sha(native.source / name) for name in SOURCES}, "source changed")
        require(all(sha(path) == native.library_sha[kind] for kind, path in native.paths.items()),
                "original or new library changed")
        require(sha(args.baseline / "BUILD_RESULT.json") == OLD_BUILD_SHA, "original receipt changed")
        report.update(status="PASS", source_files=native.frozen, library_sha256=native.library_sha,
                      scope="fixed integer mixture and constructive paths; no Hepta gain, E or RSI result")
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        if native is not None:
            report.update(native_calls=native.calls, calls_by_library=dict(native.by_library),
                          zero_write_rejections=native.rejections, ctypes_call_wall_ns=native.call_wall_ns,
                          ctypes_wall_ns_by_library=dict(native.wall_by_library))
        report.update(wall_ns=time.perf_counter_ns()-started, process_cpu_ns=time.process_time_ns()-cpu)
        write(args.output / "QUALIFICATION.json", report)
        print(json.dumps({key: report[key] for key in ("status", "native_calls", "calls_by_library",
                         "zero_write_rejections", "probability_tree_nodes", "ctypes_call_wall_ns", "wall_ns", "error")
                          if key in report}))


if __name__ == "__main__":
    main()

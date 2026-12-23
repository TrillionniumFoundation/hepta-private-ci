"""Real B3 entry calls, signed full-frame parity and frozen Fraction values."""

import argparse
import ctypes
from fractions import Fraction as F
import json
from pathlib import Path
import platform
import struct
import sys
import time
import traceback

from build import COMPILER_SHA, SOURCES, references, require, sha, write
from generate_source import MODULE, render
from reference import REJECT, fraction_oracles, transition
from verify_cases import qualify


def encoded_oracle(value):
    if value is None:
        return None
    action, costs = value
    return dict(action=action, costs=[[x.numerator, x.denominator] for x in costs])


class Native:
    def __init__(self, build, trace):
        receipt = json.loads((build / "BUILD_RESULT.json").read_bytes())
        self.source = Path(__file__).resolve().parent
        self.frozen = {name: sha(self.source / name) for name in SOURCES}
        self.reference_files = references(self.source)
        require(receipt["status"] == "PASS" and receipt["compiler_sha256"] == COMPILER_SHA, "real B3 build")
        require(receipt["source_files"] == self.frozen and receipt["reference_files"] == self.reference_files, "frozen build inputs")
        require((self.source / (MODULE + ".hepta")).read_bytes() == render().encode(), "generated source identity")
        self.path = build / receipt["library"]
        self.library_sha256 = receipt["library_sha256"]
        require(sha(self.path) == self.library_sha256, "loaded library identity")
        self.library = ctypes.CDLL(str(self.path.resolve()))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint32
        self.calls = self.rejections = self.call_wall_ns = self.positive = self.zero = 0
        self.trace = trace

    def invoke(self, label, source, output, workspace, *, legal):
        expected, expected_output = transition(source, output, workspace)
        require((expected == 64) == legal, "predeclared legal/reject case")
        ordinary = weighted = None
        if legal:
            ordinary, weighted = fraction_oracles(source)
            words = struct.unpack("<8Q", expected_output)
            exact = tuple(F(x, words[5]) for x in words[2:5])
            for oracle in (ordinary, weighted):
                if oracle is not None:
                    require(oracle == (words[1], exact), "independent Fraction action/value vectors")
        originals, guard = (source, output, workspace), b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in originals]
        args = [value for buffer, raw in zip(buffers, originals, strict=True)
                for value in (ctypes.addressof(buffer) + 16, len(raw))]
        self.calls += 1
        self.trace.write(json.dumps(dict(phase="before", call=self.calls, label=label,
                                        source=source.hex(), output=output.hex(), workspace=workspace.hex(),
                                        expected_status=expected, expected_output=expected_output.hex(),
                                        normalized=encoded_oracle(ordinary), unnormalized=encoded_oracle(weighted))) + "\n")
        self.trace.flush()
        started = time.perf_counter_ns()
        status = self.function(*args)
        elapsed = time.perf_counter_ns() - started
        self.call_wall_ns += elapsed
        after = [bytes(buffer)[16:16 + len(raw)] for buffer, raw in zip(buffers, originals, strict=True)]
        guards = all(bytes(buffer)[:16] == guard and bytes(buffer)[16 + len(raw):32 + len(raw)] == guard
                     for buffer, raw in zip(buffers, originals, strict=True))
        unchanged = after[0] == source and after[2] == workspace
        self.trace.write(json.dumps(dict(phase="after", call=self.calls, status=status,
                                        output=after[1].hex(), guards_unchanged=guards,
                                        inputs_unchanged=unchanged, ctypes_call_wall_ns=elapsed)) + "\n")
        self.trace.flush()
        require(guards and unchanged, "input or buffer guard changed")
        require((status, after[1]) == (expected, expected_output), "signed integer full-frame parity")
        self.rejections += status == REJECT
        if legal:
            self.positive += ordinary is not None
            self.zero += ordinary is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    started, cpu, native = time.perf_counter_ns(), time.process_time_ns(), None
    report = dict(schema="hepta.moment-h0-native.qualification.v1", status="FAIL", argv=sys.argv,
                  python=sys.version, platform=platform.platform(), new_training=0, T_D_E_reads=0,
                  observer_runs=0, MEM_native_calls=0, production_owner_calls=0,
                  declared_abi_bytes=dict(input=120, output=64, workspace=0, seven_input_moments=56),
                  memory_scope="ABI scalar bytes only; native stack/registers/loader and Python not measured")
    try:
        with (args.output / "NATIVE_TRACE.jsonl").open("x") as trace:
            native = Native(args.build, trace)
            report.update(qualify(native, require))
            counts = report["predeclared_counts"]
            require((native.calls, native.rejections, native.positive, native.zero)
                    == (counts["native_calls"], counts["zero_write_rejections"],
                        counts["positive_mass_cases"], counts["zero_mass_cases"]), "frozen invocation counts")
            require(native.frozen == {name: sha(native.source / name) for name in SOURCES}, "source changed")
            require(references(native.source) == native.reference_files, "reference changed")
            require(sha(native.path) == native.library_sha256, "library changed")
            report.update(status="PASS", source_files=native.frozen, reference_files=native.reference_files,
                          library_sha256=native.library_sha256, exact_value_disagreements=0,
                          scope="Bounded h=0 integer numeric qualification; no future planning, native MEM commit, speedup or RSI")
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        if native is not None:
            report.update(native_entry_calls=native.calls, zero_write_rejections=native.rejections,
                          positive_mass_cases=native.positive, zero_mass_cases=native.zero,
                          normalized_reference_vectors=native.positive,
                          unnormalized_reference_vectors=native.positive + native.zero,
                          ctypes_call_wall_ns=native.call_wall_ns)
        report.update(wall_ns=time.perf_counter_ns() - started, process_cpu_ns=time.process_time_ns() - cpu)
        write(args.output / "QUALIFICATION.json", report)
        print(json.dumps({key: report[key] for key in ("status", "native_entry_calls", "zero_write_rejections",
                                                      "ctypes_call_wall_ns", "wall_ns", "error") if key in report}))


if __name__ == "__main__":
    main()

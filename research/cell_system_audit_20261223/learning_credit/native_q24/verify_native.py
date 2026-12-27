"""Actual B3-built HIA calls checked by independent integer and Fraction oracles."""

import argparse
import ctypes
import json
from pathlib import Path
import platform
import sys
import time
import traceback

from build import COMPILER_SHA, SOURCES, require, sha, write
from generate_source import MODULE, render
from reference import REJECT, transition
from verify_cases import qualify


class Native:
    def __init__(self, build, trace):
        receipt = json.loads((build / "BUILD_RESULT.json").read_bytes())
        self.source = Path(__file__).resolve().parent
        require(receipt["status"] == "PASS" and receipt["compiler_sha256"] == COMPILER_SHA, "real B3 build")
        self.frozen = {name: sha(self.source / name) for name in SOURCES}
        require(receipt["source_files"] == self.frozen, "frozen inputs")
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
        expected, expected_output = transition(source, output, workspace)
        originals, guard = (source, output, workspace), b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in originals]
        args = [value for buffer, raw in zip(buffers, originals, strict=True)
                for value in (ctypes.addressof(buffer) + 16, len(raw))]
        self.calls += 1
        self.trace.write(json.dumps(dict(phase="before", call=self.calls, label=label,
                                        source=source.hex(), output=output.hex(),
                                        workspace=workspace.hex())) + "\n")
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
                                        expected_status=expected, output=after[1].hex(),
                                        guards_unchanged=guards, inputs_unchanged=unchanged,
                                        ctypes_call_wall_ns=elapsed)) + "\n")
        self.trace.flush()
        require(guards and unchanged, "input or guard changed")
        require((status, after[1]) == (expected, expected_output), "integer full-frame parity")
        self.rejections += status == REJECT
        return status, after[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu, native = time.perf_counter_ns(), time.process_time_ns(), None
    report = dict(schema="hepta.eligibility-q24.qualification.v1", status="FAIL", argv=sys.argv,
                  python=sys.version, platform=platform.platform(), training_updates=0, T_D_E_reads=0,
                  finite_edit_loss_cases=0, production_owner_calls=0,
                  declared_abi_bytes=dict(input=128, output=64, workspace=0, state=16, full_trace=32, diagonal_trace=16),
                  memory_scope="ABI scalar storage only; native stack, registers, loader and Python not measured")
    try:
        with (args.output / "NATIVE_TRACE.jsonl").open("x") as trace:
            native = Native(args.build, trace)
            report.update(qualify(native, require))
            require(native.frozen == {name: sha(native.source / name) for name in SOURCES}, "source changed")
            require(sha(native.path) == native.library_sha256, "library changed")
            report.update(status="PASS", source_files=native.frozen, library_sha256=native.library_sha256,
                          scope="Finite numeric Q24 recurrence; not a derivative of the integer map, finite-edit loss gain, production integration or RSI")
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        if native is not None:
            report.update(native_calls=native.calls, zero_write_rejections=native.rejections,
                          ctypes_call_wall_ns=native.call_wall_ns)
        report.update(wall_ns=time.perf_counter_ns() - started, process_cpu_ns=time.process_time_ns() - cpu)
        write(args.output / "QUALIFICATION.json", report)
        print(json.dumps({key: report[key] for key in ("status", "native_calls", "zero_write_rejections",
                                                      "ctypes_call_wall_ns", "wall_ns", "error") if key in report}))


if __name__ == "__main__":
    main()

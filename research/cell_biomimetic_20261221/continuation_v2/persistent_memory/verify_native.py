"""Real B3-library qualification against a separate exact integer oracle."""

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import time
import traceback

from build import COMPILER_SHA, SOURCES, require, sha, write
from cases import cases
from generate_source import MODULE, render
from reference import HOLD, LIMIT, READ, WRITE, checkpoint, command, decode, next_checkpoint, transition


class Native:
    def __init__(self, build, trace):
        receipt = json.loads((build / "BUILD_RESULT.json").read_bytes())
        source = Path(__file__).resolve().parent
        require(receipt["status"] == "PASS" and receipt["compiler_sha256"] == COMPILER_SHA, "real B3 build")
        require(receipt["source_files"] == {name: sha(source / name) for name in SOURCES}, "all frozen qualification inputs")
        require((source / (MODULE + ".hepta")).read_bytes() == render().encode(), "generated source")
        library = build / receipt["library"]
        require(sha(library) == receipt["library_sha256"], "native library identity")
        self.library = ctypes.CDLL(str(library.resolve()))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint32
        self.calls, self.rejections, self.native_ns, self.trace = 0, 0, 0, trace
        self.library_sha256 = receipt["library_sha256"]

    def step(self, label, source, output, workspace):
        expected, expected_output = transition(source, output, workspace)
        originals, guard = (source, output, workspace), b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in originals]
        args = [value for buffer, raw in zip(buffers, originals, strict=True)
                for value in (ctypes.addressof(buffer) + 16, len(raw))]
        self.calls += 1
        self.trace.write(json.dumps(dict(phase="before", call=self.calls, label=label,
                             source=source.hex(), output=output.hex(), workspace=workspace.hex())) + "\n")
        self.trace.flush()
        started = time.perf_counter_ns()
        status = self.function(*args)
        elapsed = time.perf_counter_ns() - started
        self.native_ns += elapsed
        after = [bytes(buf)[16:16 + len(raw)] for buf, raw in zip(buffers, originals, strict=True)]
        guards = all(bytes(buf)[:16] == guard and bytes(buf)[16 + len(raw):32 + len(raw)] == guard
                     for buf, raw in zip(buffers, originals, strict=True))
        self.trace.write(json.dumps(dict(phase="after", call=self.calls, label=label, status=status,
                             expected_status=expected, output=after[1].hex(), inputs_unchanged=after[0] == source and after[2] == workspace,
                             guards=guards, native_ns=elapsed)) + "\n")
        self.trace.flush()
        require(guards and after[0] == source and after[2] == workspace, "source/command/buffer boundary changed")
        require((status, after[1]) == (expected, expected_output), "native/oracle entire-frame parity")
        self.rejections += status >= 0xFFFFFFFC
        return status, after[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    report = dict(schema="hepta.persistent-memory-q24.qualification.v1", status="FAIL")
    started = time.perf_counter_ns()
    try:
        with (args.output / "NATIVE_TRACE.jsonl").open("x") as trace:
            native = Native(args.build, trace)
            records = cases()
            for item in records:
                status, _ = native.step(item["label"], item["source"], item["output"], item["workspace"])
                require(status == item["expected"], "predeclared boundary status: " + item["label"])
            cue = [LIMIT, -LIMIT, 1, -1, 0]
            state = checkpoint([0] * len(cue), generation=7)
            sequence = 1
            _, out = native.step("trajectory-write", state, b"\x6d" * 120, command(state, WRITE, sequence, values=cue))
            state = next_checkpoint(out)
            observed = []
            for hold_count in range(129):
                operation = READ if hold_count in (0, 1, 2, 4, 8, 16, 32, 64, 128) else HOLD
                sequence += 1
                _, out = native.step("trajectory:" + str(hold_count), state, b"\x6d" * 120, command(state, operation, sequence))
                state = next_checkpoint(out)
                require(decode(state)["values"] == cue, "exact cue after accepted transition")
                if operation == READ:
                    valid, epoch = struct.unpack_from("<QQ", out)
                    values = list(struct.unpack_from("<5i", out, 100))
                    require((valid, epoch, values) == (1, 1, cue), "exact readout")
                    observed.append(dict(accepted_transitions_after_write=hold_count + 1, values_q24=values))
            (args.output / "FINAL_CHECKPOINT.bin").write_bytes(state)
            report.update(status="PASS", boundary_cases=len(records), native_calls=native.calls,
                          zero_write_rejections=native.rejections, native_ns=native.native_ns,
                          library_sha256=native.library_sha256, final_checkpoint_sha256=hashlib.sha256(state).hexdigest(),
                          exact_readouts=observed,
                          scope="bounded native ABI and finite exact-cue trajectory; SQLite owner qualification is separate")
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["wall_ns"] = time.perf_counter_ns() - started
        write(args.output / "QUALIFICATION.json", report)
        print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()

"""Qualify the real fixed-B3 ring library against independent integer history."""

import argparse
import ctypes
import gzip
import hashlib
import json
from pathlib import Path
import platform
import time
import traceback

from build import COMPILER_SHA, SOURCES, require, sha, write
from cases import cases
from generate_source import MODULE, render
from reference import LIMIT, PUSH, READ, RESET, STALE, checkpoint, command, decode, next_checkpoint, readout, transition


class Native:
    def __init__(self, build, trace):
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "fixed native CPU ABI")
        receipt = json.loads((build / "BUILD_RESULT.json").read_bytes())
        source = Path(__file__).resolve().parent
        require(receipt["status"] == "PASS" and receipt["compiler_sha256"] == COMPILER_SHA, "real fixed-B3 build")
        require(receipt["source_files"] == {name: sha(source / name) for name in SOURCES}, "all frozen qualification sources")
        require((source / (MODULE + ".hepta")).read_bytes() == render().encode(), "generated-source identity only")
        require(receipt["library"] == "lib" + MODULE + ".so", "expected library basename")
        self.path = build / receipt["library"]
        require(sha(self.path) == receipt["library_sha256"], "actual native library bytes")
        self.library = ctypes.CDLL(str(self.path.resolve()))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint32
        self.calls, self.rejections, self.native_ns, self.trace = 0, 0, 0, trace
        self.library_sha256 = receipt["library_sha256"]

    def step(self, label, source, output, workspace):
        expected, expected_output = transition(source, output, workspace)
        originals, guard = (source, output, workspace), b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in originals]
        addresses = [ctypes.addressof(buffer) for buffer in buffers]
        require(all(addresses[i] + len(buffers[i]) <= addresses[j] or addresses[j] + len(buffers[j]) <= addresses[i]
                    for i in range(3) for j in range(i)), "three disjoint live allocations")
        args = [value for buffer, raw in zip(buffers, originals, strict=True)
                for value in (ctypes.addressof(buffer) + 16, len(raw))]
        self.calls += 1
        self.trace.write(json.dumps(dict(phase="before", call=self.calls, label=label,
                                        source=source.hex(), output=output.hex(), workspace=workspace.hex(),
                                        expected_status=expected, expected_output=expected_output.hex())) + "\n")
        self.trace.flush()
        started = time.perf_counter_ns()
        status = self.function(*args)
        elapsed = time.perf_counter_ns() - started
        self.native_ns += elapsed
        after = [bytes(buf)[16:16 + len(raw)] for buf, raw in zip(buffers, originals, strict=True)]
        guards = all(bytes(buf)[:16] == guard and bytes(buf)[16 + len(raw):32 + len(raw)] == guard
                     for buf, raw in zip(buffers, originals, strict=True))
        unchanged = after[0] == source and after[2] == workspace
        self.trace.write(json.dumps(dict(phase="after", call=self.calls, label=label, status=status,
                                        output=after[1].hex(), inputs_unchanged=unchanged,
                                        guards=guards, native_ns=elapsed)) + "\n")
        self.trace.flush()
        require(guards and unchanged, "source/workspace/guard bytes changed: " + label)
        require((status, after[1]) == (expected, expected_output), "native/oracle full-frame mismatch: " + label)
        if status >= 0xFFFFFFFC:
            require(after[1] == output, "rejection wrote output: " + label)
            self.rejections += 1
        return status, after[1]


def trajectory(native, capacity, destination):
    state, history, sequence, epoch = checkpoint([0] * capacity, generation=7), [], 0, 1
    delay_prefix, valid_reads, invalid_reads = [], 0, 0
    sentinel = b"\x6d" * (84 + 4 * capacity)
    for step in range(257):
        prefix = f"capacity-{capacity}/event-{step}"
        if step == 128:
            sequence += 1
            status, output = native.step(prefix + "/reset", state, sentinel, command(state, RESET, sequence))
            require(status == len(sentinel), "reset accepted")
            state, history, epoch = next_checkpoint(output), [], epoch + 1
            require(decode(state)["slots"] == [0] * capacity and readout(output) == (0, 0, 0), "reset clears payload and readout")
        value = [0, 1, -1, LIMIT, -LIMIT][step] if step < 5 else (step * 104729 + capacity * 8191) % (2 * LIMIT + 1) - LIMIT
        sequence += 1
        status, output = native.step(prefix + "/push", state, sentinel, command(state, PUSH, sequence, value=value))
        require(status == len(sentinel), "push accepted")
        state, history = next_checkpoint(output), (history + [value])[-capacity:]
        require(decode(state)["history"] == history and readout(output) == (0, 0, 0), "pushed chronological queue")
        lag = 4 if capacity == 5 else (17 * step) % capacity
        sequence += 1
        status, output = native.step(prefix + "/read", state, sentinel, command(state, READ, sequence, lag=lag))
        require(status == len(sentinel), "read accepted, including insufficient history")
        expected = (1, epoch, history[-1 - lag]) if lag < len(history) else (0, epoch, 0)
        require(readout(output) == expected, "independent append/tail read target")
        state = next_checkpoint(output)
        require(decode(state)["history"] == history, "read retains every ring value")
        valid_reads += expected[0]
        invalid_reads += 1 - expected[0]
        if capacity == 5 and step < 128:
            delay_prefix.append(dict(event_index=step, input_q24=value, lag=lag,
                                     read_valid=expected[0], read_q24=expected[2]))
        if step % 37 == 0:
            status, rejected = native.step(prefix + "/repeated-sequence", state, sentinel, command(state, READ, sequence))
            require(status == STALE and rejected == sentinel, "repeated accepted sequence rejected without writes")
    final = destination / f"FINAL_CAPACITY_{capacity}.bin"
    with final.open("xb") as stream:
        stream.write(state)
    require(decode(state)["revision"] == 515 and decode(state)["sequence"] == 515, "only 515 accepted transitions")
    return dict(capacity=capacity, pushes=257, reads=257, resets=1, repeated_request_rejections=7,
                valid_reads=valid_reads, insufficient_reads=invalid_reads,
                final_checkpoint_sha256=hashlib.sha256(state).hexdigest(),
                first128_lag4=delay_prefix)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source, destination, build = Path(__file__).resolve().parent, args.output.resolve(), args.build.resolve()
    require(source != destination and source not in destination.parents, "qualification outside frozen sources")
    destination.mkdir(parents=True, exist_ok=False)
    report = dict(schema="hepta.ring-delay-q24.qualification.v1", status="FAIL", native_calls=0)
    started = time.perf_counter_ns()
    native = None
    try:
        frozen = {name: sha(source / name) for name in SOURCES}
        write(destination / "QUALIFICATION_INPUT.json", dict(source_files=frozen,
              build_result_sha256=sha(build / "BUILD_RESULT.json"), capacities=[1, 2, 5, 64],
              pushes_per_capacity=257, reset_before_event=128,
              data_origin="fixed integer qualification trajectories; no fair-budget study data"))
        with gzip.open(destination / "NATIVE_TRACE.jsonl.gz", "xt", encoding="utf-8") as trace:
            native = Native(build, trace)
            records = cases()
            for record in records:
                status, _ = native.step(record["label"], record["source"], record["output"], record["workspace"])
                require(status == record["expected"], "predeclared boundary status: " + record["label"])
            trajectories = [trajectory(native, capacity, destination) for capacity in (1, 2, 5, 64)]
        require(frozen == {name: sha(source / name) for name in SOURCES}, "sources changed during qualification")
        require(sha(native.path) == native.library_sha256, "library changed during qualification")
        report.update(status="PASS", boundary_cases=len(records), trajectories=trajectories,
                      library_sha256=native.library_sha256,
                      native_trace_sha256=sha(destination / "NATIVE_TRACE.jsonl.gz"),
                      scope="finite native ring ABI, full-frame parity, exact lag readouts; no durable owner, fair-budget task rerun, adoption, or RSI")
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        if native is not None:
            report.update(native_calls=native.calls, zero_write_rejections=native.rejections, native_ns=native.native_ns)
        report["wall_ns"] = time.perf_counter_ns() - started
        write(destination / "QUALIFICATION.json", report)
        print(json.dumps({key: report[key] for key in ("status", "boundary_cases", "native_calls", "zero_write_rejections", "wall_ns", "error") if key in report}, sort_keys=True))


if __name__ == "__main__":
    main()

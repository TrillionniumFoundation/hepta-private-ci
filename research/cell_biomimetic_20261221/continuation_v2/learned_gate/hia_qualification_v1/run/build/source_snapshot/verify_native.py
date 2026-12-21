"""Run actual HIA against original A5a Rust readouts and fixed integer boundaries."""

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import platform
import struct
import time
import traceback

from generate_source import MODULE, render
from reference import LIMIT, PROFILE, Q, decode_original, pack, raw_reference, require
from build import SOURCES

COMPILER_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Native:
    def __init__(self, build, trace):
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "CPU target")
        receipt = json.loads((build / "BUILD_RESULT.json").read_bytes())
        require(receipt["status"] == "PASS" and receipt["compiler_sha256"] == COMPILER_SHA, "fixed real B3 build")
        source = Path(__file__).resolve().parent
        require(receipt["source_files"] == {name: sha((source / name).read_bytes()) for name in SOURCES}, "frozen complete qualification source")
        require((build / (MODULE + ".hepta")).read_text() == render(), "exact generated HIA")
        library = build / receipt["library"]
        require(sha(library.read_bytes()) == receipt["library_sha256"], "compiled library pin")
        self.library_pin = receipt["library_sha256"]
        self.handle = ctypes.CDLL(str(library))
        self.function = self.handle.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint32
        self.trace, self.calls, self.rejections, self.elapsed_ns = trace, 0, 0, 0

    def call(self, label, buffers):
        expected, expected_output = raw_reference(*buffers)
        guard = b"\xa7" * 16
        memory = [ctypes.create_string_buffer(guard + raw + guard, len(raw) + 32) for raw in buffers]
        arguments = [item for allocated, raw in zip(memory, buffers, strict=True) for item in (ctypes.addressof(allocated) + 16, len(raw))]
        self.calls += 1
        self.trace.write(json.dumps(dict(event="before", call=self.calls, label=label, buffers_hex=[raw.hex() for raw in buffers])) + "\n")
        self.trace.flush()
        started = time.perf_counter_ns()
        status = self.function(*arguments)
        elapsed = time.perf_counter_ns() - started
        self.elapsed_ns += elapsed
        after = tuple(bytes(allocated)[16:16 + len(raw)] for allocated, raw in zip(memory, buffers, strict=True))
        guards = all(bytes(allocated)[:16] == guard and bytes(allocated)[16 + len(raw):] == guard for allocated, raw in zip(memory, buffers, strict=True))
        self.trace.write(json.dumps(dict(event="after", call=self.calls, label=label, status=status, expected_status=expected,
                                        native_ns=elapsed, guards_intact=guards, buffers_hex=[raw.hex() for raw in after])) + "\n")
        self.trace.flush()
        require(guards and after[0] == buffers[0] and after[2] == buffers[2], "owned input/guard preservation")
        require(status == expected and after[1] == expected_output, "exact integer ABI oracle")
        self.rejections += int(status >= 0xFFFFFFFE)
        return status, after[1]


def evaluation_pin(report):
    encoded = bytearray(report["metric"].encode())
    encoded.extend(struct.pack(">Q", len(report["rows"])))
    for row in report["rows"]:
        encoded.extend(bytes.fromhex(row["row_id"]) + bytes.fromhex(row["source_receipt_digest"]))
        for batch in row["batches_baseline_then_candidate"]:
            request = batch["request_id"].encode()
            encoded.extend(struct.pack(">Q", len(request)) + request + struct.pack(">Q", batch["generation"]))
            for key in ("encoder_digest", "input_digest", "feature_digest"):
                encoded.extend(bytes.fromhex(batch[key]))
            values = batch["features_q24"]
            encoded.extend(struct.pack(">Q", len(values)) + struct.pack(f">{len(values)}q", *values))
        targets = row["targets_q24"]
        encoded.extend(struct.pack(">Q", len(targets)) + struct.pack(f">{len(targets)}q", *targets))
    return sha(encoded)


def original_a5a(native, case):
    names = ("HANDOFF_EVALUATION.json", "native-head.json", "completed/material.json", "completed/completion.json", "completed/candidate.bin")
    raw = {name: (case / name).read_bytes() for name in names}
    report = json.loads(raw["HANDOFF_EVALUATION.json"])
    for name, key in (("native-head.json", "native_payload_digest"), ("completed/material.json", "material_canonical_digest"),
                      ("completed/completion.json", "completion_canonical_digest"), ("completed/candidate.bin", "candidate_payload_digest")):
        require(sha(raw[name]) == report[key], "original A5a byte pin: " + name)
    require(report["schema"] == "hepta.scalar-credit.handoff.qualification.v1" and len(report["rows"]) == 2, "original paired qualification")
    require(evaluation_pin(report) == report["evaluation_digest"] and sha(report["metric"].encode()) == report["metric_digest"], "original ordered evaluation pin")
    material, completion = json.loads(raw["completed/material.json"]), json.loads(raw["completed/completion.json"])
    require(material[0] == "hepta.scalar-credit.material.v1" and completion["domain"] == "hepta.scalar-credit.completion.v1", "original material/completion profile")
    require(completion["request"] == material[1] and completion["credit_calls"] == 1, "original attempt relation")
    require(bytes(completion["candidate_payload"]) == raw["completed/candidate.bin"], "original completion candidate")
    source = decode_original(bytes(material[3]), report["source_payload_digest"])
    candidate = decode_original(raw["completed/candidate.bin"], report["candidate_payload_digest"])
    require(candidate == json.loads(raw["native-head.json"]), "native JSON exactly reconstructs original candidate")
    require(bytes(source["head_digest"]).hex() == report["source_head_digest"] and bytes(candidate["head_digest"]).hex() == report["semantic_head_digest"], "original semantic heads")
    errors, observations = [0, 0], []
    for row_index, row in enumerate(report["rows"]):
        for side, head in enumerate((source, candidate)):
            batch = row["batches_baseline_then_candidate"][side]
            require(batch["generation"] == head["generation"] and bytes(head["encoder_digest"]).hex() == batch["encoder_digest"], "original Rust batch lineage")
            status, output = native.call(f"a5a-row{row_index}-side{side}", pack(head, batch["features_q24"]))
            require(status < 0xFFFFFFFE, "original Rust accepted head")
            actions = head["action_width"]
            scores = struct.unpack(f"<{actions + 2}qQ", output)
            actual = dict(action_logits_q24=list(scores[:actions]), value_q24=scores[actions], uncertainty_q24=scores[actions + 1], abstain=bool(scores[-1]))
            require(actual == row["rust_outputs_baseline_then_candidate"][side], "each original Rust readout")
            errors[side] += sum((value - target) ** 2 for value, target in zip(scores[:actions + 1], row["targets_q24"], strict=True))
            observations.append(dict(row=row_index, side=side, **actual))
    require(errors == [report["baseline_squared_error_q48"], report["candidate_squared_error_q48"]], "original paired Rust SSE")
    require(raw == {name: (case / name).read_bytes() for name in names}, "original A5a bytes changed")
    return dict(input_files={name: sha(value) for name, value in raw.items()}, readouts=observations, paired_squared_error_q48=errors)


def boundary_cases():
    def head(width=1, actions=1, weights=None, bias=None, threshold=0):
        rows = actions + 2
        return dict(profile=PROFILE, input_width=width, action_width=actions, weights_q24=weights or [1] + [0] * (rows * width - 1), bias_q24=bias or [0] * rows, abstain_threshold_q24=threshold)
    for value in (-Q - 1, -Q, -Q + 1, -Q // 2, -1, 0, 1, Q // 2, Q - 1, Q, Q + 1):
        yield f"toward-zero-{value}", pack(head(), [value])
    for sign in (-1, 1):
        yield f"maximum-output-{sign}", pack(head(weights=[sign * LIMIT, 0, 0]), [Q])
    for threshold in (Q // 4, Q // 4 - 1):
        yield f"threshold-{threshold}", pack(head(bias=[0, 0, Q // 4], threshold=threshold), [0])
    yield "negative-uncertainty", pack(head(bias=[0, 0, -1]), [0])
    yield "output-range", pack(head(weights=[LIMIT, 0, 0]), [LIMIT])
    yield "max-width-cancellation", pack(head(64, 16, ([LIMIT] * 32 + [-LIMIT] * 32) * 18, [LIMIT] * 18), [LIMIT] * 64)
    source, output, workspace = pack(head(), [0])
    yield "parameter-range", (struct.pack("<i", LIMIT + 1) + source[4:], output, workspace)
    yield "feature-range", (source, output, workspace[:32] + struct.pack("<i", LIMIT + 1))
    yield "threshold-range", (source, output, workspace[:24] + struct.pack("<q", -1) + workspace[32:])
    yield "short-workspace", (source, output, workspace[:31])
    yield "source-shape", (source[:-1], output, workspace)
    yield "output-shape", (source, output[:-1], workspace)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True, type=Path)
    parser.add_argument("--a5a-case", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    result = dict(schema="hepta.native-head-q24.qualification.v1", status="FAIL")
    started = time.perf_counter_ns()
    try:
        with (args.output / "NATIVE_TRACE.jsonl").open("x") as trace:
            native = Native(args.build.resolve(), trace)
            original = original_a5a(native, args.a5a_case.resolve())
            count = 0
            for label, buffers in boundary_cases():
                native.call(label, buffers)
                count += 1
            result.update(status="PASS", original_a5a=original, library_sha256=native.library_pin,
                          a5a_native_calls=4, boundary_native_calls=count, native_calls=native.calls,
                          rejection_calls=native.rejections, native_ns=native.elapsed_ns,
                          no_precision_conversion=True, production_adoptions=0)
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        result["wall_ns"] = time.perf_counter_ns() - started
        (args.output / "RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        print(json.dumps({key: result[key] for key in ("status", "native_calls", "wall_ns") if key in result}))


if __name__ == "__main__":
    main()

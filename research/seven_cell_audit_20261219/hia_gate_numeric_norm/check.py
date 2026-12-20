"""Execute the new HIA norm operators against independent exact arithmetic."""

import argparse
import ctypes
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import resource
import struct
import time
import traceback

from build import MODULES, require, sha, verify_source, write


Q = 4096
MAGIC = int.from_bytes(b"HMCNORM1", "little")
INVALID = 0xFFFFFFFF
OLD_PINS = {
    "dot": "b10d1608e63ac6239e90aa35b16a4563a290617e59f132764db9075857f35d49",
    "clip": "7293b989207aacc712c049c420d164a5db0775abbdd28097ef51d93fa671d1bb",
    "logits": "b9abca2acb232b7a238c2a6a680b326ae1ea7c56e80e5292115dbd9c8f82c431",
}


def packed(kind, values):
    values = list(values)
    return struct.pack("<" + kind * len(values), *values)


def header(phase, n, h, b):
    return packed("Q", [MAGIC, phase, n, h, b, Q])


def change_word(raw, index, value):
    changed = bytearray(raw)
    struct.pack_into("<Q", changed, 8 * index, value)
    return bytes(changed)


class Native:
    def __init__(self):
        self.handles = []
        self.functions = {}
        self.calls = {}
        self.rejections = []

    def load(self, name, path, expected, symbol="f0"):
        require(sha(path) == expected, "library pin: " + name)
        handle = ctypes.CDLL(str(path.resolve()))
        self.handles.append(handle)
        function = getattr(handle, symbol)
        function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        function.restype = ctypes.c_uint64
        self.functions[name] = function
        self.calls[name] = 0

    def call(self, name, source, output, workspace, *, reject=None):
        before = (source, output, workspace)
        guard = b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in before]
        args = [
            v
            for buf, raw in zip(buffers, before, strict=True)
            for v in (ctypes.addressof(buf) + 16, len(raw))
        ]
        status = self.functions[name](*args)
        self.calls[name] += 1
        after = []
        for buf, raw in zip(buffers, before, strict=True):
            data = bytes(buf)
            require(
                data[:16] == guard and data[16 + len(raw) : 32 + len(raw)] == guard,
                "native buffer canary: " + name,
            )
            after.append(data[16 : 16 + len(raw)])
        require(after[0] == source, "source mutation: " + name)
        if reject is not None:
            require(
                status == INVALID and tuple(after) == before, "rejection: " + reject
            )
            self.rejections.append({"stage": name, "case": reject, "status": status})
        else:
            expected_status = 0 if name in MODULES else len(output)
            require(status == expected_status, "success status: " + name)
            if name in MODULES or name == "dot":
                require(after[2] == workspace, "workspace mutation: " + name)
        return after[1], after[2]


def artifact(n, h, b, w, v, biases, tails):
    count = (n + 1) * h + (h + 1) * b
    raw = struct.pack("<8sHHHHII", b"HMCELL3\0", 1, n, h, b, Q, count)
    return raw + packed("h", [*w, *biases, *v, *tails])


def parse_artifact(raw):
    require(len(raw) >= 24, "artifact header length")
    magic, version, n, h, b, scale, count = struct.unpack_from("<8sHHHHII", raw)
    require((magic, version, scale) == (b"HMCELL3\0", 1, Q), "artifact identity")
    require(1 <= n <= 512 and 1 <= h <= 1024 and 1 <= b <= 32, "artifact shape")
    require(
        count == (n + 1) * h + (h + 1) * b and len(raw) == 24 + 2 * count,
        "artifact count/size",
    )
    values = struct.unpack_from("<" + "h" * count, raw, 24)
    w, biases = values[: n * h], values[n * h : (n + 1) * h]
    v, tails = values[(n + 1) * h : -b], values[-b:]
    return n, h, b, w, v, biases, tails


def fixtures():
    yield "zero_bias_low", artifact(1, 1, 1, [0], [0], [-32768], [-32768]), [-1]
    yield "zero_bias_high", artifact(1, 1, 1, [0], [0], [32767], [32767]), [1]
    yield "rounding_source", artifact(1, 1, 1, [1024], [6], [0], [-Q]), [Q]
    yield "rounding_candidate", artifact(1, 1, 1, [2048], [3], [0], [-Q]), [Q]
    yield "hard_tanh", artifact(1, 1, 1, [2 * Q], [Q], [0], [0]), [Q * Q]
    cycle = [-32768, -4096, -1, 0, 1, 2048, 32767]
    w = [cycle[i % len(cycle)] for i in range(35)]
    v = [cycle[-1 - i % len(cycle)] for i in range(15)]
    yield (
        "mixed",
        artifact(7, 5, 3, w, v, cycle[:5], cycle[-3:]),
        [-Q * Q, -Q, -2048, 0, 2048, Q, Q * Q],
    )
    v = [cycle[i % len(cycle)] for i in range(256 * 3)]
    yield (
        "all_i16",
        artifact(256, 256, 3, range(-32768, 32768), v, [-32768] * 256, [32767] * 3),
        None,
    )
    yield (
        "maximum",
        artifact(
            512,
            1024,
            32,
            [-32768] * (512 * 1024),
            [-32768] * (1024 * 32),
            [-32768] * 1024,
            [32767] * 32,
        ),
        None,
    )


def model_reference(native, model, q, bounds):
    n, h, b, w, v, biases, tails = model
    require(len(q) == n and all(-Q * Q <= x <= Q * Q for x in q), "input domain")
    features = [(x + Q // 2) // Q for x in q]
    state, _ = native.call(
        "dot", packed("h", w), bytes(8 * (h + 1)), packed("h", features)
    )
    state, _ = native.call("clip", packed("h", biases), state, b"")
    raw, _ = native.call("logits", packed("h", [*v, *tails]), bytes(8 * b), state)
    deployed = [F(x, Q * Q) for x in struct.unpack("<" + "q" * b, raw)]
    rows = []
    for kind, inputs, bound_index in [
        ("Q12", [F(x, Q) for x in features], 1),
        ("Q24", [F(x, Q * Q) for x in q], 0),
    ]:
        hidden = [
            max(
                F(-1),
                min(
                    F(1),
                    F(biases[j], Q)
                    + sum(inputs[i] * F(w[i * h + j], Q) for i in range(n)),
                ),
            )
            for j in range(h)
        ]
        reference = [
            F(tails[k], Q) + sum(hidden[j] * F(v[j * b + k], Q) for j in range(h))
            for k in range(b)
        ]
        errors = [abs(a - t) for a, t in zip(deployed, reference, strict=True)]
        require(
            all(error <= bounds[k][bound_index] for k, error in enumerate(errors)),
            "actual MEM logit exceeds " + kind + " bound",
        )
        rows.append(
            {
                "reference": kind,
                "actual_logits": list(map(str, deployed)),
                "reference_logits": list(map(str, reference)),
                "errors": list(map(str, errors)),
            }
        )
    return rows


def success_cases(native):
    rows, packets = [], {}
    for name, raw, q in fixtures():
        print(
            json.dumps({"case_started": name, "artifact_bytes": len(raw)}), flush=True
        )
        model = parse_artifact(raw)
        n, h, b, w, v, _, _ = model
        norms = [Q + sum(abs(w[i * h + j]) for i in range(n)) for j in range(h)]
        numerators = [
            (
                sum(abs(v[j * b + k]) * norms[j] for j in range(h)),
                sum(abs(v[j * b + k]) for j in range(h)),
            )
            for k in range(b)
        ]
        stage1, _ = native.call(
            MODULES[0], packed("h", w), b"\x6d" * (48 + 8 * h), header(0, n, h, b)
        )
        require(
            stage1 == header(1, n, h, b) + packed("Q", norms),
            "input norm bytes: " + name,
        )
        stage2, _ = native.call(
            MODULES[1], packed("h", v), b"\x6d" * (48 + 16 * b), stage1
        )
        expected = header(2, n, h, b) + packed(
            "Q", (x for pair in numerators for x in pair)
        )
        require(stage2 == expected, "output norm bytes: " + name)
        decoded = struct.unpack_from("<" + "Q" * (2 * b), stage2, 48)
        bounds = [
            (F(decoded[2 * k], 2 * Q**3), F(decoded[2 * k + 1], 2 * Q**2))
            for k in range(b)
        ]
        hidden_bounds = [
            F(1, 2 * Q) + sum(F(abs(w[i * h + j]), 2 * Q**2) for i in range(n))
            for j in range(h)
        ]
        direct = [
            (
                sum(F(abs(v[j * b + k]), Q) * hidden_bounds[j] for j in range(h)),
                sum(F(abs(v[j * b + k]), 2 * Q**2) for j in range(h)),
            )
            for k in range(b)
        ]
        require(bounds == direct, "independent Fraction formula: " + name)
        row = {
            "case": name,
            "shape": [n, h, b],
            "artifact_sha256": hashlib.sha256(raw).hexdigest(),
            "artifact_bytes": len(raw),
            "stage1_sha256": hashlib.sha256(stage1).hexdigest(),
            "stage2_sha256": hashlib.sha256(stage2).hexdigest(),
            "norm_range": [min(norms), max(norms)],
            "Q24_bounds": [str(pair[0]) for pair in bounds],
            "Q12_bounds": [str(pair[1]) for pair in bounds],
        }
        if q is not None:
            row["actual_MEM_references"] = model_reference(native, model, q, bounds)
        rows.append(row)
        print(
            json.dumps(
                {
                    "case_completed": name,
                    "stage1_sha256": row["stage1_sha256"],
                    "stage2_sha256": row["stage2_sha256"],
                }
            ),
            flush=True,
        )
        if name in ("zero_bias_low", "zero_bias_high", "mixed"):
            packets[name] = (model, stage1, stage2)
        if name == "maximum":
            require(norms == [16781312] * h, "maximum first stage")
            require(
                numerators == [(563087392374784, 33554432)] * b, "maximum second stage"
            )
            require(bounds == [(F(4097), F(1))] * b, "maximum bound numerators")
    require(
        packets["zero_bias_low"][1:] == packets["zero_bias_high"][1:], "bias exclusion"
    )
    return rows, packets["mixed"]


def rejection_cases(native, fixture):
    model, stage1, _ = fixture
    n, h, b, w, v, _, _ = model
    for stage, source, packet, output_size in [
        (MODULES[0], packed("h", w), header(0, n, h, b), 48 + 8 * h),
        (MODULES[1], packed("h", v), stage1, 48 + 16 * b),
    ]:
        output = b"\xcd" * output_size
        mutations = [
            ("empty_packet", b""),
            ("short_packet", packet[:-1]),
            ("long_packet", packet + b"\0"),
            ("bad_magic", change_word(packet, 0, 0)),
            ("bad_phase", change_word(packet, 1, 2)),
            ("bad_Q", change_word(packet, 5, Q - 1)),
        ]
        for index, values in [
            (2, [0, 513, (1 << 64) - 1]),
            (3, [0, 1025]),
            (4, [0, 33]),
        ]:
            mutations += [
                (f"field_{index}_{value}", change_word(packet, index, value))
                for value in values
            ]
        if stage == MODULES[1]:
            mutations += [
                ("norm_low", change_word(packet, 6, Q - 1)),
                ("last_norm_high", change_word(packet, 5 + h, Q + n * 32768 + 1)),
                ("last_norm_u64max", change_word(packet, 5 + h, (1 << 64) - 1)),
                ("norm_packet_over_cap", packet + bytes(1048577 - len(packet))),
            ]
        for label, changed in mutations:
            native.call(stage, source, output, changed, reject=label)
        for label, changed in [
            ("source_short", source[:-1]),
            ("source_long", source + b"\0"),
            ("source_over_cap", source + bytes(1048577 - len(source))),
        ]:
            native.call(stage, changed, output, packet, reject=label)
        for label, changed in [
            ("output_short", output[:-1]),
            ("output_long", output + b"\0"),
        ]:
            native.call(stage, source, changed, packet, reject=label)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--memory-libraries", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    report = {"schema": "hepta.hia-norm-check.v1", "status": "FAIL", "cases": []}
    report["started_utc"] = datetime.now(timezone.utc).isoformat()
    native = Native()
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        frozen = verify_source(args.freeze)
        build = json.loads((args.build / "BUILD_RESULT.json").read_bytes())
        require(
            build["status"] == "PASS" and build["source_files"] == frozen["files"],
            "built source",
        )
        require(build["freeze_sha256"] == sha(args.freeze), "build freeze identity")
        require(
            [row["name"] for row in build["modules"]] == list(MODULES), "built modules"
        )
        for row in build["modules"]:
            native.load(row["name"], args.build / row["library"], row["library_sha256"])
        for phase, expected in OLD_PINS.items():
            symbol = "codex_hia_memory_cell_q12_" + phase
            native.load(
                phase,
                args.memory_libraries / ("lib" + symbol + ".so"),
                expected,
                symbol,
            )
        report["cases"], mixed = success_cases(native)
        rejection_cases(native, mixed)
        require(verify_source(args.freeze) == frozen, "post-run source drift")
        report.update(
            status="PASS",
            source_drift=False,
            source_files=frozen["files"],
            freeze_sha256=sha(args.freeze),
            build_result_sha256=sha(args.build / "BUILD_RESULT.json"),
            library_sha256={
                row["name"]: row["library_sha256"] for row in build["modules"]
            },
            old_library_sha256=OLD_PINS,
            production_gate_integrated=False,
        )
    except Exception:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report.update(
            calls=native.calls,
            rejections=native.rejections,
            wall_seconds=time.perf_counter() - started,
            cpu_seconds=time.process_time() - cpu,
        )
        write(args.output / "CHECK_RESULT.json", report)
        print(
            json.dumps(
                {
                    "status": report["status"],
                    "calls": native.calls,
                    "cases": len(report["cases"]),
                    "rejections": len(native.rejections),
                    "wall_seconds": report["wall_seconds"],
                },
                sort_keys=True,
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()

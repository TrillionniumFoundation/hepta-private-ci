"""Independent exact-integer row oracle and bounded projection-change audit.

The retained HIA source is never imported by the oracle. No test in this file
claims semantic perception, an all-input compiler proof or product adoption.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

Q = 1 << 24
H = 8 * Q
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
SEED = 202701010617


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def trunc(n, denominator=Q):
    return (abs(n) // denominator) * (-1 if n < 0 else 1)


def frame(x, w, bias):
    return struct.pack("<QQq", 1, len(x), bias) + struct.pack(
        f"<{2 * len(x)}q", *x, *w
    )


def oracle(source, output, workspace):
    """Decode the public contract, calculate with arbitrary precision integers."""
    if len(source) < 24 or workspace:
        return INVALID, output
    version, n = struct.unpack_from("<QQ", source)
    if version != 1 or not 1 <= n <= 4096 or len(source) != 24 + 16 * n:
        return INVALID, output
    if len(output) < 32:
        return SHORT, output
    bias, = struct.unpack_from("<q", source, 16)
    values = struct.unpack_from(f"<{2 * n}q", source, 24)
    if any(abs(v) > H for v in (bias, *values)):
        return INVALID, output
    total = Q * bias + sum(a * b for a, b in zip(values[:n], values[n:]))
    answer = trunc(total)
    status = int(abs(answer) > H)
    reply = struct.pack("<QQQq", 1, n, status, 0 if status else answer)
    return 32, reply + output[32:]


def cases():
    def row(label, x, w, bias=0):
        return label, frame(x, w, bias), 49, b""

    yield row("zero", [0], [0])
    for sign in (-1, 1):
        for remainder in (1, Q // 2, Q - 1, Q, Q + 1):
            yield row(f"post-truncation-limit-{sign}-{remainder}", [remainder], [sign], sign * H)
        yield row(f"single-final-truncation-{sign}", [sign, sign], [Q // 2, Q // 2])
        yield row(f"full-width-over-range-{sign}", [sign * H] * 4096, [H] * 4096)
    for bias in (-7, 7):
        x = [H] * 2048 + [-H] * 2048
        if bias < 0:
            x.reverse()
        yield row(f"full-width-high-limb-cancellation-{bias}", x, [H] * 4096, bias)
    yield row("full-width-zero-weights", [H] * 4096, [0] * 4096, H)
    rng = random.Random(SEED)
    for i in range(48):
        n = (1, 2, 3, 7, 31, 64)[i % 6]
        x = [rng.randint(-H, H) for _ in range(n)]
        w = [rng.randint(-Q // 64, Q // 64) for _ in range(n)]
        yield row(f"seeded-{i}", x, w, rng.randint(-Q, Q))
    valid = frame([1], [1], 0)
    malformed = [(f"short-source-{n}", valid[:n]) for n in (0, 7, 23, 24, 39)]
    malformed += [("trailing-byte", valid + b"\0")]
    for version in (0, 2, (1 << 64) - 1):
        malformed.append((f"bad-schema-{version}", struct.pack("<Q", version) + valid[8:]))
    for count in (0, 4097, (1 << 64) - 1):
        malformed.append((f"bad-count-{count}", valid[:8] + struct.pack("<Q", count) + valid[16:]))
    for label, source in malformed:
        for cap in (0, 31, 49):
            yield label + f"-capacity-{cap}", source, cap, b""
    for offset in (16, 24, 32):
        for value in (-H - 1, H + 1, -(1 << 63), (1 << 63) - 1):
            raw = bytearray(valid)
            struct.pack_into("<q", raw, offset, value)
            for cap in (31, 49):
                yield f"domain-{offset}-{value}-capacity-{cap}", bytes(raw), cap, b""
    for cap in (0, 1, 7, 31, 32, 33, 49):
        yield f"output-capacity-{cap}", valid, cap, b""
    for cap in (0, 31, 49):
        yield f"workspace-before-capacity-{cap}", valid, cap, b"w"


def generate(destination):
    destination.mkdir(parents=True, exist_ok=True)
    workload = {"schema": "hepta.hia.agent.workload.v2", "warmup_iterations": 0,
                "repetitions": 1, "foreign_buffer_exports": [{"function": "f0", "max_buffer_bytes": 1048576}],
                "cases": []}
    records = []
    for index, (label, source, cap, workspace) in enumerate(cases()):
        output = bytes([0xA5]) * cap
        code, expected_output = oracle(source, output, workspace)
        buffers = [{"argument": i, "kind": kind, "byte_length": len(raw), "sha256": digest(raw)}
                   for i, kind, raw in ((0, "readbuf", source), (1, "mutbuf", expected_output),
                                        (2, "mutbuf", workspace))]
        workload["cases"].append({"function": "f0", "arguments": [{"bytes_hex": source.hex()},
            {"bytes_hex": output.hex()}, {"bytes_hex": workspace.hex()}],
            "expected": {"status": "returned", "values": [code], "buffers": buffers}})
        records.append({"index": index, "label": label, "return_u32": code,
                        "source_sha256": digest(source), "expected_output_hex": expected_output.hex(),
                        "workspace_hex": workspace.hex(), "buffers": buffers})
    raw = (json.dumps(workload, sort_keys=True, separators=(",", ":")) + "\n").encode()
    (destination / "workload.json").write_bytes(raw)
    (destination / "expected.json").write_text(json.dumps({"schema": "hepta.cell.affine-independent-oracle.v1",
        "seed": SEED, "cases": records, "workload_sha256": digest(raw)}, indent=2) + "\n")
    return {"cases": len(records), "workload_bytes": len(raw), "workload_sha256": digest(raw),
            "return_counts": {str(code): sum(r["return_u32"] == code for r in records)
                              for code in (32, SHORT, INVALID)}}


def audit_projection_change():
    """Check a non-expansive integer truncation bound and exact row changes."""
    exhaustive = 0
    for scale in (1, 2, 3, 7, 16):
        for a in range(-3 * scale, 3 * scale + 1):
            for b in range(-3 * scale, 3 * scale + 1):
                assert abs(trunc(a, scale) - trunc(b, scale)) <= (abs(a - b) + scale - 1) // scale
                exhaustive += 1
    rng = random.Random(SEED + 1)
    count, admitted, guarded, max_drift, tight = 0, 0, 0, 0, 0
    trace = hashlib.sha256()
    for i in range(10000):
        n = (1, 2, 7, 31, 64, 128, 512)[i % 7]
        x = [rng.randint(-H + 8, H - 8) for _ in range(n)]
        w = [rng.randint(-Q // 256, Q // 256) for _ in range(n)]
        xp = [a + rng.randint(-8, 8) for a in x]
        wp = [a + rng.randint(-8, 8) for a in w]
        bias = rng.randint(-Q, Q)
        bp = bias + rng.randint(-8, 8)
        s = Q * bias + sum(a * b for a, b in zip(x, w))
        sp = Q * bp + sum(a * b for a, b in zip(xp, wp))
        bound = Q * abs(bp - bias) + sum(abs(b) * abs(ap - a) + abs(bp_ - b) * abs(ap)
                    for a, ap, b, bp_ in zip(x, xp, w, wp))
        integer_bound = (bound + Q - 1) // Q
        actual = abs(trunc(sp) - trunc(s))
        assert abs(sp - s) <= bound and actual <= integer_bound
        safe_range = abs(s) + bound < (H + 1) * Q
        if safe_range:
            assert abs(trunc(sp)) <= H
            guarded += 1
        if abs(trunc(s)) <= H and abs(trunc(sp)) <= H:
            admitted += 1
        tight += actual == integer_bound
        max_drift = max(max_drift, actual)
        trace.update(struct.pack("<QQQQ?", i, n, actual, integer_bound, safe_range))
        count += 1
    return {"schema": "hepta.cell.affine-projection-change.v1", "seed": SEED + 1,
        "exhaustive_small_scale_pairs": exhaustive, "q24_perturbation_pairs": count,
        "both_output_rows_admitted": admitted, "sufficient_range_guard_accepted": guarded,
        "maximum_actual_q24_integer_drift": max_drift, "tight_change_bounds": tight,
        "trace_sha256": trace.hexdigest(), "violations": 0, "native_calls": 0,
        "scope": "arbitrary-precision integer oracle; no HIA execution in this computation",
        "holdout_task_benefit_measured": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", type=Path)
    parser.add_argument("--audit-output", type=Path)
    args = parser.parse_args()
    if args.generate:
        print(json.dumps(generate(args.generate), sort_keys=True))
    else:
        result = audit_projection_change()
        target = args.audit_output or Path("projection_change_result.json")
        target.write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, sort_keys=True))

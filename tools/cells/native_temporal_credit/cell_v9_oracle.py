#!/usr/bin/env python3
"""Independent v9 integer oracle. Test/reference only, never a runtime provider.

Written from the wire and mathematical specifications without reading the HIA
generator. The Fraction implementation uses generic matrix operations.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import random
import struct
from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path

S = 65536
A = ((S // 2, S // 8), (-S // 8, S // 2))
MAX_ROWS = 128
OUTPUT_BYTES = 112
MODE_NAMES = {0: "frozen", 1: "vector", 2: "diagonal_trace", 3: "raw_error_broadcast", 4: "common_direction"}

class ProtocolError(ValueError):
    """Malformed input; the output buffer must remain unchanged."""

def tzdiv(a: int, b: int) -> int:
    if b <= 0:
        raise ValueError("positive denominator required")
    return a // b if a >= 0 else -((-a) // b)

def qmul(a: int, b: int) -> int:
    return tzdiv(a * b, S)

def clip(value: int) -> int:
    return min(S, max(-S, value))

@dataclass(frozen=True)
class Request:
    mode: int
    eta: int
    b0: int
    b1: int
    rows: tuple[tuple[int, int, int, int], ...]

def validate(r: Request) -> None:
    if any(type(v) is not int for v in (r.mode, r.eta, r.b0, r.b1)):
        raise ProtocolError("integer header required")
    if r.mode not in MODE_NAMES or not 0 <= r.eta <= S // 4:
        raise ProtocolError("mode or eta out of range")
    if abs(r.b0) > S or abs(r.b1) > S:
        raise ProtocolError("weight out of range")
    if not 1 <= len(r.rows) <= MAX_ROWS:
        raise ProtocolError("n outside [1,128]")
    for row in r.rows:
        if len(row) != 4 or any(type(v) is not int for v in row):
            raise ProtocolError("four integer row fields required")
        u0, u1, target, reset = row
        if abs(u0) > S or abs(u1) > S or abs(target) > 8 * S or reset not in (0, 1):
            raise ProtocolError("row value out of range")

def encode(r: Request) -> bytes:
    validate(r)
    words = [1, len(r.rows), r.mode, r.eta, r.b0, r.b1]
    words.extend(v for row in r.rows for v in row)
    return struct.pack("<" + "q" * len(words), *words)

def decode(data: bytes) -> Request:
    if len(data) < 48 or len(data) % 8:
        raise ProtocolError("incomplete or unaligned header")
    version, count, mode, eta, b0, b1 = struct.unpack_from("<6q", data)
    if version != 1 or not 1 <= count <= MAX_ROWS:
        raise ProtocolError("version or n invalid")
    if len(data) != 8 * (6 + 4 * count):
        raise ProtocolError("length does not exactly match n")
    rows = tuple(struct.unpack_from("<4q", data, 48 + 32 * k) for k in range(count))
    r = Request(mode, eta, b0, b1, rows)
    validate(r)
    return r

def evaluate(r: Request) -> tuple[int, ...]:
    validate(r)  # All rows are validated before any state or output change.
    x0 = x1 = e00 = e01 = e10 = e11 = 0
    g0 = g1 = errors = losses = 0
    trace_enabled = r.mode in (1, 2, 4)
    for u0, u1, target, reset in r.rows:
        if reset:
            x0 = x1 = e00 = e01 = e10 = e11 = 0
        nx0 = qmul(A[0][0], x0) + qmul(A[0][1], x1) + qmul(r.b0, u0)
        nx1 = qmul(A[1][0], x0) + qmul(A[1][1], x1) + qmul(r.b1, u1)
        if trace_enabled:
            if r.mode == 2:
                ne00 = qmul(A[0][0], e00) + u0
                ne01 = qmul(A[0][0], e01)
                ne10 = qmul(A[1][1], e10)
                ne11 = qmul(A[1][1], e11) + u1
            else:
                ne00 = qmul(A[0][0], e00) + qmul(A[0][1], e10) + u0
                ne01 = qmul(A[0][0], e01) + qmul(A[0][1], e11)
                ne10 = qmul(A[1][0], e00) + qmul(A[1][1], e10)
                ne11 = qmul(A[1][0], e01) + qmul(A[1][1], e11) + u1
            e00, e01, e10, e11 = ne00, ne01, ne10, ne11
        x0, x1 = nx0, nx1
        error = x0 - x1 - target
        errors += error
        losses += tzdiv(qmul(error, error), 2)
        if trace_enabled:
            g0 += qmul(error, e00 - e10)
            g1 += qmul(error, e01 - e11)
    count = len(r.rows)
    if r.mode == 0:
        g0 = g1 = 0
    elif r.mode == 3:
        g0 = g1 = tzdiv(errors, count)
    else:
        g0, g1 = tzdiv(g0, count), tzdiv(g1, count)
        if r.mode == 4:
            g0 = g1 = tzdiv(g0 + g1, 2)
    new0, new1 = clip(r.b0 - qmul(r.eta, g0)), clip(r.b1 - qmul(r.eta, g1))
    return (x0, x1, e00, e01, e10, e11, g0, g1, tzdiv(losses, count),
            r.b0, r.b1, new0, new1, count)

def run_into(data: bytes, output: bytearray) -> None:
    r = decode(data)
    if len(output) != OUTPUT_BYTES:
        raise ProtocolError("output length must be exactly 112 bytes")
    result = struct.pack("<14q", *evaluate(r))
    output[:OUTPUT_BYTES] = result

def fraction_reference(r: Request) -> dict:
    """Exact real relaxation, not a derivative of the quantized program."""
    validate(r)
    matrix = [[F(v, S) for v in row] for row in A]
    trace_matrix = [[matrix[i][j] if r.mode != 2 or i == j else F(0)
                     for j in range(2)] for i in range(2)]
    state = [F(0), F(0)]
    trace = [[F(0) for _ in range(2)] for _ in range(2)]
    weights = [F(r.b0, S), F(r.b1, S)]
    gradient = [F(0), F(0)]
    errors, features, states, traces = [], [], [], []
    for u0, u1, target, reset in r.rows:
        if reset:
            state = [F(0), F(0)]
            trace = [[F(0) for _ in range(2)] for _ in range(2)]
        inp = [F(u0, S), F(u1, S)]
        state = [sum(matrix[i][j] * state[j] for j in range(2)) + weights[i] * inp[i]
                 for i in range(2)]
        if r.mode in (1, 2, 4):
            trace = [[sum(trace_matrix[i][k] * trace[k][j] for k in range(2))
                      + (inp[i] if i == j else 0) for j in range(2)] for i in range(2)]
        feature = [trace[0][j] - trace[1][j] for j in range(2)]
        error = state[0] - state[1] - F(target, S)
        errors.append(error)
        features.append(feature)
        states.append(state)
        traces.append(trace)
        for j in range(2):
            gradient[j] += error * feature[j]
    count = len(r.rows)
    gradient = [v / count for v in gradient]
    if r.mode == 0:
        gradient = [F(0), F(0)]
    elif r.mode == 3:
        gradient = [sum(errors) / count] * 2
    elif r.mode == 4:
        gradient = [sum(gradient) / 2] * 2
    loss = sum(v * v for v in errors) / (2 * count)
    eta = F(r.eta, S)
    updated = [max(F(-1), min(F(1), weights[j] - eta * gradient[j])) for j in range(2)]
    return {"states": states, "traces": traces, "features": features, "errors": errors,
            "gradient": gradient, "loss": loss, "updated": updated}

def make_fixtures() -> dict:
    half = S // 2
    z, p, n = [0] * 8, [half] * 8, [-half] * 8
    alternating = [half, -half] * 4
    pulse0, pulse3 = [half] + [0] * 7, [0] * 3 + [half] + [0] * 4
    training = [(p, z), (n, z), (z, p), (z, n), (p, p), (p, n),
                (alternating, z), (z, alternating), (alternating, p),
                (p, alternating), (pulse0, pulse3), ([-v for v in pulse3], pulse0)]
    teacher = [F(3, 8), F(-1, 4)]
    matrix = [[F(v, S) for v in row] for row in A]

    def task(identifier, channels, seed=None):
        state = [F(0), F(0)]
        rows = []
        for index, (left, right) in enumerate(zip(*channels)):
            inp = [F(left, S), F(right, S)]
            state = [sum(matrix[i][j] * state[j] for j in range(2)) + teacher[i] * inp[i]
                     for i in range(2)]
            target = (state[0] - state[1]) * S
            rows.append([left, right, tzdiv(target.numerator, target.denominator), int(index == 0)])
        result = {"id": identifier, "rows": rows}
        if seed is not None:
            result["fixture_seed"] = seed
        return result

    heldout = []
    for index in range(12):
        seed = 0xC3110000 + index
        rng = random.Random(seed)
        channels = tuple([rng.choice((-half, 0, half)) for _ in range(8)] for _ in range(2))
        heldout.append(task(f"heldout_{index:02d}", channels, seed))
    return {
        "schema": "hepta_cell_v9_frozen_tasks_v1", "wire_version": 1,
        "scale": S, "A_q16": A, "c": [1, -1], "teacher_b_q16": [3 * S // 8, -S // 4],
        "target_generation": "Exact Fraction teacher, then one toward-zero Q16 output quantization; task data only.",
        "protocol": {"n_max": 128, "eta_q16": S // 4, "epochs": 64, "initial_b_q16": [0, 0]},
        "train": [task(f"train_{i:02d}", channels) for i, channels in enumerate(training)],
        "heldout": heldout,
    }

def flatten_tasks(tasks: list[dict]) -> tuple[tuple[int, int, int, int], ...]:
    return tuple(tuple(row) for task in tasks for row in task["rows"])

def experiment(fixtures: dict) -> dict:
    train, test = flatten_tasks(fixtures["train"]), flatten_tasks(fixtures["heldout"])
    eta, epochs = fixtures["protocol"]["eta_q16"], fixtures["protocol"]["epochs"]
    arms = {}
    for mode, name in MODE_NAMES.items():
        weights = fixtures["protocol"]["initial_b_q16"][:]
        initial = evaluate(Request(0, 0, *weights, test))
        history = []
        for epoch in range(epochs):
            result = evaluate(Request(mode, eta, *weights, train))
            weights = list(result[11:13])
            history.append({"epoch": epoch + 1, "loss_before_q16": result[8],
                            "gradient_q16": list(result[6:8]), "b_after_q16": weights[:]})
        final = evaluate(Request(0, 0, *weights, test))
        final_train = evaluate(Request(0, 0, *weights, train))
        exact = fraction_reference(Request(1, 0, *weights, test))
        arms[name] = {
            "mode": mode, "final_b_q16": weights, "initial_heldout_loss_q16": initial[8],
            "final_heldout_loss_q16": final[8], "final_train_loss_q16": final_train[8],
            "final_real_relaxation_heldout_loss": str(exact["loss"]), "history": history,
        }
    return {
        "kind": "independent_python_integer_oracle_prediction_not_native_execution",
        "distinct_tasks": len(fixtures["train"]) + len(fixtures["heldout"]),
        "per_arm_training_calls": epochs, "per_arm_training_rows": epochs * len(train),
        "per_arm_heldout_calls": 2, "per_arm_heldout_rows": 2 * len(test),
        "diagnostic_train_calls_after_freeze": 1,
        "budget_qualification": "Same rows, order, calls and update opportunities. Modes 0 and 3 skip traces; native instruction/time/energy costs are not equal.",
        "arms": arms,
    }

def json_write(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")

def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    generate = sub.add_parser("fixtures")
    generate.add_argument("--output", type=Path, required=True)
    expected = sub.add_parser("expected")
    expected.add_argument("--input", type=Path, required=True)
    expected.add_argument("--output", type=Path, required=True)
    run = sub.add_parser("experiment")
    run.add_argument("--fixtures", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "fixtures":
        json_write(args.output, make_fixtures())
        print(json.dumps({"file": str(args.output), "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}))
    elif args.command == "expected":
        output = struct.pack("<14q", *evaluate(decode(args.input.read_bytes())))
        args.output.write_bytes(output)
        print(json.dumps({"output_words": list(struct.unpack("<14q", output))}))
    else:
        fixtures = json.loads(args.fixtures.read_text(encoding="utf-8"))
        report = experiment(fixtures)
        report["fixture_sha256"] = hashlib.sha256(args.fixtures.read_bytes()).hexdigest()
        json_write(args.output, report)
        print(json.dumps({name: {k: value[k] for k in ("final_b_q16", "final_heldout_loss_q16", "final_train_loss_q16")}
                          for name, value in report["arms"].items()}, indent=2))

if __name__ == "__main__":
    main()

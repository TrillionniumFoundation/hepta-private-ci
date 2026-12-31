"""Run the frozen 130-call HIA qualification only after a native run freeze."""

import argparse
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

from .journal import DurableJournal, require
from .native import NativeJoint
from . import reference as ref


CALLS = 130


def fixtures():
    weighted = [ref.S * value // 45 for value in range(1, 10)]
    for index in range(ref.S - sum(weighted)):
        weighted[index] += 1
    probabilities = [(ref.S,) + (0,) * 8, (0,) * 8 + (ref.S,),
                     (ref.S // 2, ref.S // 2) + (0,) * 7, tuple(weighted)]
    kernels = [tuple(ref.S * int(i == j) for i in range(9) for j in range(9)),
               tuple(ref.S * int(j == (i + 1) % 9) for i in range(9) for j in range(9)),
               tuple(weighted * 9),
               tuple(ref.S // 2 * int(i == j) + ref.S // 4 * int(j == (i + 1) % 9)
                     + ref.S // 4 * int(j == (i - 1) % 9) for i in range(9) for j in range(9))]
    payoffs = [(0,) * 9, (ref.S,) * 9, tuple(j * ref.S // 8 for j in range(9)),
               tuple(ref.S * int(j == 4) for j in range(9))]
    return probabilities, kernels, payoffs


def frozen_cases():
    probabilities, kernels, payoffs = fixtures()
    for i, p in enumerate(probabilities):
        for j, kernel in enumerate(kernels):
            initial = ref.encode_step(p, kernel)
            yield "step-" + str(i) + "-" + str(j), "joint9_step", initial, 0, 872, 0, ref.expected_step_bytes(initial, p, kernel)
        for j, payoff in enumerate(payoffs):
            initial = ref.encode_dot(p, payoff)
            yield "dot-" + str(i) + "-" + str(j), "joint9_dot", initial, 0, 152, 0, ref.expected_dot_bytes(initial, p, payoff)
    for offset in (1, 3, 7, 8):
        for name in ("joint9_step", "joint9_dot"):
            payload = ref.encode_step(probabilities[3], kernels[3]) if name == "joint9_step" else ref.encode_dot(probabilities[3], payoffs[2])
            initial = bytearray([0x39] * offset) + payload + bytearray([0xc7] * 17)
            expected = (ref.expected_step_bytes(initial, probabilities[3], kernels[3], offset)
                        if name == "joint9_step" else ref.expected_dot_bytes(initial, probabilities[3], payoffs[2], offset))
            yield name + "-offset-" + str(offset), name, initial, offset, len(payload), 0, expected

    base = ref.encode_step(probabilities[0], kernels[0])
    for length in (0, 1, 719, 871, 873, 1024):
        initial = base + bytearray([0xa5] * max(0, length - len(base)))
        yield "step-extent-" + str(length), "joint9_step", initial, 0, length, 2, bytes(initial)
    mutations = [([(8 * i, ref.S + 1 if i == 0 else (1 << 64) - 1)], 3, "p-range-" + str(i)) for i in (0, 8)]
    mutations += [([(0, 0)], 4, "p-mass-zero"), ([(0, ref.S - 1)], 4, "p-mass-low")]
    mutations += [([(72 + 8 * i, ref.S + 1 if i == 0 else (1 << 64) - 1)], 5, "k-range-" + str(i)) for i in (0, 80)]
    mutations += [([(72 + 8 * (i * 9 + i), ref.S - 1)], 6, "k-row-" + str(i)) for i in (0, 4, 8)]
    mutations += [([(0, ref.S + 1), (72, ref.S + 1)], 3, "p-before-k-range")]
    for changes, code, label in mutations:
        initial = bytearray(base)
        for offset, value in changes:
            struct.pack_into("<Q", initial, offset, value)
        yield label, "joint9_step", initial, 0, 872, code, bytes(initial)

    base = ref.encode_dot(probabilities[0], payoffs[0])
    for length in (0, 151, 153):
        initial = base + bytearray([0xa5] * max(0, length - len(base)))
        yield "dot-extent-" + str(length), "joint9_dot", initial, 0, length, 2, bytes(initial)
    mutations = [([(0, (1 << 64) - 1)], 3, "dot-p-range"), ([(0, 0)], 4, "dot-p-mass")]
    mutations += [([(72 + 8 * i, ref.S + 1 if i == 0 else (1 << 64) - 1)], 5, "y-range-" + str(i)) for i in (0, 8)]
    mutations += [([(0, 0), (72, ref.S + 1)], 4, "p-mass-before-y-range")]
    for changes, code, label in mutations:
        initial = bytearray(base)
        for offset, value in changes:
            struct.pack_into("<Q", initial, offset, value)
        yield label, "joint9_dot", initial, 0, 152, code, bytes(initial)
    for name in ("joint9_step", "joint9_dot"):
        initial = bytearray([0x6e] * 1025)
        yield name + "-abi-extent", name, initial, 0, 1025, 1 << 32, bytes(initial)


def run(native):
    checks = []
    for label, name, allocation, offset, length, raw_return, expected in frozen_cases():
        record = native.call_bytes(name, allocation, offset, length, label)
        require(record["raw_return_word"] == str(raw_return), "full 64-bit return differs: " + label)
        require(record["after"] == expected, "full allocated buffer differs: " + label)
        checks.append({"label": label, "call_index": record["index"], "passed": True})
    require(len(checks) == 66, "frozen static-case count differs")
    probabilities, kernels, unused_payoffs = fixtures()
    sequences = []
    for k, kernel in enumerate(kernels):
        current = probabilities[3]
        exact = tuple(Fraction(value, ref.S) for value in current)
        rows = tuple(kernel[i * 9:(i + 1) * 9] for i in range(9))
        errors = []
        for n in range(1, 17):
            oracle = ref.step(current, kernel)
            answer = native.step(current, rows, "sequence-" + str(k) + "-" + str(n))
            require(answer == {"numerators": oracle["numerators"], "rounded": oracle["probability"],
                               "remainder": oracle["residual"]}, "native recurrence differs")
            current = answer["rounded"]
            require(sum(current) == ref.S and all(0 <= value <= ref.S for value in current), "probability invariant differs")
            require(all(q == 0 for q, numerator in zip(current, answer["numerators"]) if numerator == 0),
                    "rounding introduced unsupported mass")
            require(oracle["l1_error"] <= oracle["l1_bound"] <= Fraction(40, 9 * ref.S), "one-step bound failed")
            exact = tuple(sum((exact[i] * Fraction(kernel[i * 9 + j], ref.S) for i in range(9)), Fraction(0))
                          for j in range(9))
            error = sum((abs(Fraction(current[j], ref.S) - exact[j]) for j in range(9)), Fraction(0))
            require(error <= Fraction(n * 40, 9 * ref.S), "accumulated rounding bound failed")
            errors.append({"n": n, "l1": str(error), "bound": str(Fraction(n * 40, 9 * ref.S)),
                           "one_step_l1": str(oracle["l1_error"]), "residual": answer["remainder"]})
        sequences.append({"kernel": k, "steps": errors})
    require(native.counts["call_attempts"] == native.counts["call_completed"] == CALLS,
            "frozen native call count differs")
    return {"status": "qualified_on_frozen_cases", "checks": checks, "sequences": sequences,
            "native_counts": native.counts, "native_identity": native.identity,
            "independent_reference_ledger": {
                "case_generator_step_evaluations": 20, "case_generator_dot_evaluations": 20,
                "recurrence_outer_step_evaluations": 64, "fraction_matrix_propagations": 64,
                "wrapper_step_evaluations": native.counts["reference_step_completed"],
                "wrapper_dot_evaluations": native.counts["reference_dot_completed"],
                "basis": "fixed loop counts plus observed wrapper counts; included in total wall time"},
            "timing_scope": "all 130 synchronous ctypes/native calls; excludes reference, journaling, loading",
            "native_call_with_ctypes_ns_total": sum(native.native_ns),
            "not_claimed": ["universal compiler refinement", "F64 special functions", "GPU native execution",
                            "neural training superiority", "installed runtime adoption"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    require(sys.flags.optimize == 0, "qualification requires non-optimized Python")
    args.output.mkdir(parents=True, exist_ok=False)
    journal = DurableJournal(args.output / "calls.jsonl", {"run_freeze_sha256": args.freeze_sha256}, CALLS)
    native = None
    started = time.perf_counter_ns()
    try:
        native = NativeJoint(args.root, journal, args.freeze_sha256)
        result = run(native)
        result["wall_ns_including_reference_and_journaling"] = time.perf_counter_ns() - started
        result["journal"] = journal.seal("complete", {"native_calls": CALLS})
    except BaseException as exc:
        failure = {"status": "failed", "error_type": type(exc).__name__, "message": str(exc),
                   "native_counts": native.counts if native is not None else None}
        try:
            failure["journal"] = journal.seal("failed", failure)
        except BaseException:
            journal.close_incomplete()
            failure["journal_status"] = "incomplete_or_retention_failed; inspect all existing bytes"
        with (args.output / "FAILURE.json").open("x") as output:
            json.dump(failure, output, indent=2, sort_keys=True)
        raise
    finally:
        if native is not None:
            native.close()
    raw = journal.path.read_bytes()
    compressed = gzip.compress(raw, mtime=0)
    require(gzip.decompress(compressed) == raw, "compressed complete journal differs")
    with (args.output / "calls.jsonl.gz").open("xb") as output:
        output.write(compressed)
    result["complete_journal_gzip"] = {"bytes": len(compressed), "sha256": hashlib.sha256(compressed).hexdigest()}
    with (args.output / "RESULT.json").open("x") as output:
        json.dump(result, output, indent=2, sort_keys=True)
        output.write("\n")
    print(json.dumps({"status": result["status"], "native_calls": CALLS,
                      "journal_sha256": result["journal"]["sha256"]}, sort_keys=True))


if __name__ == "__main__":
    main()

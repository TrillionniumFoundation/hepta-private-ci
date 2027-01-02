"""Read original R1 native bytes; verify a new admission rule without new calls."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import time

import q61_reply_admission as admission

LEDGER_SHA256 = "2adb0d33aaf031494a2dbde95b9bc617ff737ca902ab26889a1dfb48d6f26822"
LEDGER_BYTES = 948456
ORIGINAL_EXECUTION = "cell-rsi-d053-hia-temporal-r1-rog-001"
COUNTS = Counter()


def check(condition, label):
    if not condition:
        raise AssertionError(label)
    COUNTS[label] += 1


def sha(data):
    return hashlib.sha256(data).hexdigest()


def truncate(numerator, denominator):
    value = abs(numerator) // denominator
    return -value if numerator < 0 else value


def request(tau, dt, old, drive, prediction=0, previous=1):
    return struct.pack("<4Q", 2, previous, tau, dt) + old.to_bytes(
        16, "little", signed=True) + struct.pack("<2q", drive, prediction)


def with_state(source, state):
    previous, _, _, _, _, prediction = admission.decode_request(source)
    projection = truncate(state, admission.F)
    return source + state.to_bytes(16, "little", signed=True) + struct.pack(
        "<q3Q", projection, abs(projection - prediction), int(projection > 0),
        102 if previous else 0)


def expect_rejected(source, reply, written, label):
    try:
        admission.admit_reply(source, reply, written)
    except admission.Rejected:
        COUNTS[label] += 1
    else:
        raise AssertionError(label)


def finite_domain_checks():
    for tau in range(1, 5):
        for dt in range(1, 7):
            for old in range(-5, 6):
                for drive in (-1, 0, 1):
                    exact = truncate(tau * old + dt * drive * admission.F, tau + dt)
                    for candidate in (exact - 1, exact, exact + 1):
                        check(admission.admits_transition(tau, dt, old, drive, candidate)
                              == (candidate == exact), "finite_direct_numerator_oracle")
    # Covers strict zero endpoints and values on both sides of zero.
    for old in (-2, -1, 0, 1, 2):
        exact = truncate(old, 2)
        check(admission.admits_transition(1, 1, old, 0, 0) == (exact == 0),
              "zero_residual_endpoints")
    for drive in (-1, 1):
        target = drive * admission.F
        exact = truncate(2 * target, 3)
        wrong = target + truncate(-target, 3)
        check(wrong != exact, "whole_value_correction_is_observable")
        check(not admission.admits_transition(1, 2, 0, drive, wrong),
              "separate_quotient_truncation_rejected")
    for old in (-admission.LIMIT, admission.LIMIT):
        for drive in (-admission.H, admission.H):
            for dt in (1, admission.U64_MAX):
                exact = truncate(admission.MAX_TAU * old + dt * drive * admission.F,
                                 admission.MAX_TAU + dt)
                check(admission.admits_transition(admission.MAX_TAU, dt, old, drive, exact),
                      "extreme_direct_numerator_oracle")
    # A native result at a valid state boundary can make a*delta overflow i128
    # when it is the wrong candidate. Correct replies never need this overflow.
    check(not admission.admits_transition(admission.MAX_TAU, admission.U64_MAX,
          -admission.LIMIT, -admission.H, admission.LIMIT),
          "invalid_candidate_checked_product_overflow_rejected")
    base = [1, 1, 0, 0, 0]
    for position in range(5):
        for value in (True, False, float(base[position])):
            changed = base.copy()
            changed[position] = value
            check(not admission.admits_transition(*changed), "exact_numeric_types_required")


def read_native_ledger(raw):
    offset = 0
    originals = []
    while offset < len(raw):
        check(offset + 32 <= len(raw), "complete_ledger_header")
        source_size, output_size, written, elapsed, cpu = struct.unpack_from("<IIQQQ", raw, offset)
        offset += 32
        check(source_size <= 65 and output_size <= 135 and
              offset + source_size + output_size <= len(raw), "bounded_ledger_record")
        source = raw[offset:offset + source_size]
        offset += source_size
        output = raw[offset:offset + output_size]
        offset += output_size
        originals.append((source, output, written, elapsed, cpu))
    check(offset == len(raw), "exact_ledger_exhaustion")
    return originals


def native_reply_checks(originals):
    positives = negatives = 0
    for source, output, written, _, _ in originals:
        if written != 112:
            negatives += 1
            check(all(value == 0xA5 for value in output), "original_rejection_payload_unchanged")
            expect_rejected(source, output[:112], written, "original_native_rejection_not_admitted")
            continue
        positives += 1
        reply = output[:112]
        got = admission.admit_reply(source, reply, written)
        previous, tau, dt, old, drive, _ = admission.decode_request(source)
        exact = drive * admission.F if not previous else truncate(
            tau * old + dt * drive * admission.F, tau + dt)
        check(got["state_q61"] == exact, "original_success_admitted_and_direct_oracle_matches")
        check(all(value == 0xA5 for value in output[112:]), "original_reply_suffix_preserved")
        for changed in (exact - 1, exact + 1, -admission.LIMIT, admission.LIMIT):
            if changed == exact:
                continue
            expect_rejected(source, with_state(source, changed), 112,
                            "wrong_state_with_consistent_readouts_rejected")
        for offset in range(0, 64, 8):
            changed = bytearray(reply)
            changed[offset] ^= 1
            expect_rejected(source, bytes(changed), 112, "request_echo_word_corruption_rejected")
        for offset in (80, 88, 96, 104):
            changed = bytearray(reply)
            changed[offset] ^= 1
            expect_rejected(source, bytes(changed), 112, "readout_word_corruption_rejected")
        for changed, written_size in ((reply[:-1], 112), (reply + b"\0", 112),
                                      (reply, 111), (reply, 113)):
            expect_rejected(source, changed, written_size, "reply_shape_rejected")
    check(positives == 4089 and negatives == 19 and len(originals) == 4108,
          "frozen_native_counts")
    return positives, negatives


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    start = time.perf_counter_ns()
    raw = args.ledger.read_bytes()
    check(len(raw) == LEDGER_BYTES and sha(raw) == LEDGER_SHA256, "frozen_original_ledger")
    originals = read_native_ledger(raw)
    finite_domain_checks()
    positives, negatives = native_reply_checks(originals)
    check(sha(args.ledger.read_bytes()) == LEDGER_SHA256, "original_ledger_unchanged")
    root = Path(__file__).resolve().parent
    result = {
        "schema": "hepta.research.temporal-q61-admission-readback.v1",
        "execution_id": "cell-rsi-d053-q61-admission-readback-r1-rog-001",
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "original_native_execution_id": ORIGINAL_EXECUTION,
        "original_ledger": {"sha256": LEDGER_SHA256, "bytes": len(raw)},
        "new_native_calls": 0,
        "new_model_calls": 0,
        "new_independent_histories": 0,
        "original_successful_replies_admitted": positives,
        "original_rejected_calls_not_admitted": negatives,
        "original_ffi_wall_ns_read_from_ledger": sum(row[3] for row in originals),
        "original_process_cpu_ns_read_from_ledger": sum(row[4] for row in originals),
        "checks": dict(sorted(COUNTS.items())),
        "check_total": sum(COUNTS.values()),
        "readback_verification_wall_ns": time.perf_counter_ns() - start,
        "i128_checked_arithmetic_emulated_in_python": True,
        "rust_compiled_or_executed_by_this_script": False,
        "owner_cost_receipt": None,
        "ndu_priced_cost": None,
        "source_pins": {name: {"bytes": (root / name).stat().st_size,
                                "sha256": sha((root / name).read_bytes())}
                        for name in ("q61_reply_admission.py", "temporal_q61_admission.rs",
                                     "verify_saved_native.py")},
    }
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"output": str(args.output), "sha256": sha(args.output.read_bytes()),
                      "checks": result["check_total"], "new_native_calls": 0}))


if __name__ == "__main__":
    main()

"""Audit exact counts and read-only original T64 history reprojection.

No HIA, external model, provider or business owner is called. Complete integer
states and exact fractions are retained for every long deterministic branch.
"""
import argparse
import hashlib
import json
from fractions import Fraction
from itertools import product
from math import fsum
from pathlib import Path
import struct
import time

from exact_count_history import advance, integral, replay, serialized_state, summary
from reprojection_oracle import (expansion_integral, explicit_counts, independent_likelihood,
                                 evaluate_counts, fixed_parameter_filter)

FRAME_SHA = "3923d900f7626364c021d68177c63d68b6a275f02a42be6e9869ab01cc5bf273"
MODEL_SHA = "49527fd80942777109b922a5168c85e4375a3e8a1cf5a543ea0aaece2c643525"
FLOAT_TOLERANCE = Fraction(1, 50_000_000_000)  # 2e-11, this fixed frame only.


def rational(value):
    return [str(value.numerator), str(value.denominator)]


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("retain the original execution result")
    started = time.monotonic()
    checks = []
    counts = dict(short_histories=0, explicit_hidden_paths=0, integral_comparisons=0, parameter_comparisons=0)

    def check(name, condition, **evidence):
        if not condition:
            raise AssertionError((name, evidence))
        checks.append(dict(name=name, passed=True, **evidence))

    for degree in range(9):
        for successes in range(degree + 1):
            for upper in (False, True):
                assert integral(successes, degree - successes, upper) == expansion_integral(successes, degree - successes, upper)
                counts["integral_comparisons"] += 1
    check("positive-binomial and independent polynomial integrals agree", counts["integral_comparisons"] == 90)
    parameters = ((Fraction(3, 5), Fraction(1, 10)), (Fraction(4, 5), Fraction(1, 4)),
                  (Fraction(1), Fraction(0)), (Fraction(1, 2), Fraction(1, 2)))
    for length in range(8):
        for history in product((-1, 1), repeat=length):
            state = replay(history)
            expected, npaths = explicit_counts(history)
            assert state.rows == expected
            exact = summary(state)
            assert exact["evidence"] == independent_likelihood(history)
            counts["short_histories"] += 1
            counts["explicit_hidden_paths"] += npaths
            if length < 7:
                minus = independent_likelihood(history + (-1,))
                plus = independent_likelihood(history + (1,))
                assert minus + plus == exact["evidence"]
                assert plus / exact["evidence"] == exact["forecast_plus"]
            if length <= 5:
                for p, h in parameters:
                    assert evaluate_counts(state, p, h) == fixed_parameter_filter(history, p, h)
                    counts["parameter_comparisons"] += 1
    check("all length-zero-through-seven histories match explicit hidden paths", counts["short_histories"] == 255, counts=dict(counts))
    check("full-law likelihood and next-observation normalization", True, histories=255, completion_pairs=127)
    check("independent fixed-parameter filtering including boundaries", counts["parameter_comparisons"] == 252)

    frame = (args.fixtures / "native_t64.bin").read_bytes()
    model = (args.fixtures / "model.bin").read_bytes()
    check("full original T64 frame and model identities", identity(frame)["sha256"] == FRAME_SHA
          and identity(model)["sha256"] == MODEL_SHA and len(frame) == 17584 and len(model) == 1712,
          frame=identity(frame), model=identity(model))
    word = lambda data, at: struct.unpack_from("<Q", data, at)[0]
    check("original cursor64 generation7 sequence64 and model binding", frame[:8] == b"GPSTATR0"
          and [word(frame, i) for i in (8, 16, 24, 72, 80, 120, 152)] == [1, 64, 64, 7, 64, 1, 0]
          and frame[32:64] == model[32:64])
    history_bits = word(frame, 64)
    history = tuple(1 if history_bits & (1 << index) else -1 for index in range(64))
    migrated = replay(history)
    checkpoint, exact = serialized_state(migrated), summary(migrated)
    check("reprojection retains every original observation and cursor", migrated.cursor == 64
          and migrated.history == history and history_bits == 0, original_history_u64=str(history_bits))
    check("retained posterior content differs strictly from a new seed", exact["p"] > Fraction(3, 4)
          and exact["h"] < Fraction(1, 4) and exact["evidence"] < 1)

    p_nodes, h_nodes = struct.unpack_from("<33d", model, 128), struct.unpack_from("<33d", model, 656)
    masses = struct.unpack_from("<2178d", frame, 160)
    values = {key: [] for key in ("sign", "p", "h", "p_sign", "h_sign", "ph_sign")}
    for sign_index, sign in enumerate((-1, 1)):
        for pi, p in enumerate(p_nodes):
            for hi, h in enumerate(h_nodes):
                mass = masses[sign_index * 1089 + pi * 33 + hi]
                for key, value in (("sign", sign), ("p", p), ("h", h),
                                   ("p_sign", p * sign), ("h_sign", h * sign), ("ph_sign", p * h * sign)):
                    values[key].append(mass * value)
    comparisons = []
    for key, entries in values.items():
        actual = fsum(entries)
        difference = abs(Fraction.from_float(actual) - exact[key])
        comparisons.append(dict(key=key, stored_frame_moment_hex=actual.hex(),
                                exact_moment=rational(exact[key]), absolute_difference=rational(difference)))
        assert difference <= FLOAT_TOLERANCE
    check("six retained-frame moments match within frozen finite tolerance", True,
          tolerance=rational(FLOAT_TOLERANCE), comparisons=comparisons)
    short_branches = []
    for suffix in product((-1, 1), repeat=2):
        branch = advance(advance(migrated, suffix[0]), suffix[1])
        assert branch == replay(history + suffix)
        short_branches.append(dict(suffix=list(suffix), state=serialized_state(branch),
                                   summary={k: rational(v) for k, v in summary(branch).items()}))
    check("all four T66 branches equal fresh complete-history replay", True, branches=4)
    long_branches = []
    for label, suffix in (("negative_continuation", (-1,) * 64),
                          ("alternating_after_prefix", tuple(1 if i % 2 == 0 else -1 for i in range(64)))):
        branch, visited = migrated, 0
        for observation in suffix:
            visited += len(branch.rows)
            branch = advance(branch, observation)
        assert branch == replay(history + suffix)
        before = serialized_state(branch)
        try:
            advance(branch, 1)
        except ValueError as error:
            assert str(error) == "explicit history horizon exhausted"
        else:
            raise AssertionError("T129 accepted")
        assert before == serialized_state(branch)
        long_branches.append(dict(label=label, source_rows_visited=visited,
                                  maximum_coefficient_bits=max(n.bit_length() for _, _, _, n in branch.rows),
                                  state=before, summary={k: rational(v) for k, v in summary(branch).items()}))
    check("both T128 continuations retain exact replay and reject T129 unchanged", True, branches=2)
    check("original bytes and immutable T64 reference remain unchanged", frame == (args.fixtures / "native_t64.bin").read_bytes()
          and model == (args.fixtures / "model.bin").read_bytes() and checkpoint == serialized_state(migrated))
    check("capacity is explicit rather than an unbounded-runtime claim", all(len(row["state"]["rows"]) <= 2 * 128 * 129 for row in long_branches))
    result = dict(schema="hepta.history-reprojection.exact-reference.r0", status="passed", checks=checks,
                  counts=counts, source_frame=identity(frame), source_model=identity(model), reprojected_T64=checkpoint,
                  T64_exact_summary={k: rational(v) for k, v in exact.items()}, T66_branches=short_branches,
                  T128_branches=long_branches, observed_reference_wall_seconds=time.monotonic() - started,
                  source_sha256={name: identity(Path(__file__).with_name(name).read_bytes())["sha256"]
                                 for name in ("exact_count_history.py", "reprojection_oracle.py", "verify_reprojection.py")},
                  scope=dict(random_samples=0, scientific_model_runs=0, native_calls=0, vm_calls=0,
                             owner_commits=0, training_steps=0, independent_short_path_checks=True,
                             production_migration_qualified=False))
    with args.output.open("x") as output:
        json.dump(result, output, ensure_ascii=False, sort_keys=True, indent=2)
        output.write("\n")
    print(json.dumps(dict(status=result["status"], checks=len(checks), counts=counts,
                         result=identity(args.output.read_bytes()), wall_seconds=result["observed_reference_wall_seconds"])))


if __name__ == "__main__":
    main()

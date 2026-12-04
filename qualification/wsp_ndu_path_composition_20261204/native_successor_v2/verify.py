"""Independent exact readback of original Rust NDU path receipts.

No imports from the Rust implementation or prior synthetic qualifier. Q32
rounding is computed with rational floor and an explicit parity check. Both
native traces and evidence digests must agree, before external mixing.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

Q = 1 << 32


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(label):
    return hashlib.sha256(("hepta.wsp.ndu-path-qualification.v1/" + label).encode()).digest()


def nearest(value):
    below = value.numerator // value.denominator
    residual = value - below
    if residual > F(1, 2) or (residual == F(1, 2) and below % 2 != 0):
        return below + 1
    return below


def clip(value, lower, upper):
    return min(upper, max(lower, value))


def check_path(fixture, native):
    name = fixture["id"]
    assert native["id"] == name
    events = fixture["events"]
    assert 1 <= len(events) <= 512 and native["event_count"] == len(events)
    lower, upper, terminal = (fixture[x] for x in ["lower_raw", "upper_raw", "terminal_raw"])
    assert lower < upper and lower <= terminal <= upper
    raw_values = [0] * len(events) + [terminal]
    ideal_values = [F(0)] * len(events) + [F(terminal, Q)]
    errors = [F(0)] * (len(events) + 1)
    projections = 0
    for index in reversed(range(len(events))):
        instant, discount = events[index]
        assert lower <= instant <= upper and 0 <= discount <= Q
        unprojected = instant + nearest(F(discount * raw_values[index + 1], Q))
        raw_values[index] = clip(unprojected, lower, upper)
        projections += int(raw_values[index] != unprojected)
        ideal_values[index] = clip(F(instant, Q) + F(discount, Q) * ideal_values[index + 1], F(lower, Q), F(upper, Q))
        errors[index] = F(discount, Q) * errors[index + 1] + F(1, 2 * Q)
        assert abs(F(raw_values[index], Q) - ideal_values[index]) <= errors[index]
    assert native["values_raw"] == raw_values
    assert native["projection_count"] == projections
    assert native["authority_deny_all"] is True and native["authority_grants_any"] is False
    context = [digest("synthetic-objective"), digest("episode/" + name),
               digest("represented-q32-coefficients"), digest("synthetic-unitless"),
               digest(f"terminal/{name}/{terminal}")]
    encoded = bytearray(b"hepta.ndu.recursive-utility.scalar.q32.v1")
    encoded.extend(b"".join(context))
    for value in [terminal, lower, upper]:
        encoded.extend(struct.pack(">q", value))
    encoded.extend(struct.pack(">Q", len(events)))
    for index, (instant, discount) in enumerate(events):
        encoded.extend(struct.pack(">Q", index + 1))
        encoded.extend(digest(f"event/{name}/{index}"))
        encoded.extend(digest("synthetic-preference"))
        encoded.extend(struct.pack(">q", instant)); encoded.extend(struct.pack(">q", discount))
    for value in raw_values:
        encoded.extend(struct.pack(">q", value))
    encoded.extend(struct.pack(">I", projections))
    assert sha(encoded) == native["evidence_digest"]
    return {"id": name, "words_compared": len(raw_values), "root_raw": raw_values[0],
            "projection_count": projections, "receipt_digest_verified": True,
            "actual_root_error": str(abs(F(raw_values[0], Q) - ideal_values[0])),
            "discount_error_bound": str(errors[0]), "horizon_error_bound": str(F(len(events), 2 * Q)),
            "all_intermediate_error_bounds_verified": True,
            "raw_trace_sha256": sha(b"".join(struct.pack("<q", value) for value in raw_values))}


def main():
    start, cpu = time.perf_counter(), time.process_time()
    root = Path(sys.argv[1]).resolve()
    plan_raw = (root / "PLAN.json").read_bytes()
    assert sha(plan_raw) == sys.argv[2]
    plan = json.loads(plan_raw)
    for name, pin in plan["qualification_sources"].items():
        raw = (root / name).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
    fixtures_raw = (root / "fixtures.json").read_bytes()
    fixtures = json.loads(fixtures_raw)
    native_raw = (root / "NATIVE_RESULT.json").read_bytes()
    native = json.loads(native_raw)
    execution = json.loads((root / "NATIVE_EXECUTION.json").read_bytes())
    assert execution["passed"] is True and execution["native_exit_code"] == 0
    assert execution["plan_sha256"] == sha(plan_raw)
    assert execution["native_result_sha256"] == sha(native_raw)
    assert execution["source_manifest_sha256"] == sha((root / "SOURCE_MANIFEST.json").read_bytes())
    assert execution["all_sources_unchanged_before_and_after"] is True
    assert native["fixture_bytes_sha256"] == sha(fixtures_raw)
    assert native["native_entry_point"] == "codex_hepta_ndu::evaluate_recursive_utility"
    assert native["fixture_count"] == len(fixtures) == len(native["results"]) == 10
    assert native["distribution_supported_by_native_interface"] is False
    assert native["synthetic_outcome_references_authenticated"] is False
    records = [check_path(a, b) for a, b in zip(fixtures, native["results"])]
    by_id = {row["id"]: row for row in records}
    assert len(by_id) == len(records)
    for name, expected in {"positive_half_tie": 2, "negative_half_tie": -2,
                           "positive_even_half_tie": 0, "negative_even_half_tie": 0}.items():
        assert by_id[name]["root_raw"] == expected
        assert F(by_id[name]["actual_root_error"]) == F(1, 2 * Q)
    neg, pos, quarter = [F(by_id[name]["root_raw"], Q) for name in
                         ["distribution_negative", "distribution_positive", "distribution_quarter"]]
    symmetric_mean = (neg + pos) / 2
    clipped_mean = clip(F(1, 2), F(-1), F(1))
    action_a = neg / 4 + pos * F(3, 4)
    action_b = quarter
    assert (symmetric_mean, clipped_mean, action_a, action_b) == (F(1, 4), F(1, 2), F(5, 8), F(3, 4))
    assert by_id["distribution_positive"]["projection_count"] == 1
    ordered = F(by_id["intermediate_clip_is_observable"]["root_raw"], Q)
    final_only = clip(-F(1, 2) + F(1, 2) + 1, F(-1), F(1))
    assert ordered == F(1, 2) < final_only == 1
    assert by_id["intermediate_clip_is_observable"]["projection_count"] == 1
    result = {"schema": "hepta.ndu-native-path-independent-readback.v1", "passed": True,
              "plan_sha256": sha(plan_raw), "verifier_sha256": sha(Path(__file__).read_bytes()),
              "native_result_sha256": sha(native_raw), "path_count": len(records),
              "native_q32_words_compared": sum(row["words_compared"] for row in records),
              "word_mismatches": 0, "evidence_digest_mismatches": 0, "paths": records,
              "external_exact_mixture": {"E_clip": str(symmetric_mean), "clip_E": str(clipped_mean),
                                         "higher_child_mean_action_root": str(action_a),
                                         "lower_child_mean_action_root": str(action_b),
                                         "native_has_distribution_interface": False},
              "ordered_clip": str(ordered), "incorrect_final_only_clip": str(final_only),
              "native_path_receipt_authority": "DENY_ALL", "parameter_changes": 0,
              "actual_model_or_market_data": False, "old_q_candidate_requalified": False,
              "scope": "original native path implementation at pinned source/compiler; exact synthetic external mixtures, no native stochastic solver or production admission",
              "wall_seconds": time.perf_counter() - start, "cpu_seconds": time.process_time() - cpu,
              "python": sys.version}
    raw = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with (root / "INDEPENDENT_AUDIT.json").open("xb") as stream:
        stream.write(raw)
    print(json.dumps({k: result[k] for k in ["passed", "path_count", "native_q32_words_compared", "word_mismatches", "wall_seconds"]}))
    print(json.dumps({"audit_sha256": sha(raw)}))


if __name__ == "__main__":
    main()

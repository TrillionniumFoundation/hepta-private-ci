"""Freeze finite inputs only; never imports candidate/reference or runs a filter."""
import hashlib
import json
from pathlib import Path
Q, M, MAX = 65536, 1073741824, 4294967295
D = (Q - 1) * Q * M
ROOT = Path(__file__).resolve().parent
def encode(fields):
    return b"MIQ1" + b"".join(x.to_bytes(4, "little") for x in fields)
def write(name, raw):
    path = ROOT / name
    if path.exists():
        raise FileExistsError(path)
    path.write_bytes(raw)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
def main():
    ps = [1, 8192, 16384, 32768, 49152, 57344, 65535]
    hs = [0, 1, 4096, 32768, 61440, 65536]
    grid = [{"id": len(hs) * i + j, "kind": "all_binary_prefixes", "p": p, "h": h}
            for i, p in enumerate(ps) for j, h in enumerate(hs)]
    diagnostics = [
        (49152, 0, [1] * 32 + [-1] * 33, "plus32_minus33"),
        (49152, 0, [-1] * 32 + [1] * 33, "minus32_plus33"),
        (49152, 4096, ([1] * 32 + [-1] * 32) * 2, "two_blocks32"),
        (49152, 4096, [1, -1] * 64, "alternating128"),
        (65535, 1, [1] * 64 + [-1] * 64, "extreme_plus64_minus64"),
        (49152, 61440, [1, -1] * 64, "anti_persistent_alternating128")]
    diagnostic = [{"id": 42 + i, "kind": "fixed_trajectory", "p": p, "h": h,
                   "observations": observations, "name": name}
                  for i, (p, h, observations, name) in enumerate(diagnostics)]
    ratios = [(0, 1), (1, 1), (0, D), (D, D), (1, D), (D - 1, D),
              (1, 2), (1, 3), (2, 3), (M - 1, M), (M, M + 1), (D // 2 + 1, D)]
    negative = []
    def add(name, op, args, message, exception="ValueError", **extra):
        negative.append({"id": name, "operation": op, "arguments": args,
                         "expected": {"type": exception, "message": message}, **extra})
    ratio_message = "bounded nonnegative ratio required"
    for name, args in [
            ("R_NEG_A", [-1, 1]), ("R_A_GT_D", [2, 1]), ("R_ZERO_D", [0, 0]),
            ("R_NEG_D", [0, -1]), ("R_D_CAP", [0, D + 1]),
            ("R_BOOL_A", [True, 2]), ("R_BOOL_D", [1, True]), ("R_FLOAT_A", [1.0, 2])]:
        add(name, "ratio", args, ratio_message)
    for name, args in [
            ("I_P_ZERO", [0, 0]), ("I_P_Q", [Q, 0]), ("I_P_BOOL", [True, 0]),
            ("I_H_NEG", [1, -1]), ("I_H_OVER", [1, Q + 1]), ("I_H_BOOL", [1, False])]:
        add(name, "initial", args, "invalid fixed-parameter interval state")
    valid = [49152, 4096, 1, M // 2, M // 2]
    for name, offset, value in [
            ("S_CURSOR_NEG", 2, -1), ("S_CURSOR_OVER", 2, MAX + 1),
            ("S_CURSOR_BOOL", 2, True), ("S_LO_NEG", 3, -1),
            ("S_HI_OVER", 4, M + 1), ("S_REVERSED", 3, M),
            ("S_LO_FLOAT", 3, float(M // 2))]:
        values = valid.copy()
        values[offset] = value
        add(name, "state", values, "invalid fixed-parameter interval state")
    add("S_UNIFORM_REQUIRED", "state", [49152, 4096, 0, 0, M],
        "cursor zero requires uniform prior")
    for name, value in [("STEP_ZERO", 0), ("STEP_TWO", 2), ("STEP_BOOL", True),
                        ("STEP_FLOAT", 1.0), ("STEP_TEXT", "1")]:
        add(name, "step", [value], "binary observation required", state=valid)
    add("STEP_CURSOR_MAX", "step", [1], "cursor exhausted", exception="OverflowError",
        state=[49152, 4096, MAX, M // 2, M // 2])
    for name, value in [("BASE_ZERO", 0), ("BASE_TWO", 2), ("BASE_BOOL", False),
                        ("BASE_FLOAT", -1.0)]:
        add(name, "baseline", [value], "binary baseline required", state=valid)
    normal = encode(valid)
    def load(name, raw, message, raw_type="bytes"):
        add(name, "loads", [], message, hex=raw.hex(), raw_type=raw_type)
    size_message = "exact 24-byte MIQ1 state required"
    load("CODEC_SHORT", normal[:-1], size_message)
    load("CODEC_LONG", normal + b"x", size_message)
    load("CODEC_MAGIC", b"MIQ0" + normal[4:], "unknown state version")
    load("CODEC_P_ZERO", encode([0, 4096, 1, M // 2, M // 2]),
         "invalid fixed-parameter interval state")
    load("CODEC_H_OVER", encode([49152, Q + 1, 1, M // 2, M // 2]),
         "invalid fixed-parameter interval state")
    load("CODEC_REVERSED", encode([49152, 4096, 1, M, 0]),
         "invalid fixed-parameter interval state")
    load("CODEC_CURSOR0_NONUNIFORM", encode([49152, 4096, 0, 0, M]),
         "cursor zero requires uniform prior")
    load("CODEC_BYTEARRAY", normal, size_message, "bytearray")
    load("CODEC_MEMORYVIEW", normal, size_message, "memoryview")
    load("CODEC_TEXT", normal, size_message, "str")
    assert len(negative) == 42
    records = []
    for t in grid:
        for depth in range(1, 9):
            for prefix in range(1 << depth):
                records.append([t["id"], prefix, depth, 1 if prefix & 1 else -1, t["p"], t["h"]])
    assert len(records) == 21420
    for t in diagnostic:
        records.extend([t["id"], i, i, observation, t["p"], t["h"]]
                       for i, observation in enumerate(t["observations"], 1))
    assert len(records) == 22062 and sum(len(t["observations"]) for t in diagnostic) == 642
    inputs = {"schema": "a053.markov-interval.fixed-inputs.v1",
              "status": "frozen_before_candidate_or_reference_import",
              "grid_p": ps, "grid_h": hs, "grid_depth": 8,
              "grid_tracks": grid, "diagnostic_tracks": diagnostic,
              "ratio_boundaries": [{"id": "R%02d" % (i + 1), "numerator": a, "denominator": d}
                                   for i, (a, d) in enumerate(ratios)],
              "rejections": negative, "rejection_count": len(negative),
              "transition_count": 22062, "grid_transition_count": 21420,
              "diagnostic_transition_count": 642,
              "expansion_order": "grid track, breadth-first depth, numeric prefix; then six explicit trajectories",
              "positive_bit": 1, "negative_bit": 0,
              "reference_prior": [1, 2], "new_random_or_heldout_trajectories": 0,
              "baseline_decisions": [-1, 1],
              "result_columns": ["track_id", "prefix_or_step", "cursor", "observation",
                 "exact_q_numerator", "exact_q_denominator", "lower_q30", "upper_q30",
                 "certain_decision", "choice_given_minus", "minus_risk_difference_numerator",
                 "choice_given_plus", "plus_risk_difference_numerator", "codec_hex",
                 "uniform_width_bound_checked"],
              "risk_difference_denominator": "exact_q_denominator; differences need not be reduced",
              "scope": "declared fixed true law; same-information baseline; no data/model calibration"}
    pins = {}
    pins["QUALIFICATION_INPUTS_V1.json"] = write("QUALIFICATION_INPUTS_V1.json",
        (json.dumps(inputs, sort_keys=True, indent=2) + "\n").encode())
    pins["EXPANDED_INPUTS_V1.jsonl"] = write("EXPANDED_INPUTS_V1.jsonl",
        b"".join((json.dumps(row, separators=(",", ":")) + "\n").encode() for row in records))
    # This is a symbolic output-size proof, not a filter evaluation.
    assert 2 ** 257 < 10 ** 78 and 2 ** 4097 < 10 ** 1234
    conservative_rows_bytes = 21420 * (4 * 78 + 128) + 642 * (4 * 1234 + 128)
    assert conservative_rows_bytes < 14 * 1024 * 1024
    proof = {"candidate_imports": 0, "reference_imports": 0, "candidate_steps": 0,
             "fixed_transition_rows": len(records), "rejections": len(negative),
             "grid_max_q_bits": 257, "diagnostic_max_q_bits": 4097,
             "grid_integer_decimal_digits_bound": 78, "diagnostic_integer_decimal_digits_bound": 1234,
             "conservative_transition_bytes_bound": conservative_rows_bytes, "pins": pins}
    write("INPUT_FREEZE_RECEIPT_V1.json", (json.dumps(proof, sort_keys=True, indent=2) + "\n").encode())
    print(json.dumps(proof, sort_keys=True))
if __name__ == "__main__":
    main()

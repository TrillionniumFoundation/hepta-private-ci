"""Recompute current-row box premises from immutable saved exact words.

This is a saved-data check. It generates no model state and establishes no
property of a future history, floating-point backup, or original codec run.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import math
import struct


def need(ok, label):
    if not ok:
        raise ValueError(label)


def q(pair):
    return F(int(pair[0]), int(pair[1]))


def enc(value):
    return [str(value.numerator), str(value.denominator)]


def word(value):
    need(type(value) is str and len(value) == 16, "One binary64 word")
    number = struct.unpack("<d", bytes.fromhex(value))[0]
    need(math.isfinite(number), "Finite saved word")
    return F(*number.as_integer_ratio())


def checked_current_rows(before, mass):
    need(before["a_definition"] == "exact_one_plus_rho", "Exact coefficient semantics")
    need(len(before["rows"]) == 2 and len(mass["rows"]) == 3, "Whole original rows")
    need(mass["passed"] is True and mass["raw_zero_rows"] == 3, "Actual mass qualification")
    entries = []
    for i, row in enumerate(before["rows"]):
        m = mass["rows"][i]
        need(m["name"] == "action_" + str(i) and m["row_id"] == row["row_id"],
             "Same action row identity")
        m = m["mass"]
        need(m["log_words"] == row["policy_log_f64_le"] and len(m["log_words"]) == 5,
             "Same complete five-word action law")
        need(q(m["eta"]) == 4 and m["admitted"] is True, "Same eta and mass admission")
        z = q(m["raw_zero_abs_bound"])
        need(0 <= z <= F(1, 250), "Exact mass-derived raw-zero bound")
        fees = row["fees"]
        p = q(fees["critic"]["fraction"])
        need(p == F(1, 2000), "Original critic fee")
        emit = q(fees["stop"]["fraction"]) - q(fees["dynamic_root"]["fraction"]) + p
        need(F(1, 250) <= emit <= F(1, 200), "Emit fee sufficient interval")
        need(len(row["events"]) == len(fees["current"]) == len(fees["terminal"]) == 4,
             "Four full original C0 rows and fee vectors")
        for mode, event in enumerate(row["events"]):
            need(event["mode"] == mode, "Original modality order")
            a = 1 + word(event["rho_f64_le"])
            kappa = word(event["kappa_f64_le"])
            amplitude = word(event["amplitude_f64_le"])
            need(a >= F(21, 20) and kappa >= F(1, 50) and amplitude >= 0,
                 "Original C0 coefficient sufficient bounds")
            weights = [word(w) for w in event["raw_weight_f64_le"]]
            increment = [word(w) for w in event["increment_f64_le"]]
            need(len(weights) == len(increment) == 2 and min(weights) > 0,
                 "Two positive original event weights")
            span = increment[1] - increment[0]
            need(span > 0, "Ordered distinct increment support")
            mu = min(weights) / sum(weights) * span * span - 2 * amplitude * F(27, 20)
            need(mu > 0, "Strict whole-box monotonicity sufficient margin")
            refine = q(fees["current"][mode]["fraction"])
            need(0 <= refine <= F(19, 2000), "Original refine fee sufficient interval")
            need(q(fees["terminal"][mode]["fraction"]) == emit + p,
                 "Original terminal emit plus flow fee")
            entries.append({"row": i, "mode": mode, "a_exact_one_plus_rho": enc(a),
                "kappa": enc(kappa), "amplitude": enc(amplitude),
                "strict_monotonicity_margin": enc(mu), "emit": enc(emit),
                "refine": enc(refine), "raw_zero_abs_bound": enc(z),
                "whole_box": {"lower": enc(F(-7, 20)), "upper": enc(F(1))}})
    return entries


def main():
    root = Path(__file__).resolve().parent
    def read(name, expected):
        raw = (root / name).read_bytes()
        need(hashlib.sha256(raw).hexdigest() == expected, "Exact saved input: " + name)
        return json.loads(raw)
    before = read("inputs/BEFORE.original.json",
        "2f71388b73f5705b2bd9c851a42c01499158b78288323803bcdb7940290c5ede")
    mass = read("actual_v1/RESULT.json",
        "9788affae2095d7a2255ad98ccee7374b0cfd0d117508e6bf771a4ed0dd30beb")
    saved = read("CURRENT_FIXED_ROWS_COMMON_BOX.json",
        "e9efb88029a9ee50122f7b93d759e6df3595fcf090114cadbefdbbcfe116dd64")
    entries = checked_current_rows(before, mass)
    need(entries == saved["entries"] and len(entries) == saved["checked_C0_rows"] == 8,
         "All saved current-row premises recomputed exactly")
    payoff_count = 0
    for row in before["rows"]:
        need(len(row["terminals"]) == 9, "All original Stop and paid terminal rows")
        for terminal in row["terminals"]:
            need(len(terminal["payoffs"]) == 2, "Both original finite-law support atoms")
            for outcome in terminal["payoffs"]:
                need(len(outcome) == 5, "Original objective and four components")
                for value in outcome:
                    need(0 <= q(value["fraction"]) <= 1, "Original hard payoff unit interval")
                    payoff_count += 1
    need(payoff_count == 180, "Complete saved hard-payoff scalar count")
    print(json.dumps({"saved_eight_current_rows_match": True, "checked_saved_payoff_scalars": payoff_count,
        "future_H2_states_admitted": False, "new_model_native_codec_J_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()

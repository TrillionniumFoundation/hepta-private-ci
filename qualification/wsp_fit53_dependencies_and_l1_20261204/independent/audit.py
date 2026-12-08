"""Independent, read-only Fraction audit of the retained B49 L1 witness.

No imports from either producer; no optimizer, model evaluation, or parameter edit.
IEEE words are decoded directly; domains are reconstructed from native boundary
words, rather than treating the producer's A/b or displayed decimal result as input.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
from fractions import Fraction

F = Fraction


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def word(bits):
    sign, exponent, mantissa = bits >> 63, (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError("nonfinite IEEE word")
    if exponent:
        mantissa += 1 << 52
        shift = exponent - 1075
    else:
        shift = -1074
    integer = -mantissa if sign else mantissa
    return F(integer << shift) if shift >= 0 else F(integer, 1 << (-shift))


def words(raw):
    assert len(raw) % 8 == 0
    return [word(int.from_bytes(raw[i:i + 8], "little")) for i in range(0, len(raw), 8)]


def one_word(number):
    return word(int.from_bytes(struct.pack("<d", number), "little"))


def directed_f64(value, upward):
    # The conversion proposes a nearest word; the rational comparison and one
    # adjacent IEEE word establish the directed result, without nextafter/libm.
    bits = int.from_bytes(struct.pack("<d", float(value)), "little")
    decoded = word(bits)
    if upward and decoded < value:
        bits = bits - 1 if bits >> 63 else bits + 1
    if not upward and decoded > value:
        bits = bits + 1 if bits >> 63 else bits - 1
    rounded = word(bits)
    assert (rounded >= value) if upward else (rounded <= value)
    return rounded


def inner(a, b):
    assert len(a) == len(b)
    return sum((x * y for x, y in zip(a, b)), F(0))


def flattened(network):
    return (sum(network["w1"], []) + network["b1"] +
            sum(network["w2"], []) + network["b2"])


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    root = Path(sys.argv[1]).resolve()
    plan_raw = (root / "PLAN.json").read_bytes()
    assert digest(plan_raw) == sys.argv[2]
    plan = json.loads(plan_raw)
    assert digest(Path(__file__).read_bytes()) == plan["source_sha256"]
    if hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if hasattr(os, "nice") and os.nice(0) < 19:
        os.nice(19 - os.nice(0))
    source = {}
    for key, pin in plan["inputs"].items():
        raw = Path(pin["path"]).read_bytes()
        assert len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], key
        source[key] = raw
    assert word(0x3ff0000000000000) == 1 and word(0xbff0000000000000) == -1
    assert word(1) == F(1, 2 ** 1074) and word(1 << 63) == 0
    probe = json.loads(source["threshold_probe"])
    assert probe["all_boundary_adjacencies_verified"] is True
    assert probe["thresholds_sha256"] == digest(source["thresholds"])
    seal = json.loads(source["primary_seal"])
    for alias, name in [("constraint_inputs", "CONSTRAINT_INPUTS.json"), ("thresholds", "thresholds.jsonl"),
                        ("threshold_probe", "THRESHOLD_PROBE.json")]:
        assert seal["files"][name]["sha256"] == digest(source[alias])
        assert seal["files"][name]["bytes"] == len(source[alias])
    main_plan = json.loads(source["main_plan"])
    for alias, name in [("linear_system", "LINEAR_SYSTEM.json"), ("candidate_head", "PROPOSED_HEAD.f64le"),
                        ("primary_seal", "PRIMARY_SEAL.json")]:
        assert main_plan["inputs"][name]["sha256"] == digest(source[alias])
        assert main_plan["inputs"][name]["bytes"] == len(source[alias])
    data = json.loads(source["constraint_inputs"])
    original = words(bytes.fromhex(data["original_head_f64_le_hex"]))
    proposed = words(source["candidate_head"])
    assert len(original) == len(proposed) == 49
    delta = [new - old for new, old in zip(proposed, original)]
    old_model, new_model = (json.loads(source[key]) for key in ["old_model", "new_model"])
    for model, head in [(old_model, original), (new_model, proposed)]:
        net = model["network"]
        assert [one_word(x) for x in net["w2"][3] + [net["b2"][3]]] == head
    old_words, new_words = [list(map(one_word, flattened(m["network"]))) for m in [old_model, new_model]]
    assert len(old_words) == len(new_words) == 4324
    editable = data["editable_word_indices"]
    assert editable == list(range(4272, 4320)) + [4323]
    changes = [i for i, pair in enumerate(zip(old_words, new_words)) if pair[0] != pair[1]]
    assert set(changes).issubset(editable)
    assert [new_words[i] - old_words[i] for i in editable] == delta

    table_rows = [json.loads(line) for line in source["thresholds"].splitlines()]
    table = {row["m_bits"]: row for row in table_rows}
    assert len(table) == len(table_rows) == 317
    stored = json.loads(source["linear_system"])
    assert F(stored["margin"]) == F(1, 2 ** 20)
    assert F(stored["internal_solver_margin"]) == F(1, 2 ** 19)
    assert F(stored["linf_budget"]) == 16 and F(stored["l1_budget"]) == 128
    assert stored["equality_count"] == 0 and not stored["geometric_rejections"]
    assert len(data["rows"]) == len(stored["domains"]) == 792
    matrix, rhs, inner_rhs, notes, slacks, inner_slacks = [], [], [], [], [], []
    delta_margin = F(1, 2 ** 20)
    for row_id, (row, recorded) in enumerate(zip(data["rows"], stored["domains"])):
        hidden = words(bytes.fromhex(row["hidden_f64_le_hex"]))
        assert len(hidden) == 49 and hidden[-1] == 1
        assert recorded["hidden_f64_le_hex"] == row["hidden_f64_le_hex"]
        assert (recorded["world"], recorded["index"], recorded["target_action"]) == (row["world"], row["native_state_index"], row["target_action"])
        m = word(int(row["m_bits"], 16))
        assert m == one_word(row["m"]) and m >= 0
        action = row["target_action"]
        assert action in range(6)
        limits = []
        if m >= 1:
            assert action < 4 and action == row["early_winner"]
        else:
            threshold = table[row["m_bits"]]
            assert threshold["adjacent_predicates_verified"] is True
            if action < 4:
                assert action == row["early_winner"] and m > 0
                limits = [("lower", "early_lo_bits", -1), ("upper", "early_hi_bits", 1)]
            elif action == 4:
                limits = [("upper", "put_hi_bits", 1)]
            else:
                limits = [("lower", "call_lo_bits", -1)]
        reconstructed = {"lower": None, "upper": None, "solver_lower": None, "solver_upper": None}
        old_logit = inner(hidden, original)
        for key, boundary_key, direction in limits:
            boundary = word(int(threshold[boundary_key], 16))
            limit = directed_f64(boundary - direction * delta_margin, direction < 0)
            strict = directed_f64(boundary - direction * 2 * delta_margin, direction < 0)
            reconstructed[key], reconstructed["solver_" + key] = limit, strict
            coefficients = [direction * h for h in hidden]
            bound, tight_bound = direction * (limit - old_logit), direction * (strict - old_logit)
            matrix.append(coefficients); rhs.append(bound); inner_rhs.append(tight_bound)
            notes.append((row_id, "action_" + key))
            slacks.append(bound - inner(coefficients, delta))
            inner_slacks.append(tight_bound - inner(coefficients, delta))
        for key, value in reconstructed.items():
            assert (None if recorded[key] is None else F(recorded[key])) == value
    assert len(matrix) == 1018
    assert len(stored["inequality_rows"]) == 1117
    for (domain_index, kind), bound, record in zip(notes, inner_rhs, stored["inequality_rows"]):
        assert (record["domain_index"], record["kind"], F(record["exact_rhs"])) == (domain_index, kind, bound)

    witness, result = json.loads(source["witness"]), json.loads(source["main_result"])
    assert witness["plan_sha256"] == result["plan_sha256"] == digest(source["main_plan"])
    multipliers = {}
    for item in witness["multipliers"]:
        index, value = item["constraint_index"], F(item["value"])
        assert 0 <= index < len(matrix) and index not in multipliers and value > 0
        multipliers[index] = value
    stationarity = [sum((matrix[i][j] * y for i, y in multipliers.items()), F(0)) for j in range(49)]
    nominal = -sum((rhs[i] * y for i, y in multipliers.items()), F(0))
    correction = 16 * sum((max(F(0), abs(value) - 1) for value in stationarity), F(0))
    lower = nominal - correction
    upper = sum(map(abs, delta), F(0))
    gap = upper - lower
    inner_lower = -sum((inner_rhs[i] * y for i, y in multipliers.items()), F(0)) - correction
    assert min(slacks) >= 0 and max(map(abs, delta)) <= 16 and upper <= 128
    assert lower <= upper and gap <= F(1, 1000)
    comparisons = {"lower_bound": lower, "primal_upper_bound": upper, "gap_upper_bound": gap,
                   "uncorrected_dual_objective": nominal, "box_residual_penalty": correction,
                   "internal_2delta_lower_bound": inner_lower,
                   "sum_multipliers": sum(multipliers.values(), F(0)),
                   "maximum_abs_dual_coefficient": max(map(abs, stationarity))}
    assert all(F(result[key]) == value for key, value in comparisons.items())
    assert result["changed_coordinates"] == [i for i, d in enumerate(delta) if d]
    assert result["active_constraint_count"] == len(multipliers) == 12
    assert result["internal_2delta_primal_feasible"] == (min(inner_slacks) >= 0) is False
    for item in result["nonzero_witness_rows"]:
        i = item["constraint_index"]
        assert F(item["multiplier"]) == multipliers[i]
        assert F(item["primal_slack"]) == slacks[i]
        assert F(item["internal_slack"]) == inner_slacks[i]
    assert all(digest(Path(pin["path"]).read_bytes()) == pin["sha256"] for pin in plan["inputs"].values())
    audit = {"schema": "hepta.fit53-b49-independent-l1-gap-audit.v1", "passed": True,
             "plan_sha256": digest(plan_raw), "source_sha256": digest(Path(__file__).read_bytes()),
             "source_inputs_unchanged": True, "domains_rebuilt_from_native_boundary_words": 792,
             "action_constraints_rebuilt": 1018, "protected_words_checked": 4275,
             "changed_word_indices": changes, "nonzero_witness_rows": sorted(multipliers),
             "actual_original_margin_feasible": True, "internal_2delta_feasible": False,
             "internal_2delta_violating_rows": [i for i, s in enumerate(inner_slacks) if s < 0],
             "minimum_original_slack": str(min(slacks)), "maximum_linf": str(max(map(abs, delta))),
             "exact_main_comparisons": {k: str(v) for k, v in comparisons.items()},
             "relative_gap_fraction": str(gap / upper),
             "lower_display": float(lower), "upper_display": float(upper), "gap_display": float(gap),
             "floating_dual_feasibility_required": False, "main_source_imported": False,
             "optimizer_calls": 0, "training_steps": 0, "native_model_calls": 0,
             "parameter_changes": 0, "native_boundary_probe_reexecuted": False,
             "scope": "fixed exact linear action envelope, original margin 2^-20, L-infinity 16; not L0/global neural/NDU optimality",
             "python": sys.version, "wall_seconds": time.perf_counter() - wall,
             "cpu_seconds": time.process_time() - cpu}
    with (root / "AUDIT.json").open("xb") as stream:
        stream.write(encode(audit))
    print(json.dumps({k: audit[k] for k in ["passed", "lower_display", "upper_display", "gap_display", "wall_seconds"]}))
    print(json.dumps({"audit_sha256": digest((root / "AUDIT.json").read_bytes())}))


if __name__ == "__main__":
    main()

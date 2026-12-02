"""Independent existing-trace word, semantic, normalized-value and call audits."""
from fractions import Fraction as F
from pathlib import Path
import json
import math
import struct
import numpy as np
from preparation import pin, sha, write_json, loads, PROFILE, ARITHMETIC

def state_key(value):
    if value is None or isinstance(value, (str, bool)):
        return (type(value).__name__, value)
    if isinstance(value, (int, float)):
        if isinstance(value, int):
            assert abs(value) <= 2**53
        assert math.isfinite(value)
        return ("f64", struct.pack("<d", float(value)))
    if isinstance(value, list):
        return ("list", tuple(state_key(x) for x in value))
    assert isinstance(value, dict)
    return ("object", tuple((key, state_key(value[key])) for key in sorted(value)))


def numbers(text, count):
    raw = bytes.fromhex(text)
    assert len(raw) == count * 8
    values = np.frombuffer(raw, dtype="<f8").copy()
    assert np.isfinite(values).all()
    return values


def choose(scores, legal):
    enabled = [i for i, yes in enumerate(legal) if yes]
    assert enabled
    winner = enabled[0]
    for i in enabled[1:]:
        if scores[i] > scores[winner]:
            winner = i
    return winner


def statistic():
    return {"words_compared": 0, "word_mismatches": 0, "numeric_mismatches": 0,
            "signed_zero_mismatches": 0, "rows_with_word_mismatch": 0,
            "maximum_absolute_difference": 0., "maximum_ULP_distance": 0, "examples": []}


def compare(stat, expected, actual, world, old_index, native_index):
    expected, actual = np.asarray(expected, dtype="<f8"), np.asarray(actual, dtype="<f8")
    assert expected.shape == actual.shape
    u, v = expected.view("<u8"), actual.view("<u8")
    mismatch = u != v
    number = int(np.count_nonzero(mismatch))
    stat["words_compared"] += expected.size
    stat["word_mismatches"] += number
    stat["numeric_mismatches"] += int(np.count_nonzero(expected != actual))
    stat["signed_zero_mismatches"] += int(np.count_nonzero(mismatch & (expected == 0) & (actual == 0)))
    if number:
        stat["rows_with_word_mismatch"] += 1
        stat["maximum_absolute_difference"] = max(stat["maximum_absolute_difference"], float(np.max(np.abs(expected - actual))))
        sign = np.uint64(1 << 63)
        rank_u = np.where((u & sign) != 0, ~u, u | sign)
        rank_v = np.where((v & sign) != 0, ~v, v | sign)
        distance = np.maximum(rank_u, rank_v) - np.minimum(rank_u, rank_v)
        stat["maximum_ULP_distance"] = max(stat["maximum_ULP_distance"], int(np.max(distance)))
        if len(stat["examples"]) < 8:
            index = int(np.flatnonzero(mismatch)[0])
            stat["examples"].append({"world": world, "archived_state": old_index, "native_state": native_index,
                                     "word": index, "expected_le_hex": expected.reshape(-1)[index].tobytes().hex(),
                                     "actual_le_hex": actual.reshape(-1)[index].tobytes().hex()})



def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def subtract(a, b):
    return (a[0] - b[1], a[1] - b[0])


def multiply(a, b):
    values = [x * y for x in a for y in b]
    return (min(values), max(values))


def intersect(a, b):
    result = (max(a[0], b[0]), min(a[1], b[1]))
    assert result[0] <= result[1], "independent exact interval intersection empty"
    return result


def bound(value, upper):
    result = float(value)
    assert math.isfinite(result)
    if (F(result) < value) if upper else (F(result) > value):
        result = math.nextafter(result, math.inf if upper else -math.inf)
    return result


def floats(band):
    return [bound(band[0], False), bound(band[1], True)]


def exact_pair(values):
    assert len(values) == 2 and math.isfinite(values[0]) and math.isfinite(values[1])
    assert 0 <= values[0] <= values[1] <= 1
    return (F(float(values[0])), F(float(values[1])))


def terminal_value(action, posterior):
    lo, hi = posterior
    if action == 0:
        return (F(0), F(0))
    if action == 4:
        return (1 - 2 * hi, 1 - 2 * lo)
    assert action == 5
    return (2 * lo - 1, 2 * hi - 1)


def value_for(action, posterior, edges, values):
    if action in (0, 4, 5):
        return terminal_value(action, posterior)
    result = (F(0), F(0))
    for child, probability, fee in edges[action - 1]:
        result = add(result, multiply(subtract(values[child], (fee, fee)), probability))
    return result


def graph_audit(rows, decisions, branches, check_budget):
    n = len(rows)
    zero = (F(0), F(0))
    baseline, candidate, delta, gap = ([zero] * n for _ in range(4))
    count_bands = [[zero] * n for _ in range(3)]
    path_counts = [[(0, 0)] * n for _ in range(3)]
    order = sorted(range(n), key=lambda index: (-rows[index]["state"]["tick"], index))
    for index in order:
        if index % 64 == 0:
            check_budget()
        old, new, posterior, immediate, local_gap, calls, swapped = decisions[index]
        edges = branches[index]
        baseline[index] = value_for(old, posterior, edges, baseline)
        candidate[index] = value_for(new, posterior, edges, candidate)
        if old in (0, 4, 5):
            witness, gap[index] = immediate, (F(0), local_gap)
        else:
            assert old == new and 1 <= old <= 3
            witness, remaining_gap = zero, zero
            for child, probability, _ in edges[old - 1]:
                assert rows[child]["state"]["tick"] > rows[index]["state"]["tick"]
                assert delta[child][0] >= 0
                witness = add(witness, multiply(delta[child], probability))
                remaining_gap = add(remaining_gap, multiply(gap[child], probability))
            gap[index] = remaining_gap
        assert witness[0] >= 0
        delta[index] = intersect(witness, subtract(candidate[index], baseline[index]))
        assert delta[index][0] >= 0
        for kind, local in enumerate((1, calls, int(swapped))):
            band = (F(local), F(local))
            paths = (local, local)
            if old not in (0, 4, 5):
                children = edges[old - 1]
                assert children
                for child, probability, _ in children:
                    band = add(band, multiply(count_bands[kind][child], probability))
                paths = (local + min(path_counts[kind][child][0] for child, _, _ in children),
                         local + max(path_counts[kind][child][1] for child, _, _ in children))
            count_bands[kind][index] = intersect(band, (F(paths[0]), F(paths[1])))
            path_counts[kind][index] = paths
            assert 0 <= paths[0] <= paths[1] <= (7 if kind == 0 else 1)
        assert 1 <= path_counts[0][index][0]
    return baseline, candidate, delta, gap, count_bands, path_counts


def run_world(out, prepared, protocol, ordinal, result, check_budget):
    expected_pin = prepared["old_manifest"][f"native/world_{ordinal:03}.json"]
    expected_raw = pin(prepared["old_root"] / "execution_v1/native" / f"world_{ordinal:03}.json",
                       expected_pin["sha256"], expected_pin["bytes"])
    expected = loads(expected_raw)
    assert expected["implementation_sha256"] == protocol["old_implementation_sha256"]
    assert expected["checkpoint_sha256"] == protocol["inputs"]["checkpoint_sha256"]
    assert expected["public_sha256"] == [prepared["worlds"][ordinal]["expected_public_sha256"]]
    assert result["schema"] == "hepta.weight.terminal-permutation-research.v1"
    assert result["mode"] == "audit" and result["profile"] == PROFILE
    assert result["implementation_sha256"] == protocol["implementation_sha256"]
    assert result["control_arithmetic_profile"] == ARITHMETIC
    assert result["checkpoint_sha256"] == protocol["inputs"]["checkpoint_sha256"]
    assert result["base_sha256"] == protocol["inputs"]["base_sha256"]
    assert result["public_sha256"] == [prepared["worlds"][ordinal]["expected_public_sha256"]]
    assert result["candidate_program_artifact_id"] == prepared["candidate_program_id"]
    assert result["baseline_program_artifact_id"] == prepared["baseline_program_id"]
    assert result["program_restoration_artifact_verified"] is True
    assert result["original_model_bytes_preserved"] is True and result["changed_network_words"] == 0
    assert result["external_state_graph_accepted"] is False
    assert result["external_hidden_scores_or_bands_accepted"] is False
    old_rows, rows = expected["rows"], result["rows"]
    mapping = {state_key(row["state"]): index for index, row in enumerate(old_rows)}
    assert len(mapping) == len(old_rows) == prepared["lineage"][ordinal]["states"]
    stats = {name: statistic() for name in ("hidden49", "base_head4", "baseline_scores6")}
    counts = {name: 0 for name in (
        "body_calls", "additional_head_calls", "policy_gate_calls", "verifier_endpoint_calls",
        "shared_endpoint_reuses", "swapped", "swap_4_to_5", "swap_5_to_4",
        "old_stop", "old_continuation", "old_terminal", "terminal_equal_keep",
        "ambiguous_keep", "certified_baseline_keep", "before_action_mismatches_vs_native08",
        "state_key_byte_mismatches_vs_native08", "legal_mismatches_vs_native08",
        "branch_count", "after_action_changes_to_stop_or_continuation",
        "gate_verifier_word_mismatches")}
    seen, semantic_keys, missing_examples, extra_examples = set(), set(), [], []
    branches, decisions, alignments = [], [], []
    zero = (F(0), F(0))
    for index, row in enumerate(rows):
        if index % 64 == 0:
            check_budget()
        assert row["native_state_index"] == index
        key_bytes = bytes.fromhex(row["state_key_hex"])
        assert sha(key_bytes) == row["state_sha256"]
        assert state_key(loads(key_bytes)) == state_key(row["state"])
        key = state_key(row["state"])
        assert key not in semantic_keys
        semantic_keys.add(key)
        h = numbers(row["hidden_f64_le_hex"], 49)
        heads = numbers(row["base_head_f64_le_hex"], 4)
        bank = numbers(row["bank_f64_le_hex"], 9)
        before = numbers(row["baseline_scores_f64_le_hex"], 6)
        after = numbers(row["candidate_scores_f64_le_hex"], 6)
        endpoint = numbers(row["native_endpoint_f64_le_hex"], 1)
        verifier = numbers(row["verifier_endpoint_f64_le_hex"], 2)
        assert h[-1].tobytes() == struct.pack("<d", 1.)
        assert endpoint[0].tobytes() == bank[7].tobytes()
        assert isinstance(row["verifier_endpoint"], list) and len(row["verifier_endpoint"]) == 2
        assert all(type(x) in (int, float) for x in row["verifier_endpoint"])
        assert all(struct.pack("<d", float(x)) == struct.pack("<d", float(y))
                   for x, y in zip(row["verifier_endpoint"], verifier))
        posterior = exact_pair(verifier)
        mask = row["legal"]
        assert len(mask) == 6 and all(isinstance(x, bool) for x in mask)
        assert mask[0] and mask[4] and mask[5]
        assert row["state"]["terminal"] is False and 0 <= row["state"]["tick"] <= 6
        old, new = row["baseline_action"], row["candidate_action"]
        assert old == choose(before, mask) and new == choose(after, mask)
        assert before[0] == 0 and before[1:4].tobytes() == heads[:3].tobytes()
        assert before[:4].tobytes() == after[:4].tobytes()
        eligible = old in (4, 5) and before[4] != before[5]
        calls = int(eligible)
        assert row["native_body_call_indicator"] == 1
        assert row["native_additional_head_call_indicator"] == 0
        assert row["policy_gate_eligible"] == calls
        assert row["actual_policy_endpoint_calls"] == calls
        assert row["actual_verifier_endpoint_calls"] == 1
        assert row["shared_endpoint_reuse_count"] == 0
        counts["body_calls"] += 1
        counts["policy_gate_calls"] += calls
        counts["verifier_endpoint_calls"] += 1
        counts["old_stop"] += int(old == 0)
        counts["old_continuation"] += int(old in (1, 2, 3))
        counts["old_terminal"] += int(old in (4, 5))
        wanted, reason, target = before.copy(), None, None
        immediate, local_gap = zero, F(0)
        if not eligible:
            assert row["policy_endpoint"] is None and row["policy_endpoint_f64_le_hex"] is None
            reason = "stop_or_continuation_winner" if old not in (4, 5) else "equal_terminal_scores"
            counts["terminal_equal_keep"] += int(old in (4, 5))
        else:
            gate = numbers(row["policy_endpoint_f64_le_hex"], 2)
            assert isinstance(row["policy_endpoint"], list) and len(row["policy_endpoint"]) == 2
            assert all(type(x) in (int, float) for x in row["policy_endpoint"])
            assert all(struct.pack("<d", float(x)) == struct.pack("<d", float(y))
                       for x, y in zip(row["policy_endpoint"], gate))
            gate_band = exact_pair(gate)
            counts["gate_verifier_word_mismatches"] += int(gate.tobytes() != verifier.tobytes())
            assert gate.tobytes() == verifier.tobytes()
            target = 5 if gate_band[0] > F(1, 2) else 4 if gate_band[1] < F(1, 2) else None
            if target is None:
                reason = "unresolved_posterior"
                counts["ambiguous_keep"] += 1
                local_gap = max(F(0), 4 * (posterior[1] - F(1, 2))) if old == 4 else max(F(0), 4 * (F(1, 2) - posterior[0]))
            elif target == old:
                reason = "certified_baseline_direction"
                counts["certified_baseline_keep"] += 1
            else:
                wanted[[4, 5]] = before[[5, 4]]
                immediate = ((4 * (posterior[0] - F(1, 2)), 4 * (posterior[1] - F(1, 2)))
                             if target == 5 else
                             (4 * (F(1, 2) - posterior[1]), 4 * (F(1, 2) - posterior[0])))
                assert immediate[0] > 0
        swapped = eligible and target is not None and target != old
        assert isinstance(row["swapped"], bool) and row["swapped"] == swapped
        assert row["keep_reason"] == reason
        assert after.tobytes() == wanted.tobytes()
        assert new == (target if swapped else old)
        assert old in (0, 4, 5) or old == new
        counts["swapped"] += int(swapped)
        counts["swap_4_to_5"] += int(old == 4 and new == 5)
        counts["swap_5_to_4"] += int(old == 5 and new == 4)
        old_index = mapping.get(key)
        if old_index is None:
            if len(extra_examples) < 8:
                extra_examples.append({"native_index": index, "state": row["state"]})
            alignments.append(-1)
        else:
            assert old_index not in seen
            seen.add(old_index)
            previous = old_rows[old_index]
            assert sha(bytes.fromhex(previous["state_key_hex"])) == previous["state_sha256"]
            counts["state_key_byte_mismatches_vs_native08"] += int(previous["state_key_hex"] != row["state_key_hex"])
            counts["legal_mismatches_vs_native08"] += int(previous["legal"] != mask)
            counts["before_action_mismatches_vs_native08"] += int(previous["baseline_action"] != old)
            for name, field, actual, length in (
                ("hidden49", "hidden_f64_le_hex", h, 49),
                ("base_head4", "base_head_f64_le_hex", heads, 4),
                ("baseline_scores6", "baseline_scores_f64_le_hex", before, 6)):
                compare(stats[name], numbers(previous[field], length), actual, ordinal, old_index, index)
            alignments.append(old_index)
        edges = [[], [], []]
        for edge in row["branches"]:
            action, child = edge["action"], edge["next_native_state_index"]
            assert type(action) is int and 1 <= action <= 3 and mask[action]
            assert type(child) is int and 0 <= child < len(rows)
            assert rows[child]["state"]["tick"] > row["state"]["tick"]
            probability = numbers(edge["normalized_probability_f64_le_hex"], 2)
            assert isinstance(edge["normalized_probability"], list) and len(edge["normalized_probability"]) == 2
            assert all(type(x) in (int, float) for x in edge["normalized_probability"])
            assert all(struct.pack("<d", float(x)) == struct.pack("<d", float(y))
                       for x, y in zip(edge["normalized_probability"], probability))
            probability = exact_pair(probability)
            fee = numbers(edge["fee_f64_le_hex"], 1)[0]
            assert fee >= 0
            actual_fee = float(rows[child]["state"]["charges"]) - float(row["state"]["charges"])
            assert struct.pack("<d", actual_fee) == fee.tobytes()
            edges[action - 1].append((child, probability, F(float(fee))))
            counts["branch_count"] += 1
        for action in range(1, 4):
            assert bool(edges[action - 1]) == mask[action]
            if mask[action]:
                lo = sum((probability[0] for _, probability, _ in edges[action - 1]), F(0))
                hi = sum((probability[1] for _, probability, _ in edges[action - 1]), F(0))
                assert lo <= 1 <= hi, "normalized branch bands do not contain total mass1"
        branches.append(edges)
        decisions.append((old, new, posterior, immediate, local_gap, calls, swapped))
    missing = sorted(set(range(len(old_rows))) - seen)
    coverage = not missing and len(seen) == len(rows) == len(old_rows)
    for index in missing[:8]:
        missing_examples.append({"old_native_index": index, "state": old_rows[index]["state"]})
    assert rows and state_key(rows[0]["state"]) == state_key(old_rows[0]["state"])
    baseline, candidate, delta, gap, count_bands, path_counts = graph_audit(rows, decisions, branches, check_budget)
    arrays = {
        "old_native_indices": np.asarray(alignments, dtype="<i8"),
        "actions": np.asarray([[item[0], item[1]] for item in decisions], dtype="<i8"),
        "baseline_value": np.asarray([floats(x) for x in baseline], dtype="<f8"),
        "candidate_value": np.asarray([floats(x) for x in candidate], dtype="<f8"),
        "gross_delta": np.asarray([floats(x) for x in delta], dtype="<f8"),
        "restricted_oracle_gap": np.asarray([floats(x) for x in gap], dtype="<f8"),
    }
    for kind, name in enumerate(("decision_checks", "policy_endpoint_calls", "word_swaps")):
        arrays[name] = np.asarray([floats(x) for x in count_bands[kind]], dtype="<f8")
        arrays[name + "_path_extrema"] = np.asarray(path_counts[kind], dtype="<i8")
    np.savez_compressed(out / f"world_{ordinal:03}.BOUNDS.private.npz", **arrays)
    root_exact = {
        "baseline_value": [str(x) for x in baseline[0]], "candidate_value": [str(x) for x in candidate[0]],
        "gross_delta": [str(x) for x in delta[0]], "restricted_oracle_gap": [str(x) for x in gap[0]],
        "decision_checks": [str(x) for x in count_bands[0][0]],
        "policy_endpoint_calls": [str(x) for x in count_bands[1][0]],
        "word_swaps": [str(x) for x in count_bands[2][0]],
    }
    write_json(out / f"world_{ordinal:03}.ROOT_EXACT.private.json", root_exact)
    report = {
        "world": ordinal, "domain": prepared["lineage"][ordinal]["domain"], "native_rows": len(rows),
        "expected_states": len(old_rows), "matched_states": len(seen), "state_coverage_complete": coverage,
        "missing_states": len(missing), "extra_states": len(rows) - len(seen),
        "missing_examples": missing_examples, "extra_examples": extra_examples,
        "word_statistics": stats, "native_internal_counts": counts,
        "strict_native08_word_parity": coverage and all(value["word_mismatches"] == 0 for value in stats.values()),
        "native08_baseline_action_parity": coverage and counts["before_action_mismatches_vs_native08"] == 0,
        "native08_legal_parity": coverage and counts["legal_mismatches_vs_native08"] == 0,
        "bank9_had_no_original08_word_archive": True, "native_semantic_checks_passed": True,
        "normalized_all_state_gross_noninferiority_independently_verified": True,
        "strictly_positive_delta_lower_states": sum(value[0] > 0 for value in delta),
        "exact_zero_delta_states": sum(value == (F(0), F(0)) for value in delta),
        "root_gross_delta": floats(delta[0]), "root_restricted_oracle_gap": floats(gap[0]),
        "all_eligible_terminal_bands_decisive": counts["ambiguous_keep"] == 0,
        "restricted_word_permutation_family_optimal_on_all_states": counts["ambiguous_keep"] == 0,
        "root_normalized_expected_decision_checks": floats(count_bands[0][0]),
        "root_normalized_expected_policy_endpoint_calls": floats(count_bands[1][0]),
        "root_normalized_expected_word_swaps": floats(count_bands[2][0]),
        "root_path_count_extrema": [list(count[0]) for count in path_counts],
        "value_law": "Current captured normalized native branch/endpoint Bands only; no old raw graph value transfer.",
        "source_native08_json_sha256": sha(expected_raw), "current_native_json_sha256": sha((out.parent / "native" / f"world_{ordinal:03}.json").read_bytes()),
        "array_bounds_are_outward_rounded_from_exact_Fraction_intermediates": True,
        "root_exact_witness": f"world_{ordinal:03}.ROOT_EXACT.private.json",
        "new_neural_forwards_in_python_audit": 0, "new_readout_evaluations_in_python_audit": 0,
        "value_DP_recursions": 2, "coupled_delta_DP_recursions": 1,
        "restricted_gap_DP_recursions": 1, "cost_DP_recursions": 3,
    }
    write_json(out / f"world_{ordinal:03}.COMPARISON.private.json", report)
    return report

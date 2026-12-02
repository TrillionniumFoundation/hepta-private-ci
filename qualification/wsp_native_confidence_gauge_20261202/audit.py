"""Archive/native comparison with separate word, action and state-coverage verdicts."""
from fractions import Fraction as F
from io import BytesIO
from pathlib import Path
import gzip
import json
import math
import struct
import numpy as np
from preparation import pin, sha, write_json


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


def run_world(root, out, prepared, archive, packet, ordinal, result):
    prefix = f"repair/confirmation/world_{ordinal:03}/"
    graph_raw = gzip.decompress(archive.read(prefix + "graph.private.json.gz"))
    graph = json.loads(graph_raw)
    array_raw = archive.read(prefix + "arrays.private.npz")
    with np.load(BytesIO(array_raw), allow_pickle=False) as data:
        old = {name: data[name].copy() for name in ("hidden", "KEEP_logits", "KEEP_scores", "KEEP_belief", "KEEP_actions")}
    composition_raw = packet.read(f"experiment/result/worlds/world_{ordinal:03}/COMPOSITION.private.npz")
    with np.load(BytesIO(composition_raw), allow_pickle=False) as data:
        composition = {name: data[name].copy() for name in data.files}
    b_name = f"ALL_CORRECT_TERMINAL/world_{ordinal:03}.B_only.private.npz"
    b_path = root.parent / "result" / b_name
    b_raw = pin(b_path, prepared["B_manifest"][b_name]["sha256"])
    with np.load(BytesIO(b_raw), allow_pickle=False) as data:
        expected_new_logit = data["logit"].copy()
    assert result["implementation_sha256"] == prepared["params"]["expected_implementation_sha256"]
    assert result["checkpoint_sha256"] == prepared["params"]["expected_checkpoint_sha256"]
    assert result["candidate_checkpoint_sha256"] == prepared["params"]["expected_candidate_checkpoint_sha256"]
    assert result["public_sha256"] == [prepared["params"]["worlds"][ordinal]["expected_public_sha256"]]
    assert result["base_sha256"] == sha(prepared["base_raw"])
    assert result["neutral_sha256"] == sha(prepared["neutral_raw"])
    assert result["external_state_graph_accepted"] is False
    assert result["external_hidden_or_scores_accepted"] is False
    mapping = {state_key(state): i for i, state in enumerate(graph["states"])}
    assert len(mapping) == len(graph["states"])
    rows = result["rows"]
    seen, extras, native_keys = set(), [], set()
    names = ("hidden49", "old_head4", "new_B_logit", "baseline_scores6",
             "gauge_scores6", "Cold_Cnew_d", "old_belief")
    stats = {name: statistic() for name in names}
    own = {name: 0 for name in ("native_argmax_mismatches", "composition_word_mismatches",
                                "terminal_from_belief_word_mismatches", "legal_mask_mismatches",
                                "before_action_mismatches_vs_archive", "after_action_mismatches_vs_archive",
                                "body_call_indicator_sum", "tail_call_indicator_sum", "native_continuation_action_changes")}
    native_actions = np.full((len(graph["states"]), 2), -1, dtype=np.int64)
    expected_bias = struct.pack("<d", 1.)
    for native_index, row in enumerate(rows):
        state_bytes = bytes.fromhex(row["state_key_hex"])
        assert sha(state_bytes) == row["state_sha256"]
        assert state_key(json.loads(state_bytes)) == state_key(row["state"])
        h = numbers(row["hidden_f64_le_hex"], 49)
        heads = numbers(row["base_head_f64_le_hex"], 4)
        new_logit = numbers(row["new_b_logit_f64_le_hex"], 1)
        before = numbers(row["baseline_scores_f64_le_hex"], 6)
        after = numbers(row["candidate_scores_f64_le_hex"], 6)
        confidence = numbers(row["confidences_and_shift_f64_le_hex"], 3)
        beliefs = numbers(row["beliefs_f64_le_hex"], 2)
        assert h[-1].tobytes() == expected_bias
        assert row["native_body_call_indicator"] == row["native_appended_head_call_indicator"] == 1
        own["body_call_indicator_sum"] += 1
        own["tail_call_indicator_sum"] += 1
        legal = row["legal"]
        assert len(legal) == 6 and all(isinstance(x, bool) for x in legal)
        old_action, new_action = row["baseline_action"], row["candidate_action"]
        own["native_continuation_action_changes"] += int(old_action != new_action and (old_action not in (0, 4, 5) or new_action not in (0, 4, 5)))
        own["native_argmax_mismatches"] += int(choose(before, legal) != old_action) + int(choose(after, legal) != new_action)
        C0, C1 = max(before[4], before[5]), max(after[4], after[5])
        d = float(F(float(C1)) - F(float(C0)))
        expected_conf = np.asarray([C0, C1, d], dtype="<f8")
        own["composition_word_mismatches"] += int(np.count_nonzero(expected_conf.view("<u8") != confidence.view("<u8")))
        recomposed = np.asarray([float(F(float(x)) + F(d)) for x in before[:4]], dtype="<f8")
        own["composition_word_mismatches"] += int(np.count_nonzero(recomposed.view("<u8") != after[:4].view("<u8")))
        for belief, scores in zip(beliefs, (before, after)):
            terminal = np.asarray([1. - 2. * float(belief), 2. * float(belief) - 1.], dtype="<f8")
            own["terminal_from_belief_word_mismatches"] += int(np.count_nonzero(terminal.view("<u8") != scores[4:].view("<u8")))
        key = state_key(row["state"])
        assert key not in native_keys, "duplicate native semantic state key"
        native_keys.add(key)
        if key not in mapping:
            if len(extras) < 8:
                extras.append({"native_state": native_index, "state": row["state"], "state_sha256": row["state_sha256"]})
            continue
        index = mapping[key]
        assert index not in seen, "duplicate native semantic state key"
        seen.add(index)
        native_actions[index] = [old_action, new_action]
        own["legal_mask_mismatches"] += int(legal != graph["masks"][index])
        own["before_action_mismatches_vs_archive"] += int(old_action != old["KEEP_actions"][index])
        own["after_action_mismatches_vs_archive"] += int(new_action != composition["GAUGE_F64_actions"][index])
        expected = {
            "hidden49": old["hidden"][index], "old_head4": old["KEEP_logits"][index],
            "new_B_logit": [expected_new_logit[index]], "baseline_scores6": old["KEEP_scores"][index],
            "gauge_scores6": composition["GAUGE_F64_scores"][index],
            "Cold_Cnew_d": [composition["Cold"][index], composition["Cnew"][index], composition["delta_f64"][index]],
            "old_belief": [old["KEEP_belief"][index]]}
        actual = {"hidden49": h, "old_head4": heads, "new_B_logit": new_logit,
                  "baseline_scores6": before, "gauge_scores6": after, "Cold_Cnew_d": confidence,
                  "old_belief": beliefs[:1]}
        for name in names:
            compare(stats[name], expected[name], actual[name], ordinal, index, native_index)
    missing = sorted(set(range(len(graph["states"]))) - seen)
    extra_count = len(rows) - len(seen)
    coverage = not missing and extra_count == 0 and len(rows) == len(graph["states"])
    result_summary = {"world": ordinal, "domain": prepared["lineage"][ordinal]["domain"],
                      "expected_states": len(graph["states"]), "native_rows": len(rows), "matched_states": len(seen),
                      "missing_states": len(missing), "extra_states": extra_count,
                      "missing_examples": [{"archived_state": i, "state": graph["states"][i]} for i in missing[:8]],
                      "extra_examples": extras, "state_coverage_complete": coverage,
                      "word_statistics": stats, "native_internal_checks": own,
                      "strict_archive_word_parity": coverage and all(s["word_mismatches"] == 0 for s in stats.values()),
                      "archive_action_parity": coverage and own["before_action_mismatches_vs_archive"] == own["after_action_mismatches_vs_archive"] == 0,
                      "new_B_belief_archive_word_comparison": "Unavailable: raw B belief words were not separately archived; actual exported belief-to-terminal arithmetic is checked instead.",
                      "lineage": {"graph_sha256": sha(graph_raw), "arrays_sha256": sha(array_raw),
                                  "composition_sha256": sha(composition_raw), "B_logit_source_sha256": sha(b_raw)}}
    if coverage and own["legal_mask_mismatches"] == 0:
        # Only raw weight occupancy, not a probability expectation.
        visits = [None] * len(graph["states"])
        for i in sorted(range(len(visits)), key=lambda j: (-graph["states"][j]["tick"], j)):
            action = int(native_actions[i, 1])
            assert graph["masks"][i][action]
            visits[i] = F(1) if action in (0, 4, 5) else F(1) + sum(
                (F(p) * visits[child] for p, child, _ in graph["edges"][i][action - 1]), F(0))
        result_summary["archived_raw_weight_occupancy_at_candidate_root_exact"] = str(visits[graph["initial"]])
        result_summary["raw_occupancy_is_normalized_expected_visits"] = False
    np.savez_compressed(out / f"world_{ordinal:03}.NATIVE_ACTIONS.private.npz", actions=native_actions)
    write_json(out / f"world_{ordinal:03}.COMPARISON.private.json", result_summary)
    return result_summary

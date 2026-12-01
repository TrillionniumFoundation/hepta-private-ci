"""Independent full-world DP verification of every previously searched F64 cell."""
from fractions import Fraction as F
from io import BytesIO
from pathlib import Path
import gzip
import hashlib
import json
import os
import struct
import sys
import time
import traceback
import zipfile
import numpy as np


def digest(data):
    return hashlib.sha256(data).hexdigest()


def decode_key(k):
    k = int(k)
    bits = k ^ (1 << 63) if k >= 1 << 63 else ((1 << 64)-1)^k
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def bits(x):
    return np.asarray(x, dtype="<f8").tobytes()


def dp(w, actions):
    values = [F(0)]*w["n"]
    for i in w["reverse_time"]:
        action = int(actions[i])
        assert w["mask"][i, action]
        if action in (0, 4, 5):
            values[i] = w["term"][i][action]
        else:
            total = F(0)
            for probability, child, fee in w["edge"][i][action-1]:
                total += probability*(values[child]-fee)
            values[i] = total
    return values


def write(path, value):
    with path.open("x") as f:
        json.dump(value, f, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def run(root):
    start, wall = time.process_time(), time.monotonic()
    out = root/"independent_v1"
    out.mkdir(exist_ok=False)
    complete, phase = False, {"phase": "pins", "cells": 0, "full_DP_passes": 0}
    coverage = None

    def budget():
        if time.process_time()-start > 120 or time.monotonic()-wall > 600:
            raise TimeoutError("independent readback fixed 120 CPU / 600 wall budget")

    try:
        protocol = json.loads((root/"PROTOCOL.json").read_text())
        original = json.loads((root/"INPUT_PROVENANCE.private.json").read_text())
        seal = json.loads((root/"SOURCE_SEAL.json").read_text())
        for name, pin in seal["files"].items():
            b = (root/name).read_bytes()
            assert len(b) == pin["bytes"] and digest(b) == pin["sha256"]
        result = json.loads((root/"result/RESULT.json").read_text())
        assert result["status"] == "COMPLETE_ONE_DIMENSION_F64_GLOBAL_OPTIMUM_ON_DISCLOSED_DOMAIN"
        assert result["source_protocol_sha256"] == digest((root/"PROTOCOL.json").read_bytes())
        manifest = json.loads((root/"result/MANIFEST.json").read_text())
        for name, pin in manifest.items():
            raw = (root/"result"/name).read_bytes()
            assert len(raw) == pin["bytes"] and digest(raw) == pin["sha256"]
        assert np.__version__ == "2.3.5"
        eta = np.nextafter(np.float64(0), np.float64(1))
        assert eta > 0 and np.add(eta, 0) == eta
        source = Path(original["source_root"])
        for name, pin in protocol["input_pins"]["source_pins"].items():
            b = (source/name).read_bytes()
            assert len(b) == pin["bytes"] and digest(b) == pin["sha256"]
        sys.path.insert(0, str(source/"authenticated_v1/044/outer/source/reference"))
        import value_graph as vg
        import own_context
        import data_contract as dc
        semantic = source/"authenticated_v1/044/outer/source/semantic"
        ctx = own_context.load({n: dc.pin(semantic/(n+".py")) for n in
            ("checked_replay", "legacy_task", "joint_task", "joint_deploy", "run_head_edit", "planning")})
        archive_path = Path(original["archive_path"])
        assert digest(archive_path.read_bytes()) == protocol["input_pins"]["archive_sha256"]
        with zipfile.ZipFile(archive_path) as archive:
            packed = archive.read("repair/candidates/KEEP.MODEL.json.gz")
            assert digest(packed) == protocol["input_pins"]["checkpoint_gzip_sha256"]
            model = json.loads(gzip.decompress(packed))
            rows = np.column_stack((np.asarray(model["network"]["w2"]), model["network"]["b2"]))
            b0 = float(rows[1, 48])
            radius_sq = sum((F(float(x))**2 for x in rows[:3].flat), F(0))/4
            parameter = json.loads((root/"result/PARAMETER_DOMAIN.private.json").read_text())
            lower, upper = parameter["lower_key"], parameter["upper_key"]
            assert F(parameter["exact_radius_squared"]) == radius_sq
            assert (F(decode_key(lower))-F(b0))**2 <= radius_sq
            assert (F(decode_key(upper))-F(b0))**2 <= radius_sq
            assert (F(decode_key(lower-1))-F(b0))**2 > radius_sq
            assert (F(decode_key(upper+1))-F(b0))**2 > radius_sq
            observations = [json.loads(x) for x in archive.read(
                "repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            policy = ctx.NumpyPolicy(model)
            worlds, expected_events = [], []
            threshold_words, source_rows = 0, 0
            selected_model_raw = gzip.decompress((root/"result/SELECTED.MODEL.json.gz").read_bytes())
            selected_model = json.loads(selected_model_raw)
            assert digest(selected_model_raw) == result["selected_checkpoint_raw_json_sha256"]
            selected_rows = np.column_stack((np.asarray(selected_model["network"]["w2"]), selected_model["network"]["b2"]))
            assert bits(selected_rows[[0, 2, 3]]) == bits(rows[[0, 2, 3]])
            assert bits(selected_rows[1, :48]) == bits(rows[1, :48])
            assert (F(float(selected_rows[1, 48]))-F(b0))**2 <= radius_sq
            restored = json.loads(json.dumps(selected_model))
            restored["network"]["b2"][1] = model["network"]["b2"][1]
            assert restored == model
            selected_root_sum, selected_negative_A, selected_states = F(0), 0, 0
            phase["phase"] = "all_original_source_and_threshold_boundaries"
            for ordinal, obs in enumerate(observations):
                budget()
                prefix = f"repair/confirmation/world_{ordinal:03}/"
                raw = gzip.decompress(archive.read(prefix+"graph.private.json.gz"))
                assert digest(raw) == obs["graph_sha256"]
                g = json.loads(raw)
                with np.load(BytesIO(archive.read(prefix+"arrays.private.npz")), allow_pickle=False) as a:
                    H, original_scores, original_actions = (a[k].copy() for k in ("hidden", "KEEP_scores", "KEEP_actions"))
                assert digest(H.tobytes()) == obs["hidden_sha256"]
                X, _ = vg.semantic_inputs(ctx, g["public"], policy, g["states"], budget)
                assert bits(vg.strict_hidden(model, X)) == bits(H)
                assert bits(vg.strict_scores(rows, H)[0]) == bits(original_scores)
                source_rows += len(H)
                mask = np.asarray(g["masks"], dtype=bool)
                excluded = mask.copy()
                excluded[:, 2] = False
                other_action = np.where(excluded, original_scores, -np.inf).argmax(1)
                other_score = original_scores[np.arange(len(H)), other_action]
                endpoint_actions = []
                for k in (lower, upper):
                    edited = rows.copy()
                    edited[1, 48] = decode_key(k)
                    scores = vg.strict_scores(edited, H)[0]
                    assert bits(scores[:, [0, 1, 3, 4, 5]]) == bits(original_scores[:, [0, 1, 3, 4, 5]])
                    endpoint_actions.append(np.where(mask, scores, -np.inf).argmax(1))
                low_read, high_read = (a == 2 for a in endpoint_actions)
                assert np.all(~low_read | high_read)
                with np.load(root/f"result/world_{ordinal:03}.thresholds.private.npz", allow_pickle=False) as a:
                    threshold = a["threshold_key"].copy()
                    assert np.array_equal(a["lower_read"], low_read)
                    assert np.array_equal(a["upper_read"], high_read)
                    assert np.array_equal(a["other_action"], other_action)
                    assert bits(a["other_score"]) == bits(other_score)
                    assert np.array_equal(a["legal_read"], mask[:, 2])
                for state in range(len(H)):
                    if low_read[state] or not high_read[state]:
                        assert int(threshold[state]) == 0
                        continue
                    k = int(threshold[state])
                    assert lower < k <= upper and mask[state, 2]
                    for value_key, expected in ((k-1, False), (k, True)):
                        edited = rows.copy()
                        edited[1, 48] = decode_key(value_key)
                        score = float(vg.strict_scores(edited, H[state:state+1])[0][0, 2])
                        actual = score > other_score[state] or (score == other_score[state] and 2 < other_action[state])
                        assert actual == expected
                        threshold_words += 1
                    expected_events.append((k, ordinal, state))
                ticks = [s["tick"] for s in g["states"]]
                edge = [[[(F(p), int(child), F(fee)) for p, child, fee in row] for row in block]
                        for block in g["edges"]]
                for parent, block in enumerate(edge):
                    for row in block:
                        for p, child, fee in row:
                            assert p >= 0 and fee >= 0 and ticks[child] > ticks[parent]
                w = {"n": len(H), "initial": g["initial"], "mask": mask,
                    "term": [[F(x) for x in r] for r in g["terminal"]], "edge": edge,
                    "reverse_time": sorted(range(len(H)), key=lambda i: (ticks[i], i), reverse=True),
                    "actions": endpoint_actions[0].copy(), "keep_actions": original_actions}
                assert np.array_equal(original_actions, np.where(mask, original_scores, -np.inf).argmax(1))
                w["keep"] = dp(w, original_actions)
                w["current"] = dp(w, w["actions"])
                phase["full_DP_passes"] += 2
                w["negative"] = sum(x < y for x, y in zip(w["current"], w["keep"]))
                w["root_gain"] = w["current"][w["initial"]]-w["keep"][w["initial"]]
                # Verify the actual serialized selected checkpoint and persisted score words.
                actual_selected = vg.strict_scores(selected_rows, H)[0]
                with np.load(root/f"result/world_{ordinal:03}.selected.private.npz", allow_pickle=False) as a:
                    assert bits(actual_selected) == bits(a["scores"])
                    chosen = np.where(mask, actual_selected, -np.inf).argmax(1)
                    assert np.array_equal(chosen, a["actions"])
                    chosen_values = dp(w, chosen)
                    assert all(float(v) == saved for v, saved in zip(chosen_values, a["values"]))
                phase["full_DP_passes"] += 1
                assert all(v >= keep for v, keep in zip(chosen_values, w["keep"]))
                selected_root_sum += chosen_values[w["initial"]]-w["keep"][w["initial"]]
                selected_states += len(H)
                for i, action in enumerate(chosen):
                    a = int(action)
                    q = w["term"][i][a] if a in (0, 4, 5) else sum(
                        (p*(w["keep"][j]-fee) for p, j, fee in w["edge"][i][a-1]), F(0))
                    selected_negative_A += int(q < w["keep"][i])
                worlds.append(w)
            expected_events.sort()
            assert source_rows == selected_states == 59256
            with np.load(root/"result/ALL_EVENTS.private.npz", allow_pickle=False) as a:
                actual_events = [(int(k), int(w), int(s)) for k, w, s in zip(a["key"], a["world"], a["state"])]
            assert actual_events == expected_events
            assert len(actual_events) == result["state_switch_events"] == 9522
            assert selected_root_sum/128 == F(result["best_mean_root_gain_exact"])
            assert selected_negative_A == result["negative_KEEP_advantage_states"]
            phase["phase"] = "independent_full_DP_at_every_cell"
            rows_checked, value_checks, best, feasible = 0, 0, F(0), []
            coverage = (out/"EXCLUSION_COVERAGE.private.jsonl").open("x")

            def check_cell(row, low, high):
                nonlocal rows_checked, value_checks, best
                assert row["lower_key"] == low and row["upper_key"] == high
                negative = sum(w["negative"] for w in worlds)
                gain = sum((w["root_gain"] for w in worlds), F(0))
                assert row["negative_full_value_states"] == negative
                assert F(row["root_gain_sum_exact"]) == gain
                proof = {"lower_key": low, "upper_key": high}
                if negative:
                    ordinal = next(i for i, w in enumerate(worlds) if w["negative"])
                    w = worlds[ordinal]
                    s = next(i for i, (v, base) in enumerate(zip(w["current"], w["keep"])) if v < base)
                    proof.update(kind="NEGATIVE_FULL_VALUE_WITNESS", world=ordinal, state=s,
                        exact_value_difference=str(w["current"][s]-w["keep"][s]))
                else:
                    assert gain >= 0
                    best = max(best, gain)
                    item = {"lower_key": low, "upper_key": high, "root_gain_sum_exact": str(gain),
                        "changed_actions": sum(int(np.sum(w["actions"] != w["keep_actions"])) for w in worlds),
                        "strictly_positive_full_value_states": sum(sum(v > base for v, base in
                            zip(w["current"], w["keep"])) for w in worlds)}
                    feasible.append(item)
                    proof.update(kind="ALL_STATE_NONINFERIOR", **item)
                coverage.write(json.dumps(proof, separators=(",", ":"))+"\n")
                rows_checked += 1
                phase["cells"] = rows_checked

            with (root/"result/INTERVALS.private.jsonl").open() as journal:
                row = json.loads(next(journal))
                check_cell(row, lower, expected_events[0][0]-1 if expected_events else upper)
                i = 0
                while i < len(expected_events):
                    if rows_checked % 64 == 0:
                        budget()
                    k, affected = expected_events[i][0], set()
                    j = i
                    while j < len(expected_events) and expected_events[j][0] == k:
                        _, ordinal, state = expected_events[j]
                        assert worlds[ordinal]["actions"][state] != 2
                        worlds[ordinal]["actions"][state] = 2
                        affected.add(ordinal)
                        j += 1
                    for ordinal in sorted(affected):
                        w = worlds[ordinal]
                        w["current"] = dp(w, w["actions"])
                        w["negative"] = sum(v < keep for v, keep in zip(w["current"], w["keep"]))
                        w["root_gain"] = w["current"][w["initial"]]-w["keep"][w["initial"]]
                        phase["full_DP_passes"] += 1
                        value_checks += w["n"]
                    high = expected_events[j][0]-1 if j < len(expected_events) else upper
                    check_cell(json.loads(next(journal)), k, high)
                    i = j
                    if rows_checked % 1024 == 0:
                        coverage.flush()
                        os.fsync(coverage.fileno())
                        print(json.dumps({"cells": rows_checked, "full_DP_passes": phase["full_DP_passes"],
                            "cpu_seconds": time.process_time()-start}), flush=True)
                assert next(journal, None) is None
            assert rows_checked == result["policy_intervals"] == 8499
            assert len(feasible) == result["feasible_noninferior_intervals"] == 2
            assert sum(F(r["root_gain_sum_exact"]) > 0 for r in feasible) == 0
            assert best/128 == F(result["best_mean_root_gain_exact"]) == 0
            assert selected_model == model  # The chosen zero-edit endpoint is KEEP.
            write(out/"FEASIBLE_CELLS.private.json", feasible)
            summary = {"status": "COMPLETE_INDEPENDENT_ALL_CELL_EXACT_EXCLUSION_PASS",
                "worlds": 128, "states": 59256, "all_finite_admissible_bias_words_covered": True,
                "policy_cells": rows_checked, "negative_full_value_witness_cells": rows_checked-len(feasible),
                "all_state_noninferior_cells": len(feasible), "positive_root_gain_cells": 0,
                "independent_full_DP_passes": phase["full_DP_passes"],
                "state_value_recomputations_during_cell_scan": value_checks,
                "source_hidden_rows_reconstructed_again": source_rows,
                "actual_threshold_and_predecessor_READ_words": threshold_words,
                "best_mean_root_gain_exact": "0", "selected_model_fieldwise_equal_KEEP": True,
                "feasible_cell_changed_action_counts": [r["changed_actions"] for r in feasible],
                "feasible_cell_positive_full_value_counts": [r["strictly_positive_full_value_states"] for r in feasible],
                "incremental_parent_algorithm_used": False, "new_optimizer_or_parameter_family": False,
                "new_worlds": 0, "new512_accessed": False, "production_adoption": False,
                "source_commit": seal["commit"], "scope": protocol["scope"],
                "cpu_seconds": time.process_time()-start, "wall_seconds": time.monotonic()-wall}
            complete = True
    except BaseException:
        summary = {"status": "INDEPENDENT_READBACK_INCOMPLETE", "phase": phase,
            "error": traceback.format_exc(), "complete_exclusion_claim": False,
            "cpu_seconds": time.process_time()-start, "wall_seconds": time.monotonic()-wall}
    finally:
        if coverage is not None:
            coverage.flush()
            os.fsync(coverage.fileno())
            coverage.close()
        write(out/"RESULT.json", summary)
        manifest = {p.name: {"bytes": p.stat().st_size, "sha256": digest(p.read_bytes())}
                    for p in sorted(out.iterdir()) if p.is_file()}
        write(out/"MANIFEST.json", manifest)
        print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))

"""Exact local and conditional grouped safe-action upper bounds; no optimization."""
from fractions import Fraction as F
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import copy
import gzip
import hashlib
import json
import math
import os
import struct
import sys
import time
import traceback
import zipfile

import numpy as np

TERMINAL = (0, 4, 5)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def write_gzip(path, value):
    raw = (json.dumps(value, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(gzip.compress(raw, compresslevel=6, mtime=0))


def legal_actions(mask):
    return [a for a in range(6) if mask & (1 << a)]


def first_max(row, mask):
    return max(legal_actions(mask), key=lambda a: (row[a], -a))


def reverse_policy(graph, actions):
    n = len(actions)
    values = [None] * n
    for i in sorted(range(n), key=lambda j: (-graph["states"][j]["tick"], j)):
        a = int(actions[i])
        if a in TERMINAL:
            values[i] = F(graph["terminal"][i][a])
        else:
            total = F(0)
            for p, child, fee in graph["edges"][i][a - 1]:
                assert p >= 0 and graph["states"][child]["tick"] == graph["states"][i]["tick"] + 1
                assert values[child] is not None
                total += F(p) * (values[child] - F(fee))
            values[i] = total
    return values


def recursive_policy(graph, actions):
    @lru_cache(None)
    def value(i):
        action = int(actions[i])
        if action in TERMINAL:
            return F(graph["terminal"][i][action])
        terms = []
        for probability, child, charge in graph["edges"][i][action - 1]:
            assert probability >= 0
            assert graph["states"][child]["tick"] == graph["states"][i]["tick"] + 1
            terms.append(F(probability) * (value(child) - F(charge)))
        return sum(terms, F(0))
    return [value(i) for i in range(len(actions))]


def action_value(graph, i, action, values):
    if action in TERMINAL:
        return F(graph["terminal"][i][action])
    return sum(
        (F(p) * (values[child] - F(fee)) for p, child, fee in graph["edges"][i][action - 1]),
        F(0),
    )


def reverse_upper(graph, masks):
    values = [None] * len(masks)
    actions = [None] * len(masks)
    for i in sorted(range(len(masks)), key=lambda j: (-graph["states"][j]["tick"], j)):
        available = legal_actions(int(masks[i]))
        assert available
        choices = [(action_value(graph, i, a, values), -a) for a in available]
        winner = max(choices)
        values[i], actions[i] = winner[0], -winner[1]
    return values, actions


def recursive_upper(graph, masks):
    @lru_cache(None)
    def value(i):
        candidates = []
        for action in legal_actions(int(masks[i])):
            if action in TERMINAL:
                result = F(graph["terminal"][i][action])
            else:
                result = F(0)
                for probability, child, charge in graph["edges"][i][action - 1]:
                    assert graph["states"][child]["tick"] > graph["states"][i]["tick"]
                    result += F(probability) * (value(child) - F(charge))
            candidates.append(result)
        assert candidates
        return max(candidates)
    return [value(i) for i in range(len(masks))]


def main(root):
    cpu0, wall0 = time.process_time(), time.monotonic()
    out = root / "result"
    out.mkdir(exist_ok=False)
    (out / "worlds").mkdir()
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    counters = {
        "new_solver_calls": 0, "new_neural_forwards": 0, "new_worlds": 0,
        "new512_accessed": False, "baseline_reverse_DPs": 0, "baseline_recursive_DPs": 0,
        "baseline_equalities": 0, "archived_exact_baseline_equalities": 0,
        "upper_reverse_DPs": 0, "upper_recursive_DPs": 0, "upper_equalities": 0,
        "exact_action_advantages": 0, "states": 0, "worlds": 0,
    }
    final = None

    def budget():
        if time.process_time() - cpu0 > 120 or time.monotonic() - wall0 > 600:
            raise TimeoutError("fixed structural diagnostic budget")

    def checked(path, expected):
        raw = path.read_bytes()
        assert digest(raw) == expected, str(path)
        return raw

    try:
        assert np.__version__ == protocol["runtime"]["numpy"] == "2.1.3"
        seal = json.loads((root / "SOURCE_SEAL.json").read_text())
        for name, item in seal["files"].items():
            checked(root / name, item["sha256"])
        base = root.parent
        pins = protocol["inputs"]
        provenance = json.loads((base / "INPUT_PROVENANCE.private.json").read_text())
        archive_path = Path(provenance["archive_path"])
        assert archive_path.stat().st_size == pins["archive_bytes"]
        with archive_path.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == pins["archive_sha256"]
        packet_path = base / "confidence_gauge_evidence_v1/bundle_v1/Hepta_Confidence_Gauge_Four_Arm_Actual_Words_20261201.zip"
        with packet_path.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == pins["gauge_packet_sha256"]
        candidate_raw = checked(
            base / "result/ALL_CORRECT_TERMINAL/PROPOSED_B49.MODEL.json.gz",
            pins["fixed_B_gzip_sha256"],
        )
        candidate = json.loads(gzip.decompress(candidate_raw))
        worlds, groups, group_lookup = [], [], {}
        source_rows, local_empty_rows = [], []
        with zipfile.ZipFile(archive_path) as archive, zipfile.ZipFile(packet_path) as packet:
            old_packed = archive.read("repair/candidates/KEEP.MODEL.json.gz")
            assert digest(old_packed) == pins["KEEP_gzip_sha256"]
            old_model = json.loads(gzip.decompress(old_packed))
            restored = copy.deepcopy(candidate)
            restored["network"]["w2"][3] = old_model["network"]["w2"][3]
            restored["network"]["b2"][3] = old_model["network"]["b2"][3]
            assert restored == old_model
            for key in ("w1", "b1"):
                assert np.asarray(old_model["network"][key]).tobytes() == np.asarray(candidate["network"][key]).tobytes()
            assert np.asarray(old_model["network"]["w2"])[:3].tobytes() == np.asarray(candidate["network"]["w2"])[:3].tobytes()
            assert np.asarray(old_model["network"]["b2"])[:3].tobytes() == np.asarray(candidate["network"]["b2"])[:3].tobytes()
            q0 = np.c_[np.asarray(old_model["network"]["w2"])[:3], np.asarray(old_model["network"]["b2"])[:3]].ravel()
            b0 = list(old_model["network"]["w2"][3]) + [old_model["network"]["b2"][3]]
            b1 = list(candidate["network"]["w2"][3]) + [candidate["network"]["b2"][3]]
            radius2 = sum((F(float(q)) ** 2 for q in q0), F(0)) / 4
            b_delta2 = sum(((F(float(x)) - F(float(y))) ** 2 for x, y in zip(b1, b0)), F(0))
            remaining2 = radius2 - b_delta2
            assert remaining2 > 0
            observations = [json.loads(x) for x in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            assert len(observations) == 128
            for ordinal, observation in enumerate(observations):
                budget()
                prefix = f"repair/confirmation/world_{ordinal:03}/"
                graph_raw = gzip.decompress(archive.read(prefix + "graph.private.json.gz"))
                assert digest(graph_raw) == observation["graph_sha256"]
                graph = json.loads(graph_raw)
                array_raw = archive.read(prefix + "arrays.private.npz")
                with np.load(BytesIO(array_raw), allow_pickle=False) as arrays:
                    hidden = arrays["hidden"].copy()
                    old_actions = arrays["KEEP_actions"].copy()
                    old_scores = arrays["KEEP_scores"].copy()
                composition_name = f"experiment/result/worlds/world_{ordinal:03}/COMPOSITION.private.npz"
                composition_raw = packet.read(composition_name)
                with np.load(BytesIO(composition_raw), allow_pickle=False) as arrays:
                    assert arrays["KEEP_scores"].tobytes() == old_scores.tobytes()
                    assert arrays["KEEP_actions"].tobytes() == old_actions.tobytes()
                    new_terminal = arrays["B_ONLY_scores"][:, 4:].copy()
                n = len(graph["states"])
                assert hidden.shape == (n, 49) and hidden.dtype == np.dtype("float64")
                assert np.isfinite(hidden).all() and (np.abs(hidden) <= 1).all()
                assert np.array_equal(hidden[:, -1], np.ones(n))
                assert old_scores.shape == (n, 6) and new_terminal.shape == (n, 2)
                assert np.isfinite(old_scores).all() and np.isfinite(new_terminal).all()
                masks = np.asarray([sum(1 << a for a in range(6) if row[a]) for row in graph["masks"]], dtype=np.uint8)
                assert all(mask & 49 == 49 for mask in masks)
                assert np.array_equal(np.asarray([first_max(row, int(mask)) for row, mask in zip(old_scores, masks)]), old_actions)
                baseline = reverse_policy(graph, old_actions)
                independently = recursive_policy(graph, old_actions)
                assert baseline == independently
                counters["baseline_reverse_DPs"] += 1
                counters["baseline_recursive_DPs"] += 1
                counters["baseline_equalities"] += n
                archived = json.loads(gzip.decompress(packet.read(f"experiment/result/worlds/world_{ordinal:03}/RAW_VALUES.private.json.gz")))
                assert baseline == [F(x) for x in archived["KEEP"]]
                counters["archived_exact_baseline_equalities"] += n
                safe, effective, local, group_ids = [], [], [], []
                for i in range(n):
                    mask = int(masks[i])
                    advantages = {a: action_value(graph, i, a, baseline) - baseline[i] for a in legal_actions(mask)}
                    counters["exact_action_advantages"] += len(advantages)
                    assert advantages[int(old_actions[i])] == 0
                    safe_mask = sum(1 << a for a, advantage in advantages.items() if advantage >= 0)
                    terminal_scores = {0: 0.0, 4: float(new_terminal[i, 0]), 5: float(new_terminal[i, 1])}
                    fixed_action = max(TERMINAL, key=lambda a: (terminal_scores[a], -a))
                    effective_mask = (mask & 14) | (1 << fixed_action)
                    local_mask = safe_mask & effective_mask
                    row_bits = hidden[i].astype("<f8", copy=False).tobytes()
                    key = row_bits + bytes([mask])
                    group_id = group_lookup.get(key)
                    if group_id is None:
                        group_id = len(groups)
                        group_lookup[key] = group_id
                        groups.append({
                            "id": group_id, "key_sha256": digest(key), "members": [],
                            "raw_safe_intersection": 63, "effective_safe_intersection": 63,
                            "old_actions": set(), "first_old_scores": old_scores[i].tobytes(),
                            "first_new_terminal": new_terminal[i].tobytes(),
                            "old_score_word_mismatches": 0, "new_terminal_word_mismatches": 0,
                        })
                    group = groups[group_id]
                    group["members"].append([ordinal, i])
                    group["raw_safe_intersection"] &= safe_mask
                    group["effective_safe_intersection"] &= local_mask
                    group["old_actions"].add(int(old_actions[i]))
                    group["old_score_word_mismatches"] += old_scores[i].tobytes() != group["first_old_scores"]
                    group["new_terminal_word_mismatches"] += new_terminal[i].tobytes() != group["first_new_terminal"]
                    if not local_mask:
                        local_empty_rows.append({
                            "world": ordinal, "state": i, "legal_mask": mask,
                            "safe_mask": safe_mask, "effective_mask": effective_mask,
                            "fixed_winner": fixed_action, "advantage_exact": {str(a): str(v) for a, v in advantages.items()},
                            "new_terminal_hex": [float(x).hex() for x in new_terminal[i]],
                            "hidden_hex": [float(x).hex() for x in hidden[i]],
                            "state_object": graph["states"][i],
                        })
                    safe.append(safe_mask)
                    effective.append(effective_mask)
                    local.append(local_mask)
                    group_ids.append(group_id)
                worlds.append({
                    "ordinal": ordinal, "domain": observation["domain"], "graph": graph,
                    "baseline": baseline, "old_actions": old_actions,
                    "safe": safe, "effective": effective, "local": local, "group_ids": group_ids,
                    "new_terminal": new_terminal,
                })
                source_rows.append({
                    "ordinal": ordinal, "domain": observation["domain"], "states": n,
                    "graph_sha256": digest(graph_raw), "arrays_sha256": digest(array_raw),
                    "hidden_word_sha256": digest(hidden.tobytes()),
                    "observation_hidden_sha256": observation["hidden_sha256"],
                    "gauge_composition_sha256": digest(composition_raw),
                })
                counters["states"] += n
                counters["worlds"] += 1
            assert counters["states"] == 59256 and counters["worlds"] == 128
            raw_empty_groups = [g["id"] for g in groups if not g["raw_safe_intersection"]]
            effective_empty_groups = [g["id"] for g in groups if not g["effective_safe_intersection"]]
            group_witnesses = []
            for group_id in effective_empty_groups:
                group = groups[group_id]
                members = []
                for ordinal, i in group["members"]:
                    world = worlds[ordinal]
                    graph = world["graph"]
                    members.append({
                        "world": ordinal, "state": i, "state_object": graph["states"][i],
                        "safe_mask": world["safe"][i], "effective_mask": world["effective"][i],
                        "local_mask": world["local"][i],
                        "new_terminal_hex": [float(x).hex() for x in world["new_terminal"][i]],
                        "advantage_exact": {str(a): str(action_value(graph, i, a, world["baseline"]) - world["baseline"][i])
                                            for a in legal_actions(sum(1 << a for a, yes in enumerate(graph["masks"][i]) if yes))},
                    })
                first_world, first_state = group["members"][0]
                with np.load(BytesIO(archive.read(f"repair/confirmation/world_{first_world:03}/arrays.private.npz")), allow_pickle=False) as arrays:
                    hidden_hex = [float(x).hex() for x in arrays["hidden"][first_state]]
                group_witnesses.append({"group": group_id, "key_sha256": group["key_sha256"], "hidden_hex": hidden_hex, "members": members})
            group_records = []
            for group in groups:
                group_records.append({k: sorted(v) if isinstance(v, set) else v for k, v in group.items()
                                      if k not in ("first_old_scores", "first_new_terminal")})
            write_gzip(out / "GROUPS.private.json.gz", group_records)
            write_gzip(out / "EMPTY_GROUP_WITNESSES.private.json.gz", group_witnesses)
            write_json(out / "LOCAL_EMPTY_WITNESSES.private.json", local_empty_rows)
            reports = []
            available = {
                "LOCAL_EFFECTIVE_SAFE": not local_empty_rows,
                "GROUP_EFFECTIVE_SAFE_CONDITIONAL": not effective_empty_groups,
            }
            for world in worlds:
                budget()
                graph = world["graph"]
                ordinal = world["ordinal"]
                n = len(world["local"])
                group_masks = [groups[i]["effective_safe_intersection"] for i in world["group_ids"]]
                all_masks = {"LOCAL_EFFECTIVE_SAFE": world["local"], "GROUP_EFFECTIVE_SAFE_CONDITIONAL": group_masks}
                values_record = {"KEEP": [str(x) for x in world["baseline"]]}
                np.savez_compressed(
                    out / "worlds" / f"world_{ordinal:03}.MASKS.private.npz",
                    safe=np.asarray(world["safe"], dtype=np.uint8),
                    effective=np.asarray(world["effective"], dtype=np.uint8),
                    local=np.asarray(world["local"], dtype=np.uint8),
                    group=np.asarray(group_masks, dtype=np.uint8),
                    group_ids=np.asarray(world["group_ids"], dtype=np.int64),
                )
                for family, selected_masks in all_masks.items():
                    if not available[family]:
                        continue
                    upper, selected = reverse_upper(graph, selected_masks)
                    independent_upper = recursive_upper(graph, selected_masks)
                    assert upper == independent_upper
                    assert all(v >= b for v, b in zip(upper, world["baseline"]))
                    counters["upper_reverse_DPs"] += 1
                    counters["upper_recursive_DPs"] += 1
                    counters["upper_equalities"] += n
                    root_gain = upper[graph["initial"]] - world["baseline"][graph["initial"]]
                    reports.append({
                        "world": ordinal, "domain": world["domain"], "family": family,
                        "root_gain_exact": str(root_gain), "root_gain": float(root_gain),
                        "positive_upper_states": sum(v > b for v, b in zip(upper, world["baseline"])),
                        "selected_relaxed_actions": selected,
                    })
                    values_record[family] = [str(x) for x in upper]
                write_gzip(out / "worlds" / f"world_{ordinal:03}.VALUES.private.json.gz", values_record)
            write_gzip(out / "UPPER_PER_WORLD.private.json.gz", reports)
            means = []
            tau = F(1, 2 ** 20)
            for family in available:
                for domain in ("IID", "OOD", "POOLED"):
                    rows = [r for r in reports if r["family"] == family and (domain == "POOLED" or r["domain"] == domain)]
                    if rows:
                        mean = sum((F(r["root_gain_exact"]) for r in rows), F(0)) / len(rows)
                        means.append({
                            "family": family, "domain": domain, "worlds": len(rows),
                            "mean_upper_exact": str(mean), "mean_upper": float(mean),
                            "excludes_mean_gain_above_tau": mean <= tau,
                            "scope": "CURRENT_BATCH_FAMILY_UNCONDITIONAL" if family == "LOCAL_EFFECTIVE_SAFE" else "STATELESS_FIXED_REDUCTION_DECODER_CONDITIONAL",
                            "positive_upper_is_feasibility_proof": False,
                        })
            write_json(out / "INPUT_LINEAGE.private.json", {
                "pins": pins, "source_commit": seal["commit"], "worlds": source_rows,
                "remaining_Q_radius_squared_exact": str(remaining2),
                "remaining_Q_radius_approx": math.sqrt(float(remaining2)),
                "B_delta_squared_exact": str(b_delta2), "total_radius_squared_exact": str(radius2),
            })
            final = {
                "status": "COMPLETE_ZERO_SOLVER_STRUCTURAL_UPPER_DIAGNOSTIC",
                "source_commit": seal["commit"], "means": means, "counts": counters,
                "groups": len(groups),
                "duplicate_groups": sum(len(g["members"]) > 1 for g in groups),
                "largest_group": max(len(g["members"]) for g in groups),
                "raw_safe_empty_groups": len(raw_empty_groups),
                "fixed_B_effective_empty_groups": len(effective_empty_groups),
                "local_empty_states": len(local_empty_rows),
                "groups_with_different_captured_KEEP_actions": sum(len(g["old_actions"]) > 1 for g in groups),
                "captured_old_score_word_mismatches": sum(g["old_score_word_mismatches"] for g in groups),
                "captured_new_terminal_word_mismatches": sum(g["new_terminal_word_mismatches"] for g in groups),
                "conditional_group_scope": protocol["group_scope"],
                "exact_raw_advantages_only": True,
                "normalized_probability_analysis_executed": False,
                "online_call_cost_analysis_executed": False,
                "new_candidate": False, "production_adoption": False,
                "cpu_seconds": time.process_time() - cpu0, "wall_seconds": time.monotonic() - wall0,
                "numpy": np.__version__,
            }
    except BaseException:
        final = {"status": "STRUCTURAL_DIAGNOSTIC_FAILED_OR_INCOMPLETE",
                 "error": traceback.format_exc(), "counts": counters,
                 "cpu_seconds": time.process_time() - cpu0, "wall_seconds": time.monotonic() - wall0,
                 "new_candidate": False, "production_adoption": False}
    finally:
        write_json(out / "RESULT.json", final)
        manifest = {str(p.relative_to(out)): {"bytes": p.stat().st_size, "sha256": digest(p.read_bytes())}
                    for p in sorted(out.rglob("*")) if p.is_file()}
        write_json(out / "MANIFEST.json", manifest)
        print(json.dumps(final, allow_nan=False), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))

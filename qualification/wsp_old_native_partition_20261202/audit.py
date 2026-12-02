"""Exact old/native H49-plus-mask partition audit of frozen traces only."""
import time
_CPU0 = time.process_time()
_WALL0 = time.monotonic()
from io import BytesIO
from pathlib import Path
import ast
import gzip
import hashlib
import json
import math
import os
import struct
import sys
import traceback
import zipfile
import numpy as np
_IMPORT_CPU = time.process_time() - _CPU0
_IMPORT_WALL = time.monotonic() - _WALL0


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, obj):
    raw = (json.dumps(obj, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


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


def main(root):
    protocol_raw = (root / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    seal = json.loads((root / "SOURCE_SEAL.json").read_bytes())
    for name, pin in seal["files"].items():
        raw = (root / name).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"]
    assert seal["files"]["PROTOCOL.json"]["sha256"] == sha(protocol_raw)
    out = root / "result"
    out.mkdir(exist_ok=False)
    reads, worlds = [], []
    final = None
    phase = "input_admission"

    def budget():
        if time.process_time() - _CPU0 > protocol["resources"]["cpu_seconds"]:
            raise TimeoutError("Frozen partition CPU limit")
        if time.monotonic() - _WALL0 > protocol["resources"]["wall_seconds"]:
            raise TimeoutError("Frozen partition wall limit")

    def checked(path, pin):
        raw = path.read_bytes()
        assert sha(raw) == pin["sha256"], str(path)
        if "bytes" in pin:
            assert len(raw) == pin["bytes"], str(path)
        reads.append({"path": str(path), "bytes": len(raw), "sha256": sha(raw)})
        return raw

    try:
        assert np.__version__ == protocol["numpy_version"]
        pinned = {name: checked(root.parent / name, pin) for name, pin in protocol["artifact_pins"].items()}
        native_root = root.parent / "native_confidence_gauge_v1"
        execution = native_root / "execution_v1"
        manifest = json.loads(pinned["native_confidence_gauge_v1/execution_v1/MANIFEST.json"])
        lineage = json.loads(pinned["native_confidence_gauge_v1/execution_v1/INPUT_LINEAGE.private.json"])
        native_result = json.loads(pinned["native_confidence_gauge_v1/execution_v1/RESULT.json"])
        source = pinned["native_confidence_gauge_v1/audit.py"].decode()
        source_node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == "state_key")
        own_node = next(n for n in ast.parse((root / "audit.py").read_text()).body if isinstance(n, ast.FunctionDef) and n.name == "state_key")
        assert ast.dump(source_node, include_attributes=False) == ast.dump(own_node, include_attributes=False)
        for name in ("INPUT_LINEAGE.private.json", "RESULT.json"):
            assert manifest[name] == protocol["artifact_pins"]["native_confidence_gauge_v1/execution_v1/" + name]
        assert native_result["status"] == protocol["expected_native_result_status"]
        assert len(lineage["worlds"]) == 128
        provenance = json.loads(pinned["INPUT_PROVENANCE.private.json"])
        archive_path = Path(provenance["archive_path"])
        assert archive_path.stat().st_size == protocol["old_archive"]["bytes"]
        with archive_path.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == protocol["old_archive"]["sha256"]
        reads.append({"path": str(archive_path), **protocol["old_archive"]})
        old_key_to_id, native_key_to_id = {}, {}
        old_keys, native_keys, old_members, native_members = [], [], [], []
        assignments = []
        offset, equal_feature_rows, total_native_bytes = 0, 0, 0
        phase = "semantic_state_join_and_exact_partition"
        with zipfile.ZipFile(archive_path) as archive:
            observations = [json.loads(line) for line in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            assert len(observations) == 128
            for ordinal, observation in enumerate(observations):
                budget()
                assert observation["ordinal"] == lineage["worlds"][ordinal]["ordinal"] == ordinal
                prefix = f"repair/confirmation/world_{ordinal:03}/"
                graph_raw = gzip.decompress(archive.read(prefix + "graph.private.json.gz"))
                assert len(graph_raw) <= protocol["resources"]["maximum_graph_bytes_per_world"]
                assert sha(graph_raw) == observation["graph_sha256"] == lineage["worlds"][ordinal]["graph_sha256"]
                graph = json.loads(graph_raw)
                array_raw = archive.read(prefix + "arrays.private.npz")
                with np.load(BytesIO(array_raw), allow_pickle=False) as arrays:
                    hidden = np.asarray(arrays["hidden"], dtype="<f8").copy()
                count = len(graph["states"])
                assert hidden.shape == (count, 49) and count == lineage["worlds"][ordinal]["states"]
                assert np.isfinite(hidden).all() and np.all(hidden[:, -1] == 1.)
                key_to_index = {state_key(state): i for i, state in enumerate(graph["states"])}
                assert len(key_to_index) == count
                name = f"native/world_{ordinal:03}.json"
                pin = manifest[name]
                assert pin["bytes"] <= protocol["resources"]["maximum_native_bytes_per_world"]
                total_native_bytes += pin["bytes"]
                assert total_native_bytes <= protocol["resources"]["maximum_native_bytes_total"]
                native_raw = checked(execution / name, pin)
                native = json.loads(native_raw)
                assert native["implementation_sha256"] == protocol["native_implementation_sha256"]
                assert native["checkpoint_sha256"] == lineage["original_checkpoint_sha256"]
                assert native["candidate_checkpoint_sha256"] == lineage["B_candidate_checkpoint_sha256"]
                assert native["base_sha256"] == lineage["base_sha256"]
                assert native["neutral_sha256"] == lineage["neutral_sha256"]
                assert native["public_sha256"] == [lineage["worlds"][ordinal]["public_sha256"]]
                assert native["external_state_graph_accepted"] is False
                assert native["external_hidden_or_scores_accepted"] is False
                assert len(native["rows"]) == count
                reordered = [None] * count
                for native_index, row in enumerate(native["rows"]):
                    state_bytes = bytes.fromhex(row["state_key_hex"])
                    assert sha(state_bytes) == row["state_sha256"]
                    key = state_key(row["state"])
                    assert key == state_key(json.loads(state_bytes))
                    assert key in key_to_index
                    old_index = key_to_index[key]
                    assert reordered[old_index] is None, "Duplicate native semantic state"
                    assert len(row["legal"]) == 6 and all(isinstance(x, bool) for x in row["legal"])
                    assert row["legal"] == graph["masks"][old_index]
                    h_raw = bytes.fromhex(row["hidden_f64_le_hex"])
                    assert len(h_raw) == 49 * 8 and h_raw[-8:] == struct.pack("<d", 1.)
                    assert np.isfinite(np.frombuffer(h_raw, dtype="<f8")).all()
                    reordered[old_index] = (native_index, h_raw, row["legal"], row["state_sha256"])
                assert all(row is not None for row in reordered)
                for old_index, (native_index, native_h, legal, state_digest) in enumerate(reordered):
                    if old_index % 256 == 0:
                        budget()
                    mask = sum(1 << a for a, yes in enumerate(legal) if yes)
                    assert mask != 0
                    old_h = hidden[old_index].tobytes()
                    # Preserve signed zero and every other word. Append one exact legal-mask byte.
                    old_key = old_h + bytes([mask])
                    native_key = native_h + bytes([mask])
                    assert len(old_key) == len(native_key) == 393
                    if old_key not in old_key_to_id:
                        old_key_to_id[old_key] = len(old_keys)
                        old_keys.append(old_key)
                        old_members.append([])
                    if native_key not in native_key_to_id:
                        native_key_to_id[native_key] = len(native_keys)
                        native_keys.append(native_key)
                        native_members.append([])
                    old_id, native_id = old_key_to_id[old_key], native_key_to_id[native_key]
                    global_state = offset + old_index
                    old_members[old_id].append(global_state)
                    native_members[native_id].append(global_state)
                    assignments.append((ordinal, old_index, native_index, old_id, native_id, mask))
                    equal_feature_rows += old_h == native_h
                worlds.append({"ordinal": ordinal, "domain": observation["domain"],
                               "start": offset, "end": offset + count, "states": count,
                               "state_coverage_complete": True, "legal_masks_equal": True,
                               "graph_sha256": sha(graph_raw), "archive_arrays_sha256": sha(array_raw),
                               "native_audit_sha256": sha(native_raw)})
                offset += count
        assert offset == 59256 and len(assignments) == offset
        assert len(old_keys) == 52226
        assert sum(len(m) > 1 for m in old_members) == 6449 and max(map(len, old_members)) == 4
        phase = "complete_partition_relation"
        table = np.asarray(assignments, dtype=np.uint32)
        assert table.shape == (59256, 6)
        relations = {}
        for global_state, row in enumerate(table):
            pair = (int(row[3]), int(row[4]))
            if pair not in relations:
                relations[pair] = [0, global_state]
            relations[pair][0] += 1
        old_degree = np.zeros(len(old_keys), dtype=np.uint32)
        native_degree = np.zeros(len(native_keys), dtype=np.uint32)
        edge_rows = []
        for (old_id, native_id), (count, first_state) in sorted(relations.items()):
            old_degree[old_id] += 1
            native_degree[native_id] += 1
            edge_rows.append((old_id, native_id, count, first_state))
        old_split_ids = list(map(int, np.flatnonzero(old_degree > 1)))
        native_merge_ids = list(map(int, np.flatnonzero(native_degree > 1)))
        witnesses = {
            "old_groups_split_by_native": [
                {"old_group": group, "all_global_states": old_members[group],
                 "native_groups": sorted({int(table[s, 4]) for s in old_members[group]})}
                for group in old_split_ids],
            "native_groups_merge_distinct_old": [
                {"native_group": group, "all_global_states": native_members[group],
                 "old_groups": sorted({int(table[s, 3]) for s in native_members[group]})}
                for group in native_merge_ids],
            "full_feature_words_are_in_PARTITION_KEYS": True,
            "full_state_correspondence_is_in_STATE_PARTITIONS": True,
            "witness_truncation": False,
        }
        np.savez_compressed(out / "STATE_PARTITIONS.private.npz", assignments=table,
                            columns=np.asarray(["world", "old_state", "native_state", "old_group", "native_group", "legal_mask"]))
        np.savez_compressed(out / "PARTITION_KEYS.private.npz",
                            old_keys=np.frombuffer(b"".join(old_keys), dtype=np.uint8).reshape(-1, 393),
                            native_keys=np.frombuffer(b"".join(native_keys), dtype=np.uint8).reshape(-1, 393))
        np.savez_compressed(out / "RELATION_EDGES.private.npz", rows=np.asarray(edge_rows, dtype=np.uint32),
                            columns=np.asarray(["old_group", "native_group", "state_count", "first_global_state"]),
                            old_degree=old_degree, native_degree=native_degree)
        compressed = gzip.compress((json.dumps(witnesses, separators=(",", ":"), allow_nan=False) + "\n").encode(), mtime=0)
        with (out / "SPLIT_MERGE_WITNESSES.private.json.gz").open("xb") as stream:
            stream.write(compressed)
            stream.flush()
            os.fsync(stream.fileno())
        write(out / "WORLD_LINEAGE.private.json", worlds)
        budget()
        output_bytes = sum(path.stat().st_size for path in out.iterdir() if path.is_file())
        assert output_bytes <= protocol["resources"]["maximum_output_bytes"]
        final = {
            "schema": protocol["schema"], "status": "COMPLETE_EXACT_PARTITION_AUDIT",
            "worlds": 128, "states": 59256, "state_coverage_complete": True, "legal_mask_parity": True,
            "old_groups": len(old_keys), "native_groups": len(native_keys),
            "old_duplicate_groups": sum(len(m) > 1 for m in old_members),
            "native_duplicate_groups": sum(len(m) > 1 for m in native_members),
            "old_largest_group": max(map(len, old_members)), "native_largest_group": max(map(len, native_members)),
            "old_groups_split_by_native": len(old_split_ids),
            "states_in_old_split_groups": sum(len(old_members[i]) for i in old_split_ids),
            "native_groups_merging_distinct_old": len(native_merge_ids),
            "states_in_native_merge_groups": sum(len(native_members[i]) for i in native_merge_ids),
            "relation_edges": len(edge_rows),
            "same_equivalence_partition": not old_split_ids and not native_merge_ids,
            "old_H49_word_identical_to_native_rows": equal_feature_rows,
            "old_H49_word_different_from_native_rows": 59256 - equal_feature_rows,
            "word_parity_not_inferred_from_partition_parity": True,
            "conditional_same_task_labels_only": {
                "old_group_relaxation_applies_to_native_stateless_decoder": not old_split_ids,
                "any_old_finite_lookup_can_lift_to_native_partition": not native_merge_ids,
                "neither_claim_transfers_linear_readout_realizability_or_exact_certificate_coefficients": True,
                "neither_claim_identifies_raw_and_native_normalized_physical_laws": True,
            },
            "counts": {"new_neural_backend_forwards": 0, "new_readout_evaluations": 0, "new_Bellman_DPs": 0,
                       "optimizer_calls": 0, "new_worlds": 0, "fresh512_accessed": False, "final1024_accessed": False,
                       "checkpoint_candidates": 0, "archive_state_rows_joined": 59256},
            "scope": protocol["scope"], "output_bytes_before_receipts": output_bytes,
        }
    except BaseException:
        final = {"status": "FAILED_PREFIX_PRESERVED", "phase": phase, "error": traceback.format_exc(),
                 "new_neural_backend_forwards": 0, "optimizer_calls": 0, "new_worlds": 0}
    finally:
        assert final is not None
        final["cost"] = {"imports_cpu_seconds": _IMPORT_CPU, "imports_wall_seconds": _IMPORT_WALL,
                         "whole_cpu_seconds_through_audit": time.process_time() - _CPU0,
                         "whole_wall_seconds_through_audit": time.monotonic() - _WALL0}
        final["source_protocol_sha256"] = sha(protocol_raw)
        final["production_adoption"] = False
        write(out / "INPUT_ATTESTATION.private.json", reads)
        write(out / "RESULT.json", final)
        manifest = {path.name: {"bytes": path.stat().st_size, "sha256": sha(path.read_bytes())}
                    for path in sorted(out.iterdir()) if path.is_file()}
        write(out / "MANIFEST.json", manifest)
        print(json.dumps(final, allow_nan=False), flush=True)
    return int(final["status"] == "FAILED_PREFIX_PRESERVED")


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))

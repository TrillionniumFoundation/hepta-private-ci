#!/usr/bin/env python3
"""Export already exposed paired episodes; never call a teacher or draw seeds."""

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from native_inference_port import Q, write_new

SELECTED_SHA256 = "502802229dc91dea708ae1c48a84ff92025a91cdb4fe2c24c23966c5753fe31d"
ENCODER = "41e31e901838e721004add6c034a9c7f210ba8ba35a0b88f2f27b619312f26dc"


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def read(path, sources, lines=False):
    path = Path(path)
    data = path.read_bytes()
    sources[str(path)] = hashlib.sha256(data).hexdigest()
    return [json.loads(line) for line in data.splitlines() if line.strip()] if lines else json.loads(data)


def unique(rows, key):
    result = {}
    for row in rows:
        identity = key(row)
        if identity in result:
            raise ValueError("duplicate source identity: " + str(identity))
        result[identity] = row
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--selected", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    sources = {}
    selected = read(args.selected / "SELECTED_HEADS.json", sources)
    if (sources[str(args.selected / "SELECTED_HEADS.json")] != SELECTED_SHA256
            or selected["expert_order"] != ["A", "B"] or selected["final_seeds_drawn"]):
        raise ValueError("selected expert freeze changed")
    identity = read(args.selected / "ENCODER_IDENTITY.json", sources)
    cache_identity = read(args.cache / "IDENTITY.json", sources)
    if (identity["encoder_digest"] != ENCODER or digest(identity["identity"]) != ENCODER
            or identity["identity"]["cache_profile"] != cache_identity):
        raise ValueError("actual encoder/cache identity differs")
    heads = {}
    for name in ("A", "B", "pooled", "BP"):
        entry = selected["heads"][name]
        if Path(entry["file"]).name != entry["file"]:
            raise ValueError("head file must be a direct child")
        head = read(args.selected / entry["file"], sources)
        claimed = head.pop("content_digest")
        if digest(head) != claimed or claimed != entry["content_digest"] or head["encoder_digest"] != ENCODER:
            raise ValueError("selected head content identity differs")
        head["content_digest"] = claimed
        heads[name] = head
    cache_rows = unique(read(args.cache / "ENCODED_STATES.jsonl", sources, lines=True),
                        lambda row: row["observation_digest"])
    splits, globally_seen = {}, set()
    for split in ("router_fit", "router_select"):
        records, first = {}, {}
        for expert in ("A", "B"):
            root = args.selected / (split + "_" + expert)
            records[expert] = unique(read(root / "EPISODES.jsonl", sources, lines=True),
                                     lambda row: row["episode"]["episode_id"])
            first[expert] = {}
            trajectories = read(root / "TRAJECTORIES.jsonl", sources, lines=True)
            for row in trajectories:
                if row["decision_source"] == "student_semantic_patch":
                    if row["head_digest"] != heads[expert]["content_digest"]:
                        raise ValueError("rollout used a different selected head")
                    first[expert].setdefault(row["episode"]["episode_id"], row)
        if len(records["A"]) != 8 or records["A"].keys() != records["B"].keys():
            raise ValueError("eight exactly paired whole episodes are required")
        rows = []
        for episode_id in sorted(records["A"]):
            a, b = records["A"][episode_id], records["B"][episode_id]
            ea, eb = first["A"][episode_id], first["B"][episode_id]
            key = ea["observation_digest"]
            if (a["episode"] != b["episode"] or a["episode"]["split"] != split
                    or ea["episode"] != a["episode"] or eb["episode"] != b["episode"]
                    or ea["observation"] != eb["observation"]
                    or key != eb["observation_digest"] or digest(ea["observation"]) != key
                    or key in globally_seen):
                raise ValueError("paired entry state, split, or distinctness differs")
            globally_seen.add(key)
            cached = cache_rows[key]
            if cached["observation"] != ea["observation"] or digest(cached["observation"]) != key:
                raise ValueError("cache observation binding differs")
            path = args.cache / (key + ".npz")
            data = path.read_bytes()
            actual_sha = hashlib.sha256(data).hexdigest()
            if actual_sha != cached["array_sha256"]:
                raise ValueError("recorded feature bytes changed")
            sources[str(path)] = actual_sha
            # Decode the same bytes just verified; a second pathname read could race.
            import io
            with np.load(io.BytesIO(data), allow_pickle=False) as archive:
                q = archive["q24"]
            if q.shape != (6, 512) or q.dtype != np.int64 or np.any(np.abs(q.astype(object)) > Q):
                raise ValueError("unexpected normalized Q24 features")
            if any(type(r["success"]) is not bool or type(r["calls"]) is not int for r in (a, b)):
                raise ValueError("invalid observed whole episode outcome")
            rows.append({"episode": a["episode"], "observation_digest": key,
                         "features_q24": q.reshape(-1).tolist(), "feature_file_sha256": actual_sha,
                         "success": [a["success"], b["success"]], "calls": [a["calls"], b["calls"]],
                         "observed_episode_records": [a, b], "original_encoding_cost": cached})
        splits[split] = rows
    result = {"schema": "hepta.observed-episode-entry-router-data.v1", "encoder_digest": ENCODER,
              "expert_order": ["A", "B"], "heads": heads, "splits": splits,
              "source_sha256": sources, "source_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "export_wall_ns": time.perf_counter_ns() - started, "new_semantic_samples": 0,
              "future_seeds_drawn": False, "private_grade_in_features": False}
    write_new(args.output, result)
    print(json.dumps({"path": str(args.output), "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                      "episodes": {k: len(v) for k, v in splits.items()}, "verified_source_files": len(sources)}))


if __name__ == "__main__":
    main()

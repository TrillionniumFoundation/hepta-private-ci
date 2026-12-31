"""Deterministic content components and selection; no model or audio metric."""
import hashlib

CONTENT_KEYS = ("encoded_FLAC_sha256", "full_PCM16_16k_sha256", "full_PCM16_8k_sha256", "padded_4096_PCM16_8k_sha256")


def select(records, known_hashes, historical_matching_ids, namespace, revision, count=64):
    ids = [r["id"] for r in records]
    if len(ids) != len(set(ids)) or count <= 0:
        raise ValueError("distinct source IDs and positive fixed count required")
    parents = list(range(len(records)))
    def find(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i
    def union(i, j):
        a, b = find(i), find(j)
        if a != b:
            parents[b] = a
    for key in CONTENT_KEYS:
        seen = {}
        for i, row in enumerate(records):
            value = row[key]
            if len(value) != 64:
                raise ValueError("complete content hashes required")
            if value in seen:
                union(i, seen[value])
            else:
                seen[value] = i
    ranks = [hashlib.sha256((namespace + revision + ":" + r["id"]).encode()).hexdigest() for r in records]
    components = {}
    for i in range(len(records)):
        components.setdefault(find(i), []).append(i)
    groups, eligible = [], []
    for members in components.values():
        members.sort(key=lambda i: (ranks[i], ids[i]))
        reasons = []
        for i in members:
            if ids[i] in historical_matching_ids:
                reasons.append({"id": ids[i], "reason": "historical_identity_match_known_or_unresolved"})
            for key in (*CONTENT_KEYS, "length_plus_prefix_sha256"):
                if records[i][key] in known_hashes:
                    reasons.append({"id": ids[i], "reason": "known_exposed_content", "key": key})
        representative = members[0]
        groups.append({"member_ids": [ids[i] for i in members], "representative": ids[representative],
                       "rank": ranks[representative], "excluded_reasons": reasons})
        if not reasons:
            eligible.append(representative)
    eligible.sort(key=lambda i: (ranks[i], ids[i]))
    if len(eligible) < count:
        raise ValueError("fewer eligible components than the frozen count; no replacement")
    chosen = eligible[:count]
    groups.sort(key=lambda g: (g["rank"], g["representative"]))
    return chosen, {"source_rows": len(records), "content_components": len(groups),
        "eligible_components": len(eligible), "excluded_components": sum(bool(g["excluded_reasons"]) for g in groups),
        "duplicate_aliases": len(records) - len(groups), "groups": groups,
        "selected_ids": [ids[i] for i in chosen], "rank_sha256": [ranks[i] for i in chosen],
        "selection_uses_model_quality": False}

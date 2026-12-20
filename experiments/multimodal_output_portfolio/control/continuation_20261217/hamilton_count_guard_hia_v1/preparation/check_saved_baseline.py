"""Read saved original-677d occupancy only; no scientific code is imported."""
import hashlib
import json
import pathlib
from collections import Counter
from fractions import Fraction

DATA = pathlib.Path("/workspace/scratch/722d298732ac/.audit_tmp/same_ce_cached_breakpoint_v2/actual_local_one")
OUT = pathlib.Path(__file__).resolve().parent
EXPECTED = {
    "CERTIFICATES.json": (203801, "7d63b63398d88ea5718fa368b7df6d99951eb8a0b1940a2a2ea45ac853e946d2"),
    "mapping.original.json": (261403, "f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5"),
    "input.original.json": (4686, "2fb474d78a44ba4729363cabaefbe4b10820d72d6c761708cc4300522e6aa8f7"),
}
checks = []


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    checks.append(name)


def rational(pair):
    check("rational_pair", isinstance(pair, list) and len(pair) == 2
          and all(type(x) is str for x in pair))
    return Fraction(int(pair[0]), int(pair[1]))


def identity(name):
    data = (DATA / name).read_bytes()
    return data, {"name": name, "bytes": len(data),
                  "sha256": hashlib.sha256(data).hexdigest(),
                  "computed_git_blob": hashlib.sha1(
                      b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}


docs, identities = {}, []
for name, (size, digest) in EXPECTED.items():
    raw, ident = identity(name)
    check("source_identity_" + name, len(raw) == size and ident["sha256"] == digest)
    docs[name] = json.loads(raw)
    identities.append(ident)
manifest_raw, manifest_id = identity("ARTIFACT_MANIFEST.json")
manifest = json.loads(manifest_raw)
identities.append(manifest_id)
by_name = {r["name"]: r for r in manifest["files"]}
for ident in identities[:-1]:
    check("saved_manifest_" + ident["name"],
          by_name[ident["name"]]["bytes"] == ident["bytes"]
          and by_name[ident["name"]]["sha256"] == ident["sha256"]
          and by_name[ident["name"]]["computed_git_object"] == ident["computed_git_blob"])
inp, mapping, cert = docs["input.original.json"], docs["mapping.original.json"], docs["CERTIFICATES.json"]
check("current_checkpoint", inp["current"] == "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8")
check("mapping_input_pin", inp["files"]["mapping.original.json"]["sha256"] == EXPECTED["mapping.original.json"][1])
check("conditional_root_not_prior_scaled", rational(mapping["global_context_probability"]) == Fraction(1, 8))
occupancy = [rational(x) for x in mapping["baseline_occupancy"]]
check("360_original_coordinates", len(occupancy) == len(mapping["variables"]) == 360)
roots = cert["roots"]["public_history"]
check("eight_original_roots", len(roots) == 8)
rows, patterns = [], Counter()
for context, root in enumerate(roots):
    check("actual_root_role", root["context"] == context and root["domain"] == "public_history"
          and root["baseline_feasible"]["origin"] == "original_677d_baseline")
    saved = [rational(x) for x in root["baseline_feasible"]["occupancy"]]
    block = occupancy[45 * context:45 * (context + 1)]
    check("full_original_baseline_occupancy", len(saved) == 45 and saved == block)
    check("root_reach_one", sum(saved[:5]) == 1)
    for node in range(9):
        reach = Fraction(1) if node == 0 else saved[(node - 1) // 2] / 2
        check("positive_reach", reach > 0)
        flow = saved[node * 5:(node + 1) * 5]
        check("node_flow_matches_reach", sum(flow) == reach)
        counts = []
        for action, mass in enumerate(flow):
            index = context * 45 + node * 5 + action
            check("variable_identity", mapping["variables"][index] ==
                  {"action": action, "context": context, "index": index, "node": node})
            n = 16 * mass / reach
            check("exact_integer_count", n.denominator == 1)
            counts.append(n.numerator)
        ordered = sorted(counts, reverse=True)
        all_pairs = all(counts[i] + counts[i] + counts[j] <= 22
                        for i in range(5) for j in range(5) if i != j)
        inside = (all(1 <= x <= 10 for x in counts) and sum(counts) == 16 and all_pairs)
        check("max_second_matches_all_pairs", (ordered[0] + ordered[0] + ordered[1] <= 22) == all_pairs)
        patterns[tuple(counts)] += 1
        rows.append({"context": context, "node": node,
                     "reach": [str(reach.numerator), str(reach.denominator)],
                     "counts": counts, "max": ordered[0], "second": ordered[1],
                     "max_pair_lhs": ordered[0] + ordered[0] + ordered[1], "in_P": inside})
result = {
    "schema": "hepta.hamilton-count-guard.saved-baseline-membership.v1",
    "identities": identities, "current_checkpoint_sha256": inp["current"],
    "floor_center_sha256": inp["floor_center"], "context_prior": ["1", "8"],
    "context_count": 8, "node_count": len(rows),
    "P_members": sum(r["in_P"] for r in rows),
    "P_nonmembers": sum(not r["in_P"] for r in rows),
    "patterns": [{"counts": list(k), "nodes": v} for k, v in sorted(patterns.items())],
    "all_72_saved_nodes_in_P": len(rows) == 72 and all(r["in_P"] for r in rows),
    "rows": rows, "pure_data_check_records": len(checks), "checks": checks,
    "scope": {
        "saved_baseline_feasible_only_not_optimizer_extreme_occupancy": True,
        "checkpoint_rerun_or_new_policy": False, "word_ratio_guard_retroactively_proved": False,
        "old_class_relabelled_or_clamped": False, "HIA_evaluated": False,
        "read_only_saved_integer_and_Fraction_data": True,
    },
}
with (OUT / "SAVED_BASELINE_72.json").open("xb") as handle:
    handle.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
print(json.dumps({k: result[k] for k in ["node_count", "P_members", "P_nonmembers", "patterns",
                                      "all_72_saved_nodes_in_P", "pure_data_check_records"]}))

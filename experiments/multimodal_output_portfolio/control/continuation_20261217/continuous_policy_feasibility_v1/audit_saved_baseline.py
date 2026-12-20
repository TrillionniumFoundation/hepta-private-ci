"""Read only saved JSON/F32 words. No policy, LP, rank, exp or log evaluation."""
import hashlib
import json
import math
import struct
import zipfile
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ZIP = ROOT.parent / "shared_policy_ndu_training_v1/original_inputs_v2.zip"
ZIP_SHA = "74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"
MODES = ("text", "image", "audio", "video")
EPS = F(1, 10**10)
CHECKS = []


def require(condition, name):
    CHECKS.append({"name": name, "passed": bool(condition)})
    if not condition:
        raise ValueError(name)


def frac(v):
    require(isinstance(v, list) and len(v) == 2, "fraction_pair")
    require(all(type(t) is str for t in v), "fraction_string_tokens")
    a, b = map(int, v)
    require(b > 0 and str(a) == v[0] and str(b) == v[1], "fraction_canonical_tokens")
    x = F(a, b)
    require(x.numerator == a and x.denominator == b, "fraction_reduced")
    return x


def pair(x):
    return [str(x.numerator), str(x.denominator)]


def dot(terms, x):
    return sum((F(int(a), int(b)) * x[j] for j, a, b in terms), F(0))


def row_key(row):
    return (tuple(sorted((j, int(a), int(b)) for j, a, b in row["terms"])),
            tuple(row["rhs"]))


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with (ROOT / name).open("xb") as out:
        out.write(raw)
    return {"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    raw = ZIP.read_bytes()
    require(len(raw) == 670503 and hashlib.sha256(raw).hexdigest() == ZIP_SHA, "exact_zip")
    with zipfile.ZipFile(ZIP) as archive:
        require(len(archive.infolist()) == len(set(archive.namelist())) == 16, "sixteen_unique_members")
        require(sum(x.file_size for x in archive.infolist()) == 2903455, "expanded_bytes")
        data = {n: archive.read(n) for n in archive.namelist()}
    contract = json.loads(data["INPUT_CONTRACT.json"])
    require(set(data) == set(contract["original_files"]) | {"INPUT_CONTRACT.json"}, "exact_member_set")
    for name, pin in contract["original_files"].items():
        require(len(data[name]) == pin["bytes"] and hashlib.sha256(data[name]).hexdigest() == pin["sha256"], "member:" + name)
    mapping = json.loads(data["mapping.json"])
    trees = [json.loads(data[f"tree_{c:02d}.json"]) for c in range(8)]
    x = [frac(v) for v in mapping["baseline_occupancy"]]
    require(len(x) == 360 and len(mapping["variables"]) == 360, "variables360")
    require(len(mapping["equalities"]) == 112 and len(mapping["greater_equal_inequalities"]) == 392, "original_matrix_shape")
    require(len(mapping["leaves"]) == 584 and frac(mapping["global_context_probability"]) == F(1, 8), "584_leaves_prior")
    groups, public_groups, node_records = {}, {}, []
    leaf_quality = [[None] * 73 for _ in range(8)]
    quality_coeff = {(c, m): {} for c in range(8) for m in range(4)}
    ratios = []
    for c, tree in enumerate(trees):
        require(len(tree["policy_nodes"]) == 9 and len(tree["leaves"]) == 73 and len(tree["payloads"]) == 76, f"tree_shape:{c}")
        require(tree["leaf_scores"] == 73 and tree["integer_total"] == 1024 and tree["failure_probability_count"] == 0, f"tree_complete:{c}")
        require(len(tree["first_branches"]) == 8, f"eight_branches:{c}")
        counts = []
        for n, node in enumerate(tree["policy_nodes"]):
            k = node["integer_counts"]
            require(len(k) == 5 and all(type(v) is int and v > 0 for v in k) and sum(k) == 16, f"counts:{c}:{n}")
            require(node["legal_actions"] == list(range(5)) and node["completed_modalities"] == [True] * 4, f"legal_full_mask:{c}:{n}")
            remaining = 2 if n == 0 else 1
            require(node["remaining_refines"] == remaining, f"remaining:{c}:{n}")
            hraw = bytes.fromhex(node["state_f32_hex"])
            require(len(hraw) == 64, f"h16:{c}:{n}")
            h = struct.unpack("<16f", hraw)
            require(all(math.isfinite(v) for v in h), f"finite_h:{c}:{n}")
            feature = hraw + struct.pack("<6f", remaining / 2, (2 - remaining) / 2, 1, 1, 1, 1)
            key = feature.hex()
            groups.setdefault(key, []).append((c, n))
            public_groups.setdefault(node["public_history_sha256"], []).append((c, n))
            reach = F(1) if n == 0 else F(tree["policy_nodes"][0]["integer_counts"][(n - 1) // 2], 32)
            for a in range(5):
                j = c * 45 + n * 5 + a
                require(mapping["variables"][j] == {"context": c, "node": n, "action": a, "index": j}, f"variable:{j}")
                require(x[j] == reach * k[a] / 16, f"occupancy:{j}")
            for i in range(5):
                for j in range(5):
                    if i == j:
                        continue
                    vi, vj = 16 * x[c * 45 + n * 5 + i] - reach, 16 * x[c * 45 + n * 5 + j] - reach
                    require(vi > 0 and 21 * vj - vi > 0, f"ratio21:{c}:{n}:{i}:{j}")
                    ratios.append(pair(21 * vj - vi))
            counts.append(k)
            node_records.append({"context": c, "node": n, "feature_f32_hex": key,
                                 "reduced_feature18": [pair(F.from_float(v)) for v in h] + [pair(F(remaining, 2)), pair(F(1))],
                                 "counts": k, "p_table": [pair(F(v - 1, 11)) for v in k], "reach": pair(reach)})
        for ell, leaf in enumerate(tree["leaves"]):
            require(leaf["structural_complete"] is True and leaf["terminal_status"] == "complete", f"terminal:{c}:{ell}")
            ids = leaf["payload_ids"]
            require(len(ids) == 4 and all(type(j) is int and 0 <= j < 76 for j in ids), f"payload_ids:{c}:{ell}")
            qs = []
            for mode, j in enumerate(ids):
                payload = tree["payloads"][j]
                require(payload["mode"] == MODES[mode] and payload["structural_complete"] is True and payload["decoded_valid"] is True, f"payload_quality_scope:{c}:{ell}:{mode}")
                q = frac(payload["quality"])
                require(0 <= q <= 1, f"quality_range:{c}:{ell}:{mode}")
                qs.append(q)
            leaf_quality[c][ell] = qs
            saved = mapping["leaves"][73 * c + ell]
            if ell == 0:
                variable, chance = c * 45 + 4, F(1)
            else:
                n, within = 1 + (ell - 1) // 9, (ell - 1) % 9
                a = 4 if within == 0 else (within - 1) // 2
                variable, chance = c * 45 + 5 * n + a, F(1) if within == 0 else F(1, 2)
            require(saved["context"] == c and saved["leaf"] == ell and saved["variable"] == variable and frac(saved["chance"]) == chance, f"leaf_mapping:{c}:{ell}")
            require([frac(v) for v in saved["quality"]] == qs, f"leaf_quality:{c}:{ell}")
            require(F(leaf["count"], 1024) == chance * x[variable], f"leaf_mass:{c}:{ell}")
            require(saved["reward_q32_raw"] == leaf["reward_q32_raw"], f"saved_reward_binding:{c}:{ell}")
            for mode in range(4):
                coefficients = quality_coeff[c, mode]
                coefficients[variable] = coefficients.get(variable, F(0)) + chance * qs[mode]
        require(sum(F(v["count"], 1024) for v in tree["leaves"]) == 1, f"law_sum:{c}")
    require(len(groups) == 40 and len(public_groups) == 64, "forty_features_sixtyfour_public_hashes")
    expected_aliases = []
    group_records = []
    for group_id, (key, members) in enumerate(groups.items()):
        require(len(members) in (1, 2), f"feature_group_size:{group_id}")
        first_c, first_n = members[0]
        first = node_records[first_c * 9 + first_n]
        for c, n in members[1:]:
            other = node_records[c * 9 + n]
            require(first_c == c and first_n > 0 and n == first_n + 1 and first_n % 2 == 1, f"same_reach_siblings:{group_id}")
            require(first["counts"] == other["counts"] and first["reach"] == other["reach"], f"feature_alias_baseline:{group_id}")
            for a in range(5):
                expected_aliases.append({"kind": "feature_alias", "rhs": ["0", "1"],
                                         "terms": [[45 * first_c + 5 * first_n + a, "-1", "1"], [45 * c + 5 * n + a, "1", "1"]]})
        group_records.append({"group": group_id, "members": members, "feature_f32_hex": key,
                              "reduced_feature18": first["reduced_feature18"], "counts": first["counts"], "p_table": first["p_table"]})
    old_alias = [r for r in mapping["equalities"] if r["kind"] == "alias"]
    require(len(old_alias) == 40 and len(expected_aliases) == 160, "alias_counts")
    all_alias_keys = {row_key(r) for r in expected_aliases}
    require(all(row_key(r) in all_alias_keys for r in old_alias), "old_alias_subset")
    additional = [r for r in expected_aliases if row_key(r) not in {row_key(a) for a in old_alias}]
    require(len(additional) == 120, "additional120")
    for i, row in enumerate(mapping["equalities"] + additional):
        require(dot(row["terms"], x) == frac(row["rhs"]), f"equality:{i}")
    for i, row in enumerate(mapping["greater_equal_inequalities"]):
        require(dot(row["terms"], x) >= frac(row["rhs"]), f"inequality:{i}")
    floor_rows = []
    for row in mapping["greater_equal_inequalities"]:
        if row["kind"] != "quality":
            continue
        c, mode = row["context"], row["modality"]
        expected = [[j, str(v.numerator), str(v.denominator)] for j, v in sorted(quality_coeff[c, mode].items()) if v]
        require(row["terms"] == expected, f"quality_coefficients:{c}:{mode}")
        kappa = frac(row["rhs"])
        values = [v[mode] for v in leaf_quality[c]]
        lo, hi = min(values), max(values)
        scale = hi - lo
        mean = dot(row["terms"], x)
        support = lo >= kappa
        require(scale > 0 or support, f"constant_feasible:{c}:{mode}")
        floor_rows.append({"context": c, "video_id": trees[c]["video_id"], "modality": MODES[mode],
                           "modality_index": mode, "kappa": pair(kappa), "minimum": pair(lo), "maximum": pair(hi),
                           "range": pair(scale), "exact_support_feasible": support, "baseline_mean": pair(mean),
                           "baseline_margin": pair(mean - kappa),
                           "baseline_passes_exact_margin_gate": support or mean - kappa >= EPS,
                           "baseline_normalized_margin": pair((mean - kappa) / scale) if scale else None,
                           "baseline_gate_normalized_margin": pair((mean - kappa - EPS) / scale) if not support else None,
                           "trivial_normalized_upper": pair((hi - kappa) / scale) if not support else None,
                           "trivial_gate_normalized_upper": pair((hi - kappa - EPS) / scale) if not support else None})
    require(len(floor_rows) == 32, "thirtytwo_floor_rows")
    special = [g for g in group_records if g["counts"] != [3, 2, 2, 3, 6]]
    require(len(special) == 1 and special[0]["members"] == [(3, 0)] and special[0]["counts"] == [3, 2, 3, 2, 6], "one_special_target_group")
    target = [frac(v) for v in special[0]["reduced_feature18"]]
    distances = [{"group": g["group"], "members": g["members"],
                  "reduced_feature_l1": pair(sum((abs(a - frac(b)) for a, b in zip(target, g["reduced_feature18"])), F(0)))}
                 for g in group_records if g["group"] != special[0]["group"]]
    closest = min(distances, key=lambda r: frac(r["reduced_feature_l1"]))
    report = {"schema": "hepta.continuous-policy-feasibility.saved-baseline-audit.v1",
              "scope": "Exact saved-data arithmetic only; no model, exp, log, LP, rank or optimizer execution.",
              "input_zip": {"bytes": len(raw), "sha256": ZIP_SHA},
              "current_checkpoint": contract["current_checkpoint"], "floor_checkpoint": contract["floor_checkpoint"],
              "shapes": {"contexts": 8, "nodes": 72, "feature_groups": 40, "public_hash_groups": 64, "variables": 360,
                         "old_equalities": 112, "feature_equalities": 232, "old_inequalities": 392, "new_ratio_rows": 1440},
              "baseline_occupancy": [pair(v) for v in x], "floor_rows": floor_rows,
              "baseline_original_kappa_feasible": True, "baseline_ratio21_strict": True,
              "baseline_ratio_max": ["5", "1"], "support_rows": sum(r["exact_support_feasible"] for r in floor_rows),
              "baseline_stronger_gate_failures": [[r["context"], r["modality"]] for r in floor_rows if not r["baseline_passes_exact_margin_gate"]],
              "special_group": special[0]["group"], "closest_other_feature_group": closest,
              "box4_logodds_lipschitz_anchor_obstruction_proved_by_log2_lower_2over3": 12 * frac(closest["reduced_feature_l1"]) < F(2, 3),
              "actual_feature_rank": None, "shared115_original_floor_feasibility": None,
              "stronger_gate_outer_optimum": None,
              "negative_reader_record": "Initial schema inspection incorrectly treated leaf_scores=73 as a collection and raised AttributeError before any report; corrected to scalar count. No scientific source was executed.",
              "checks": len(CHECKS), "all_checks_passed": all(v["passed"] for v in CHECKS)}
    features = {"schema": "hepta.continuous-policy-feasibility.feature-data.v1", "groups": group_records,
                "nodes": node_records, "feature_aliases": expected_aliases, "additional_aliases": additional,
                "target_equal_logit_pair": [1, 2], "equal_target_groups": [g["group"] for g in group_records if g not in special],
                "different_target_group": special[0]["group"], "matrix_rank_computed": False,
                "meaning": "Equal target p1=p2 forces a shared affine difference to vanish at 39 feature vectors; exact span containment of the special vector would rule out this target table, not all feasible shared policies."}
    require(hashlib.sha256(ZIP.read_bytes()).hexdigest() == ZIP_SHA, "input_after_same")
    report["checks"] = len(CHECKS)
    pins = [save("SAVED_BASELINE_AUDIT.json", report), save("FEATURE_DATA.json", features), save("SAVED_DATA_CHECKS.json", CHECKS)]
    print(json.dumps({"complete": True, "checks": len(CHECKS), "pins": pins,
                      "gate_failed_rows": report["baseline_stronger_gate_failures"], "closest_group": closest,
                      "anchor_lipschitz_obstruction": report["box4_logodds_lipschitz_anchor_obstruction_proved_by_log2_lower_2over3"]}, sort_keys=True))


if __name__ == "__main__":
    main()

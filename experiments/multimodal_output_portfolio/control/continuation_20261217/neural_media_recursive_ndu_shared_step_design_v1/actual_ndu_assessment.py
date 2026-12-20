"""Exact assessment of fresh NeuralMedia trees; no model, codec, LP or optimizer.

The driver supplies actual complete trees after serialized decoding and scoring.
All three laws are reconstructed from the saved F32 probability words. Original
quality thresholds remain exact rational values. The new recursive objective
keeps its original [0,1] terminal domain: failure/negative rewards are recorded,
not clipped or dropped. Legacy entropic certification is a separate supplied
unchanged module.
"""
import hashlib
import json
import math
import struct
from fractions import Fraction as F

PROFILE_NAMES = ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")
LAW_NAMES = ("continuous_q", "fine64_q", "legacy_hamilton16")
FINE_N, FINE_DENOMINATOR, Q32, GRID = 1 << 60, 1 << 64, 1 << 32, 1 << 80
FEES = (F(10, 64), F(15, 64), F(19, 64))


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def pair(value):
    value = F(value)
    return [str(value.numerator), str(value.denominator)]


def fraction(value):
    need(type(value) in (list, tuple) and len(value) == 2, "stored rational pair")
    return F(int(value[0]), int(value[1]))


def box(value):
    return [pair(value[0]), pair(value[1])]


def public_digest(key):
    digest = hashlib.sha256()
    for piece in key:
        if type(piece) is int:
            piece = bytes([piece])
        need(type(piece) is bytes, "literal public-history component")
        digest.update(len(piece).to_bytes(8, "big"))
        digest.update(piece)
    return digest.hexdigest()


def law_rows(nodes, check, counters):
    need(len(nodes) == 9, "nine actual actor nodes")
    continuous, fine, legacy, audit = [], [], [], []
    all_five = True
    for index, node in enumerate(nodes):
        check()
        counters["reconstructed_node_laws"] = counters.get("reconstructed_node_laws", 0) + 1
        need(counters["reconstructed_node_laws"] <= 720, "80 actual trees times nine actor nodes")
        raw = bytes.fromhex(node["policy_f32_hex"])
        need(len(raw) == 20, "five actual F32 probabilities")
        values = struct.unpack("<5f", raw)
        need(all(math.isfinite(v) and v > 0 for v in values), "positive finite actual policy words")
        legal = tuple(node["legal_actions"])
        need(legal == tuple(sorted(set(legal))) and legal and all(0 <= j < 5 for j in legal),
             "actual legal action menu")
        words = [F.from_float(v) for v in values]
        total = sum(words[j] for j in legal)
        p = [words[j] / total if j in legal else F(0) for j in range(5)]
        need([pair(v) for v in p] == node["normalized_represented_probabilities"],
             "independent F32 normalization agrees with actual actor")
        quotas = [(16 - len(legal)) * v for v in p]
        counts = [v.numerator // v.denominator for v in quotas]
        left = 16 - len(legal) - sum(counts)
        order = sorted(legal, key=lambda j: (-(quotas[j] - counts[j]), j))
        need(0 <= left < len(legal), "Hamilton remainder")
        for j in order[:left]:
            counts[j] += 1
        counts = [value + int(j in legal) for j, value in enumerate(counts)]
        need(counts == node["integer_counts"] and sum(counts) == 16, "actual Hamilton16 exact counts")
        legacy.append([F(v, 16) for v in counts])
        item = {"node": index, "policy_f32_hex": node["policy_f32_hex"],
                "legal_actions": list(legal), "normalized_probability": [pair(v) for v in p],
                "Hamilton16_counts": counts, "fine64": None}
        if legal != tuple(range(5)):
            all_five = False
            continuous.append(None)
            fine.append(None)
        else:
            quota = [FINE_N * v for v in p]
            weights = [v.numerator // v.denominator for v in quota]
            remainder = FINE_N - sum(weights)
            need(0 <= remainder <= 4, "fine64 remainder count")
            ranking = sorted(range(5), key=lambda j: (-(quota[j] - weights[j]), j))
            for j in ranking[:remainder]:
                weights[j] += 1
            q = [(1 + 11 * v) / 16 for v in p]
            f = [F(FINE_N + 11 * value, FINE_DENOMINATOR) for value in weights]
            tv = sum(abs(x - y) for x, y in zip(q, f)) / 2
            need(sum(weights) == FINE_N and sum(q) == sum(f) == 1
                 and min(q + f) >= F(1, 16) and tv <= F(33, 40 * FINE_N),
                 "original floor-mixture/fine64 law and exact TV bound")
            continuous.append(q)
            fine.append(f)
            item["fine64"] = {"latent_weights": [str(v) for v in weights],
                              "action_numerators": [str(FINE_N + 11 * v) for v in weights],
                              "denominator": str(FINE_DENOMINATOR), "TV_from_continuous": pair(tv)}
        audit.append(item)
    return {"continuous_q": continuous if all_five else None,
            "fine64_q": fine if all_five else None, "legacy_hamilton16": legacy}, audit


def leaf_law(rows):
    if rows is None:
        return None
    need(len(rows) == 9 and all(len(row) == 5 and min(row) >= 0 and sum(row) == 1 for row in rows),
         "nine normalized nonnegative action laws")
    masses = [rows[0][4]]
    for n in range(8):
        action = n // 2
        reach = rows[0][action] / 2
        masses.append(reach * rows[1 + n][4])
        for second in range(4):
            masses.extend([reach * rows[1 + n][second] / 2] * 2)
    need(len(masses) == 73 and min(masses) >= 0 and sum(masses) == 1, "complete physical chance law")
    return masses


def snapshot(tree, video_id, check, counters):
    """Reduce a fully archived tree without losing exact scoring/public keys."""
    need(tree["decoder_route"] == "text-initial-memory-v1"
         and tree["requested_modalities"] == (True, True, True, True)
         and len(tree["payloads"]) == 76 and len(tree["leaves"]) == 73
         and len(tree["branches"]) == 8, "actual full original text-memory catalog")
    counters["snapshot_count"] = counters.get("snapshot_count", 0) + 1
    need(counters["snapshot_count"] <= 80, "one snapshot per actual tree")
    rows, row_audit = law_rows(tree["nodes"], check, counters)
    laws = {name: leaf_law(rows[name]) for name in LAW_NAMES}
    leaves, bad_domain, incomplete = [], [], []
    for i, leaf in enumerate(tree["leaves"]):
        check()
        quality = [F(tree["payloads"][j]["quality"]) for j in leaf["payload_ids"]]
        need(len(quality) == 4 and all(0 <= q <= 1 for q in quality), "four exact codec quality fractions")
        depth = 0 if i == 0 else 1 if (i - 1) % 9 == 0 else 2
        joint = sum(quality) / 8 + min(quality) / 2
        reward = joint - FEES[depth] if leaf["structural_complete"] else F(-1)
        need(depth == leaf["depth"] and joint == leaf["quality"] and FEES[depth] == leaf["fee"]
             and reward == leaf["reward"] and round(reward * Q32) == leaf["reward_q32_raw"],
             "actual net payoff, one fee, ties-even Q32 representation")
        phi = F(leaf["reward_q32_raw"], Q32)
        need(laws["legacy_hamilton16"][i] == F(leaf["count"], 1024), "actual physical Hamilton leaf count")
        if not (0 <= reward <= 1 and 0 <= phi <= 1):
            bad_domain.append({"leaf": i, "reward": pair(reward), "reward_q32_raw": leaf["reward_q32_raw"],
                               "terminal_status": leaf["terminal_status"]})
        if not leaf["structural_complete"]:
            incomplete.append({"leaf": i, "terminal_status": leaf["terminal_status"]})
        leaves.append({"phi": phi, "reward": reward, "quality": quality,
                       "count": leaf["count"], "complete": leaf["structural_complete"], "depth": depth})
    branches = []
    for n, branch in enumerate(tree["branches"]):
        stop = 1 + 9 * n
        action = n // 2
        need(branch["first_action"] == action and branch["stop_leaf"] == stop
             and branch["refine_leaves"] == [[stop + 1 + 2 * j, stop + 2 + 2 * j] for j in range(4)],
             "unchanged physical branch indexing")
        first = tree["leaves"][stop]["payload_ids"][action]
        need(branch["public_key"] == tree["root_key"] + (action, tree["payloads"][first]["raw"]),
             "fresh actual public key, including real output bytes")
        branches.append({"key": branch["public_key"], "leaves": tuple(range(stop, stop + 9)),
                         "node": tree["nodes"][n + 1]})
    return {"video_id": video_id, "root_key": tree["root_key"], "branches": branches,
            "leaves": leaves, "laws": laws, "node_law_audit": row_audit,
            "domain_failures": bad_domain, "incomplete_paths": incomplete,
            "root_node": tree["nodes"][0]}


def inverse(rhs, check, counters):
    """Fixed 80-bit exact inverse of h(u)=9u/8+u^3/64 on [0,1]."""
    need(0 <= rhs <= 1, "implicit RHS in [0,1]")
    counters["inverse_calls"] += 1
    need(counters["inverse_calls"] <= 1440, "six fixed cohorts inverse cap")
    numerator, denominator = rhs.numerator, rhs.denominator
    target, square, cube = 64 * GRID ** 3 * numerator, GRID * GRID, GRID ** 3
    k = 0
    for bit in range(79, -1, -1):
        check()
        trial = k + (1 << bit)
        counters["inverse_comparisons"] += 1
        need(counters["inverse_comparisons"] <= 115200, "fixed inverse comparison cap")
        if (72 * trial * square + trial ** 3) * denominator <= target:
            k = trial
    lo = F(k, GRID)
    lo_polynomial = F(72 * k * square + k ** 3, 64 * cube)
    hi = lo if lo_polynomial == rhs else F(k + 1, GRID)
    hi_polynomial = F(9, 8) * hi + hi ** 3 / 64
    need(0 <= lo <= hi <= 1 and lo_polynomial <= rhs <= hi_polynomial, "exact cubic endpoint enclosure")
    return (lo, hi), {"grid_bits": 80, "comparisons": 80,
                     "lower_polynomial": pair(lo_polynomial), "upper_polynomial": pair(hi_polynomial)}


def local(values, weights, profile, check, counters):
    check()
    counters["local_evaluations"] += 1
    need(counters["local_evaluations"] <= 4032, "six-cohort all-profile local evaluation cap")
    need(len(values) == len(weights) and values and all(0 <= v <= 1 for v in values)
         and all(w >= 0 for w in weights) and sum(weights) > 0, "exact local domain and positive total")
    total = sum(weights)
    p = [w / total for w in weights]
    mean = sum(w * value for w, value in zip(p, values))
    variance = sum(w * (value - mean) ** 2 for w, value in zip(p, values))
    alpha = F(0) if profile == "mean" else F(1, 4)
    rhs = mean - alpha * variance
    need(0 <= rhs <= 1 and 0 <= variance <= F(1, 4), "local CE domain without clipping")
    if profile == "implicit_cubic_q8over9":
        result, certificate = inverse(rhs, check, counters)
    else:
        need(profile in PROFILE_NAMES, "original fixed profile")
        result, certificate = (rhs, rhs), None
    return result, {"weights": [pair(w) for w in weights], "values": [pair(v) for v in values],
                    "normalizer": pair(total), "mean": pair(mean), "variance": pair(variance),
                    "rhs": pair(rhs), "value_interval": box(result), "inverse": certificate}


def recursive(cohort, law, profile, check, counters):
    failures = [{"context": c, **item} for c, tree in enumerate(cohort) for item in tree["domain_failures"]]
    unsupported = [c for c, tree in enumerate(cohort) if tree["laws"][law] is None]
    if failures or unsupported:
        return {"available": False, "domain_failures": failures,
                "unsupported_legal_menu_contexts": unsupported, "no_clipping_or_partial_average": True}
    roots = {}
    for c, tree in enumerate(cohort):
        roots.setdefault(tree["root_key"], []).append(c)
    global_interval, records = [F(0), F(0)], []
    for root_key, members in roots.items():
        check()
        reference = cohort[members[0]]["root_node"]
        need(all(cohort[c]["root_node"] == reference for c in members), "identical public root actor")
        groups = {}
        for c in members:
            for branch in cohort[c]["branches"]:
                item = groups.setdefault(branch["key"], {"node": branch["node"], "members": []})
                need(item["node"] == branch["node"], "fresh shared public continuation actor")
                item["members"].extend((c, i) for i in branch["leaves"])
        low_values = [cohort[c]["leaves"][0]["phi"] for c in members]
        high_values = list(low_values)
        outer_weights = [cohort[c]["laws"][law][0] / len(members) for c in members]
        group_records = []
        for key, group in groups.items():
            weights = [cohort[c]["laws"][law][i] / len(members) for c, i in group["members"]]
            mass = sum(weights)
            if mass == 0:
                group_records.append({"public_sha256": public_digest(key),
                                      "members": [list(x) for x in group["members"]],
                                      "mass": pair(mass), "zero_reach": True})
                continue
            values = [cohort[c]["leaves"][i]["phi"] for c, i in group["members"]]
            interval, certificate = local(values, weights, profile, check, counters)
            low_values.append(interval[0])
            high_values.append(interval[1])
            outer_weights.append(mass)
            group_records.append({"public_sha256": public_digest(key),
                                  "members": [list(x) for x in group["members"]], "mass": pair(mass),
                                  "zero_reach": False, "local": certificate})
        need(sum(outer_weights) == 1, "complete conditional root law, including every STOP terminal")
        low, low_certificate = local(low_values, outer_weights, profile, check, counters)
        if low_values == high_values:
            high, high_certificate = low, low_certificate
        else:
            high, high_certificate = local(high_values, outer_weights, profile, check, counters)
        interval = (low[0], high[1])
        prior = F(len(members), 8)
        global_interval[0] += prior * interval[0]
        global_interval[1] += prior * interval[1]
        records.append({"root_public_sha256": public_digest(root_key), "contexts": members,
                        "prior": pair(prior), "groups": group_records,
                        "root_lower_evaluation": low_certificate, "root_upper_evaluation": high_certificate,
                        "value_interval": box(interval)})
    need(0 <= global_interval[0] <= global_interval[1] <= 1, "global recursive interval")
    return {"available": True, "interval": box(global_interval), "root_public_classes": records,
            "terminal_source": "actual codec net payoff rounded to original Q32",
            "unquantized_abs_error_bound": pair(F(1, 1 << 33)),
            "class": "this full checkpoint and fresh actual public partition",
            "old_fixed_catalog_global_upper_applies": False}


def assess(cohort, legacy_core, check, counters, thresholds=None):
    need(len(cohort) == 8 and len({tree["video_id"] for tree in cohort}) == 8, "complete fixed eight-context cohort")
    counters["cohort_assessments"] += 1
    need(counters["cohort_assessments"] <= 6, "exactly baseline and two hot candidates for each split")
    output = {"video_ids": [tree["video_id"] for tree in cohort], "laws": {},
              "node_law_audit": [tree["node_law_audit"] for tree in cohort],
              "domain_failures": [{"context": c, **r} for c, tree in enumerate(cohort) for r in tree["domain_failures"]],
              "incomplete_paths": [{"context": c, **r} for c, tree in enumerate(cohort) for r in tree["incomplete_paths"]]}
    uniform = [sum(tree["leaves"][i]["quality"][m] for tree in cohort for i in range(73)) / 584 for m in range(4)]
    output["uniform_canonical_quality"] = [pair(v) for v in uniform]
    for law in LAW_NAMES:
        check()
        quality_rows, masses = [], []
        supported = all(tree["laws"][law] is not None for tree in cohort)
        if supported:
            for c, tree in enumerate(cohort):
                mu = tree["laws"][law]
                masses.append([pair(v) for v in mu])
                for mode in range(4):
                    expected = sum(mu[i] * tree["leaves"][i]["quality"][mode] for i in range(73))
                    row = {"context": c, "modality": mode, "expected": pair(expected)}
                    if thresholds is not None:
                        floor = thresholds[c][mode]
                        row.update(floor=pair(floor), margin=pair(expected - floor), passed=expected >= floor)
                    quality_rows.append(row)
                    counters["exact_quality_rows"] = counters.get("exact_quality_rows", 0) + 1
                    need(counters["exact_quality_rows"] <= 576, "six cohorts times three laws times 32 qualities")
        output["laws"][law] = {
            "available": supported, "leaf_probabilities": masses, "quality": quality_rows,
            "all_original32_quality_floors_pass": None if thresholds is None or not supported
                                                  else all(row["passed"] for row in quality_rows),
            "profiles": {profile: recursive(cohort, law, profile, check, counters) for profile in PROFILE_NAMES},
        }
    atoms = [{"count": leaf["count"], "reward_q32_raw": int(leaf["phi"] * Q32),
              "continuation_f64_bits": "0000000000000000"}
             for tree in cohort for leaf in tree["leaves"] if leaf["count"] > 0]
    need(1 <= len(atoms) <= 584 and sum(a["count"] for a in atoms) == 8192, "legacy whole-law atom count")
    legacy_input = (json.dumps({"eta_f64_bits": "3ff0000000000000", "atoms": atoms},
                               sort_keys=True, separators=(",", ":"))).encode("ascii")
    check()
    counters["legacy_enclosures"] += 1
    need(counters["legacy_enclosures"] <= 6, "unchanged legacy six-cohort certificate menu")
    legacy_report = legacy_core.enclose(legacy_input)
    need(legacy_report["input_sha256"] == hashlib.sha256(legacy_input).hexdigest()
         and legacy_report["atom_count"] == len(atoms) and legacy_report["total_count"] == 8192,
         "unchanged original strict entropic result binding")
    output["legacy_entropic"] = {"input": json.loads(legacy_input), "certificate": legacy_report,
                                 "same_objective_as_recursive_NDU": False}
    return output


def interval(result, law, profile):
    value = result["laws"][law]["profiles"][profile]
    return tuple(fraction(v) for v in value["interval"]) if value["available"] else None


def comparison(before, after):
    need(before["video_ids"] == after["video_ids"], "same complete comparison cohort")
    answer = {"laws": {}, "uniform_canonical_quality": [],
              "complete_candidate": not after["incomplete_paths"],
              "domain_valid_candidate": not after["domain_failures"]}
    for law in LAW_NAMES:
        old, new = before["laws"][law], after["laws"][law]
        quality = []
        if old["available"] and new["available"]:
            need(len(old["quality"]) == len(new["quality"]) == 32, "all original quality coordinates")
            for a, b in zip(old["quality"], new["quality"]):
                need((a["context"], a["modality"]) == (b["context"], b["modality"]), "fixed quality coordinate")
                difference = fraction(b["expected"]) - fraction(a["expected"])
                quality.append({"context": a["context"], "modality": a["modality"],
                                "difference": pair(difference), "nonregression": difference >= 0})
        profiles = {}
        for profile in PROFILE_NAMES:
            a, b = interval(before, law, profile), interval(after, law, profile)
            if a is None or b is None:
                profiles[profile] = {"available": False}
            else:
                difference = (b[0] - a[1], b[1] - a[0])
                profiles[profile] = {
                    "available": True, "after_minus_before": box(difference),
                    "strict_quantized_improvement": difference[0] > 0,
                    "strict_unquantized_improvement": difference[0] > F(1, 1 << 32),
                    "unquantized_difference_interval": box((difference[0] - F(1, 1 << 32),
                                                           difference[1] + F(1, 1 << 32))),
                }
        answer["laws"][law] = {"quality": quality,
                               "all32_nonregression": len(quality) == 32 and all(r["nonregression"] for r in quality),
                               "profiles": profiles}
    for mode, (a, b) in enumerate(zip(before["uniform_canonical_quality"], after["uniform_canonical_quality"])):
        delta = fraction(b) - fraction(a)
        answer["uniform_canonical_quality"].append({"modality": mode, "difference": pair(delta),
                                                    "strict_improvement": delta > 0})
    a = before["legacy_entropic"]["certificate"]["ce_interval"]["upper"]
    b = after["legacy_entropic"]["certificate"]["ce_interval"]["lower"]
    lower = F(int(b["numerator"]), int(b["denominator"])) - F(int(a["numerator"]), int(a["denominator"]))
    answer["legacy_entropic"] = {"gain_lower": pair(lower),
                                  "original_strict_unquantized_margin": pair(F(1, 1 << 32)),
                                  "original_CE_gate_passed": lower > F(1, 1 << 32)}
    answer["historical_uniform_content_B_passed"] = (
        answer["complete_candidate"] and all(r["strict_improvement"] for r in answer["uniform_canonical_quality"]))
    return answer

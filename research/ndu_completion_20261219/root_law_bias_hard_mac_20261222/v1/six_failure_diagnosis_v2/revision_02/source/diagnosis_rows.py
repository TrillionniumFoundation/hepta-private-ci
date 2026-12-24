"""Full saved endpoint rows: count flow, pixel cancellation and exact negative contributions."""
from diagnosis_math import Q, DEN, need, sign, f64s, expectation, decomposition, numerator_words
from diagnosis_layouts import (BASE, LEAF_MACS, LEAF_IMAGES, LEAF_ROUTES,
                              integers, slice_row, counts_row)


def validate_tables(table):
    need(set(table) == set(BASE), "all_saved_count_families")
    for family, shape in BASE.items():
        width, rows = shape[-1], 1
        for n in shape[:-1]:
            rows *= n
        need(len(table[family]) == rows, "saved_count_family_extent")
        for row in table[family]:
            need(len(row) == width and all(type(x) is int and 0 <= x <= Q for x in row)
                 and sum(row) == Q, "saved_count_row_mass")
    need(all(row[1] == 0 for row in table["actor_1"])
         and all(row[2] == 0 for row in table["actor_2"]), "saved_used_action_masks")


def row(values, local, arithmetic, mac_values):
    a = arithmetic
    need(type(mac_values) is tuple and len(mac_values) == 320
         and all(value == integer for value, integer in zip(mac_values, LEAF_MACS)),
         "same_shared_exact_320_MAC_values")
    result = {}
    for role in ("baseline", "candidate"):
        nums = numerator_words(slice_row(values[role + "_qplus_numerators_u64.npy"], local, 1280))
        scores = {name: f64s(slice_row(values[role + "_" + name + ".npy"], local, 320), a)
                  for name in ("pixel_error", "quality", "reward", "correct")}
        need(all(0 <= x <= 1 for name in ("pixel_error", "quality", "correct") for x in scores[name])
             and all(x in (0, 1) for x in scores["correct"]), "saved_score_ranges")
        need(integers(slice_row(values[role + "_leaf_macs.npy"], local, 320)) == LEAF_MACS
             and integers(slice_row(values[role + "_leaf_image_index.npy"], local, 320)) == LEAF_IMAGES
             and integers(slice_row(values[role + "_leaf_route.npy"], local, 320)) == LEAF_ROUTES,
             "fixed_actual_leaf_semantics")
        table = counts_row(values, role, local)
        validate_tables(table)
        probability = f64s(slice_row(values[role + "_actor_2_probability.npy"], local, 30), a)
        need(all(0 <= x <= 1 for x in probability)
             and all(probability[i * 3 + 2] == 0 for i in range(10)), "saved_actor2_probability_mask")
        means = {name: expectation(nums, score, a) for name, score in scores.items()}
        means["macs"] = expectation(nums, mac_values, a)
        result[role] = dict(nums=nums, scores=scores, table=table, probability=probability, means=means)
    before, after = result["baseline"], result["candidate"]
    for name in ("physical_p0", "physical_pt", "actor_0", "actor_1"):
        need(before["table"][name] == after["table"][name], "same_saved_upstream_counts")
    need(before["nums"][:210] == after["nums"][:210], "same_STOP_T_TI_history_mass")
    need(before["scores"]["pixel_error"][:110] == after["scores"]["pixel_error"][:110],
         "unchanged_STOP_T_pixel_values")
    need(before["scores"]["correct"] == after["scores"]["correct"], "same_leaf_correctness_values")
    dn = tuple(a.integer(v - u) for u, v in zip(before["nums"], after["nums"]))
    metrics = {name: decomposition(before["nums"], after["nums"],
                                  before["scores"][name], after["scores"][name],
                                  before["means"][name], after["means"][name], dn, a)
               for name in ("pixel_error", "quality", "reward", "correct")}
    metrics["macs"] = dict(before=before["means"]["macs"], after=after["means"]["macs"],
                           delta=a.sub(after["means"]["macs"], before["means"]["macs"]))
    need(metrics["pixel_error"]["fixed_score_law"] == 0
         and metrics["pixel_error"]["interaction"] == 0, "pixel_route_mass_terms_cancel_exactly")
    return result, metrics


def prefixes(pair, metrics, arithmetic):
    a = arithmetic
    before, after = pair["baseline"], pair["candidate"]
    b, c = before["table"], after["table"]
    p0, a0, pt, a1 = b["physical_p0"][0], b["actor_0"], b["physical_pt"], b["actor_1"]
    out = []
    mac_delta, hybrid, pixel_I, pixel_TI, total_I = [a.integer(0) for _ in range(5)]
    for i in range(10):
        weight = a.div(a.integer(p0[i] * a0[i][2]), a.integer(Q * Q))
        total_I = a.add(total_I, weight)
        count_delta = c["actor_2"][i][1] - b["actor_2"][i][1]
        counted = a.div(a.integer(3200 * p0[i] * a0[i][2] * count_delta), a.integer(Q ** 3))
        normalized = []
        for endpoint in (before, after):
            p_stop, p_text, masked = endpoint["probability"][i * 3:i * 3 + 3]
            mass = a.add(p_stop, p_text)
            need(masked == 0 and mass > 0, "positive_saved_actor2_legal_mass")
            pi = a.div(p_text, mass)
            q = a.div(a.integer(endpoint["table"]["actor_2"][i][1]), a.integer(Q))
            need(a.absolute(a.sub(q, pi)) <= a.div(a.integer(3), a.integer(2 * Q)),
                 "saved_actor2_projection_within_uniform_bound")
            normalized.append(pi)
            pixels = endpoint["scores"]["pixel_error"]
            base_pixel = pixels[210 + i]
            need(all(pixels[220 + 10 * i + j] == base_pixel for j in range(10)),
                 "all_I_IT_saved_pixel_values_equal")
            branch_mass = endpoint["nums"][210 + i] + sum(endpoint["nums"][220 + 10 * i:230 + 10 * i])
            need(branch_mass == p0[i] * a0[i][2] * Q ** 2, "saved_I_IT_group_mass")
        normalized_delta = a.sub(normalized[1], normalized[0])
        hybrid_term = a.mul(a.mul(a.integer(3200), weight), normalized_delta)
        projection_term = a.sub(counted, hybrid_term)
        projection_bound = a.mul(a.div(a.integer(9600), a.integer(Q)), weight)
        need(a.absolute(projection_term) <= projection_bound, "exact_saved_prefix_projection_bound")
        dp_i = a.mul(weight, a.sub(after["scores"]["pixel_error"][210 + i],
                                    before["scores"]["pixel_error"][210 + i]))
        dp_ti = a.integer(0)
        for j in range(10):
            leaf = 110 + 10 * i + j
            numerator = p0[i] * a0[i][1] * pt[i][j] * a1[10 * i + j][2]
            need(before["nums"][leaf] == after["nums"][leaf] == numerator,
                 "saved_TI_four_count_weight")
            term = a.mul(a.div(a.integer(numerator), a.integer(DEN)),
                         a.sub(after["scores"]["pixel_error"][leaf], before["scores"]["pixel_error"][leaf]))
            dp_ti = a.add(dp_ti, term)
        pixel_I, pixel_TI = a.add(pixel_I, dp_i), a.add(pixel_TI, dp_ti)
        mac_delta, hybrid = a.add(mac_delta, counted), a.add(hybrid, hybrid_term)
        out.append(dict(prefix=i, p0_count=p0[i], actor0_I_count=a0[i][2], I_weight=weight,
            actor2_T_count_before=b["actor_2"][i][1], actor2_T_count_after=c["actor_2"][i][1],
            actor2_T_count_delta=count_delta, normalized_T_before=normalized[0],
            normalized_T_after=normalized[1], normalized_T_delta=normalized_delta,
            exact_MAC_delta=counted, normalized_actor2_hybrid_MAC_delta=hybrid_term,
            actor2_projection_delta=projection_term, projection_abs_bound=projection_bound,
            pixel_I_delta=dp_i, pixel_TI_delta=dp_ti,
            count_delta_sign=sign(count_delta), normalized_delta_sign=sign(normalized_delta),
            zero_weight=weight == 0))
    need(mac_delta == metrics["macs"]["delta"], "saved_count_identity_equals_full_law_MAC_delta")
    need(a.add(pixel_I, pixel_TI) == metrics["pixel_error"]["delta"], "exact_pixel_route_identity")
    changes = {}
    for name in BASE:
        pairs = [(u, v) for x, y in zip(b[name], c[name]) for u, v in zip(x, y)]
        changes[name] = dict(changed_entries=sum(u != v for u, v in pairs),
            increased_entries=sum(v > u for u, v in pairs), decreased_entries=sum(v < u for u, v in pairs),
            changed_nodes=sum(x != y for x, y in zip(b[name], c[name])),
            absolute_count_changes=sum(abs(v - u) for u, v in pairs))
    residual = {}
    fee = a.f64(float.fromhex("0x1.4f8b588e368f1p-18"))
    need(float.fromhex("0x1.4f8b588e368f1p-18") == 5e-6, "original_saved_fee_binary64")
    for name, endpoint in (("baseline", before), ("candidate", after)):
        residual[name] = a.add(a.sub(endpoint["means"]["reward"], endpoint["means"]["quality"]),
                               a.mul(fee, endpoint["means"]["macs"]))
    return out, dict(normalized_actor2_hybrid_MAC_delta=hybrid,
        actor2_projection_delta=a.sub(mac_delta, hybrid),
        projection_abs_bound=a.mul(a.div(a.integer(9600), a.integer(Q)), total_I),
        pixel_I_delta=pixel_I, pixel_TI_delta=pixel_TI, changed_nodes=changes,
        F64_reward_fee_rounding_residual=residual)

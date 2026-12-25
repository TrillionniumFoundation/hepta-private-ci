"""One exact segment proposal from the bound stored endpoints; no search or solver.
The only selected t is the continuous L2 minimizer on the original affine
feasible interval. All additional arithmetic and original endpoint checks count.
"""
import struct
from fractions import Fraction as F
import load_shared_problem as common
import rational_f32 as rn

def plan(compiled, u32_raw, v32_raw, historical_v_failures, count, budget, save, write, output):
    need = common.need
    need(count.get("segment_plans_started", 0) == 0, "one analytic segment plan")
    common.add(count, "segment_plans_started")
    need(type(u32_raw) is bytes and type(v32_raw) is bytes
         and len(u32_raw) == len(v32_raw) == 588, "two original complete stored Q147 arrays")
    uw = [row[0] for row in struct.iter_unpack("<I", u32_raw)]
    vw = [row[0] for row in struct.iter_unpack("<I", v32_raw)]
    u, v = list(map(rn.f32_value, uw)), list(map(rn.f32_value, vw))
    common.add(count, "endpoint_original_F32_words_decoded", 294)
    q0 = list(map(common.frac, compiled["q0"]))
    parent = compiled["parent_exact"]
    fixed_b = list(map(common.frac, compiled["theta0"][147:]))
    endpoint_domain = {}
    for name, q in (("u", u), ("v", v)):
        budget("endpoint_original_domain_checks", 0)
        box_failed = []
        for j, x in enumerate(q):
            if abs(x - parent[j]) > compiled["halfside"]:
                box_failed.append(j)
            common.add(count, "endpoint_original_outer_box_checks")
        norm2 = sum(((x - y) ** 2 for x, y in zip(q + fixed_b, parent)), F(0))
        common.add(count, "endpoint_full196_radius_summands", 196)
        common.add(count, "endpoint_full196_radius_checks")
        endpoint_domain[name] = {"original_outer_box_failed_coordinates": box_failed,
                                "full196_parent_norm_squared_exact": str(norm2),
                                "original_R4_passed": norm2 <= 16}
    save("ENDPOINT_ORIGINAL_PARAMETER_DOMAIN.json", endpoint_domain)
    need(all(not x["original_outer_box_failed_coordinates"] and x["original_R4_passed"]
             for x in endpoint_domain.values()), "both bound endpoints satisfy same original outer box and R4")

    need(len(compiled["identities"]) == len(compiled["original_active_rhs"]) == 13165,
         "complete unchanged active comparison contract")
    hidden, forms = {}, {}
    def score(arm, origin, gid, action):
        if action not in (1, 2, 3):
            return F(0)
        key = (arm, origin, gid, action)
        if key not in forms:
            hkey = (origin, gid)
            if hkey not in hidden:
                if origin == 0:
                    raw, offset = compiled["old_H_words"], 392 * gid
                else:
                    raw, offset = compiled["new_H_words"], compiled["new_gid_offsets"][gid]
                hidden[hkey] = list(map(F.from_float, struct.unpack_from("<49d", raw, offset)))
                common.add(count, "segment_original_H_words_decoded", 49)
            q = u if arm == "u" else v
            forms[key] = common.dot(hidden[hkey], q[49 * (action - 1):49 * action])
            common.add(count, "segment_endpoint_Q_exact_dot_products")
            common.add(count, "segment_endpoint_Q_exact_dot_terms", 49)
        return forms[key]

    pairs, u_bad, v_bad = [], {"old": [], "new": []}, {"old": [], "new": []}
    minima = {"u": None, "v": None}
    for i, ((origin, row_id, gid, witness, competitor), rhs) in enumerate(
            zip(compiled["identities"], compiled["original_active_rhs"])):
        if i % 64 == 0:
            budget("all_original_endpoint_slacks", i)
        need(abs(rhs.numerator).bit_length() <= 264 and rhs.denominator.bit_length() <= 264,
             "unchanged original rational RHS has at most33-byte numerator/denominator")
        common.add(count, "segment_active_rhs_storage_bound_checks")
        su = score("u", origin, gid, witness) - score("u", origin, gid, competitor) - rhs
        sv = score("v", origin, gid, witness) - score("v", origin, gid, competitor) - rhs
        pairs.append((sv, su))
        family = "old" if origin == 0 else "new"
        if su < 0:
            u_bad[family].append(row_id)
        if sv < 0:
            v_bad[family].append(row_id)
        for name, value in (("u", su), ("v", sv)):
            minima[name] = value if minima[name] is None else min(minima[name], value)
        common.add(count, "segment_original_row_pairs")
        common.add(count, "segment_endpoint_active_slack_evaluations", 2)
    # The existing decoder proves |H|<=1. F32 endpoints use denominator <=2^149.
    # With each original RHS numerator/denominator <=33 bytes, one reduced
    # slack record needs at most398 bytes; split fixed8192 records before I/O.
    flat = [x for pair in pairs for x in pair]
    slack_parts = []
    for start in range(0, len(flat), 8192):
        block = flat[start:start+8192]
        encoded = common.rational_codec.rationals_encode(block)
        need(len(encoded) <= 12 + 398 * len(block), "proved rational record storage bound")
        name = "ENDPOINT_ORIGINAL_SLACKS.%02d.rationals" % len(slack_parts)
        item = write(output / name, encoded)
        need((output / name).read_bytes() == encoded, "complete interleaved v/u slack part")
        slack_parts.append(dict(item, first_rational=start, rational_count=len(block)))
        common.add(count, "segment_slack_rationals_encoded", len(block))
        common.add(count, "segment_slack_parts_written")
    need(len(slack_parts) == 4, "fixed four complete slack parts")
    receipt = {"original_active_rows": 13165, "stored_slack_order": "sv0,su0,sv1,su1,...",
               "rational_values": 26330, "slack_parts": slack_parts, "u_failed_original_indices": u_bad,
               "v_failed_original_indices": v_bad, "minimum_active_slacks_exact": {k: str(x) for k, x in minima.items()},
               "fixed_constants_and_B_trust_inherited_from_same_shared_loader": True,
               "tightened_numeric_rhs_not_used": True}
    save("ENDPOINT_ORIGINAL_SLACK_RESULT.json", receipt)
    need(not u_bad["old"] and not u_bad["new"], "anchor passes the same original active comparisons")
    need(v_bad == historical_v_failures, "bound v reproduces all prior original failed-row identities")

    t_min = F(0)
    bounds = []
    for i, (sv, su) in enumerate(pairs):
        if i % 128 == 0:
            budget("derive_exact_feasible_segment", i)
        if sv < 0:
            denominator = su - sv
            need(denominator > 0, "positive failed-row-to-feasible-anchor slope")
            threshold = -sv / denominator
            need(0 < threshold <= 1, "valid original affine lower bound")
            bounds.append({"active_index": i, "identity": list(compiled["identities"][i]),
                           "threshold_exact": str(threshold)})
            t_min = max(t_min, threshold)
            common.add(count, "segment_failed_row_threshold_divisions")
        common.add(count, "segment_original_affine_rows_classified")
    direction = [a - b for a, b in zip(u, v)]
    common.add(count, "segment_exact_direction_coordinates", 147)
    d2 = sum((x * x for x in direction), F(0))
    common.add(count, "segment_direction_squared_norm_summands", 147)
    if d2 == 0:
        t_free, t = None, F(1)
        selection = "numeric_direction_zero_preserve_anchor_u_words"
    else:
        projection = sum((d * (x - base) for d, x, base in zip(direction, v, q0)), F(0))
        common.add(count, "segment_objective_projection_summands", 147)
        t_free = -projection / d2
        t = min(F(1), max(t_min, t_free))
        common.add(count, "segment_closed_form_objective_divisions")
        selection = "continuous_L2_minimizer_on_original_feasible_segment"
    need(t_min <= t <= 1, "single selected t in the proven feasible interval")
    point = [x + t * d for x, d in zip(v, direction)]
    common.add(count, "segment_single_continuous_point_coordinates", 147)
    continuous_failed = []
    for i, (sv, su) in enumerate(pairs):
        if sv + t * (su - sv) < 0:
            continuous_failed.append(i)
        common.add(count, "segment_selected_t_affine_predicates")
    need(not continuous_failed, "all original active affine predicates at unique continuous t")
    objectives = {}
    for name, q in (("anchor_u", u), ("bad_endpoint_v", v), ("continuous_point", point)):
        objectives[name] = str(sum(((x - base) ** 2 for x, base in zip(q, q0)), F(0)))
        common.add(count, "segment_reported_L2_objective_summands", 147)
    point_pin = save("SINGLE_CONTINUOUS_Q147.json", {"coordinates_exact": list(map(str, point)),
                     "selection": selection, "not_a_stored_checkpoint": True})
    report = {
        "unique_continuous_proposal": 1, "t_min_exact": str(t_min),
        "t_free_exact": None if t_free is None else str(t_free), "t_selected_exact": str(t),
        "direction_squared_norm_exact": str(d2), "selection": selection,
        "failed_row_lower_bounds": bounds, "continuous_original_affine_passed": True,
        "continuous_R4_by_verified_endpoint_convexity": True,
        "continuous_outer_box_by_verified_endpoint_convexity": True,
        "continuous_objectives_squared_L2_from_R3_q0": objectives,
        "continuous_point": point_pin, "endpoint_u_Q147_words": common.pin(u32_raw),
        "endpoint_v_Q147_words": common.pin(v32_raw),
        "rounding_may_break_original_comparisons_or_R4": True,
        "additional_rounding_reserve_not_used_for_point_selection": True,
        "tightened_inner_membership_or_Slater_claimed": False,
        "only_this_t_may_be_rounded": True, "failure_does_not_authorize_another_t": True,
        "global_L2_or_NDU_optimality_claimed": False,
    }
    save("SINGLE_SEGMENT_PLAN_RESULT.json", report)
    common.add(count, "segment_plans_completed")
    return {"u_words": uw, "v_words": vw, "u_raw": u32_raw, "v_raw": v32_raw,
            "point": point, "t": t, "report": report}

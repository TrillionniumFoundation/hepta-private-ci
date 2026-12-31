"""Fixed 12-candidate enclosure/improvement record from admitted saved values."""
from fractions import Fraction
import ce_exact as E

F = Fraction
Z, O = F(0), F(1)
ENABLED = ["VALUE", "SEGMENT_D1", "TAYLOR_J2_J3", "CENTERED_FD"]
INPUT_SHA = "5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901"
FD_THEOREM = "jet3=f'''/6; central error <=epsilon^2 sup|jet3|"


def registry():
    result = [{"id": "baseline", "theta": [Z, Z, Z], "axis": None, "sign": 0, "step": Z}]
    for axis in range(3):
        for denominator in (64, 128):
            for sign, name in ((1, "plus"), (-1, "minus")):
                theta = [Z, Z, Z]
                theta[axis] = F(sign, denominator)
                result.append({"id": "theta%d_%s_1_%d" % (axis + 1, name, denominator),
                               "theta": theta, "axis": axis, "sign": sign,
                               "step": F(1, denominator)})
    return result


def jet(raw, path):
    E.need(type(raw) is list and len(raw) == 4, "COMPLETE_JET", path)
    return tuple(E.oracle_box(x, path + ".j" + str(i)) for i, x in enumerate(raw))


def calculate(evidence):
    E.fields(evidence, ("schema", "input_sha256", "enabled_certificates", "points", "segments",
                       "moment_gradient", "reverse_gradient", "parent_bindings", "scope"), "evidence")
    E.equal(evidence["schema"], "ndu.q4.candidate-evidence.v1", "evidence.schema")
    E.equal(evidence["input_sha256"], INPUT_SHA, "evidence.input")
    E.equal(evidence["enabled_certificates"], ENABLED, "evidence.enabled")
    E.equal(evidence["scope"], {
        "fixed_policy_only": True, "fixed_mu": True, "beta": ["1", "2"],
        "new_forward": False, "new_sqrt": False, "new_model_fd": False,
        "parent_math_is_delegated_to_exact_root_admissions": True
    }, "evidence.scope")
    registered = registry()
    points = evidence["points"]
    E.need(type(points) is list and len(points) == 13, "ALL_REGISTERED_POINTS", "points")
    values, jets, records = {}, {}, {}
    for index, (point, spec) in enumerate(zip(points, registered)):
        path = "points/" + spec["id"]
        E.fields(point, ("id", "theta", "q4_own", "oracle_jets", "source_records"), path)
        E.equal(point["id"], spec["id"], path + ".id")
        E.equal(point["theta"], [E.pair(x) for x in spec["theta"]], path + ".theta")
        E.need(all(-O <= x <= O for x in spec["theta"]), "PARAMETER_BOX", path)
        E.need(type(point["oracle_jets"]) is list and len(point["oracle_jets"]) == 3,
               "THREE_POINT_DIRECTIONS", path)
        point_jets = tuple(jet(raw, path + ".direction" + str(d))
                           for d, raw in enumerate(point["oracle_jets"]))
        own = E.q4_box(point["q4_own"], path + ".own")
        value = E.meet(own, *(x[0] for x in point_jets), path=path + ".value_join")
        values[spec["id"]], jets[spec["id"]] = value, point_jets
        records[spec["id"]] = {
            "id": spec["id"], "theta": [E.pair(x) for x in spec["theta"]],
            "q4_own": E.out(own), "oracle_values": [E.out(x[0]) for x in point_jets],
            "value_enclosure": E.out(value), "source_records": point["source_records"]
        }
    E.need(type(evidence["moment_gradient"]) is list and len(evidence["moment_gradient"]) == 3 and
           type(evidence["reverse_gradient"]) is list and len(evidence["reverse_gradient"]) == 3,
           "THREE_SHARED_DIRECTIONS", "gradients")
    gradient_parts = []
    for d in range(3):
        gradient_parts.append([
            jets["baseline"][d][1],
            E.q4_box(evidence["moment_gradient"][d], "moment." + str(d)),
            E.q4_box(evidence["reverse_gradient"][d], "reverse." + str(d))
        ])
    segments = evidence["segments"]
    E.need(type(segments) is list and len(segments) == 6, "ALL_REGISTERED_SEGMENTS", "segments")
    segment_data, fd_records = {}, []
    for index, raw in enumerate(segments):
        d, denominator = divmod(index, 2)
        denominator = (64, 128)[denominator]
        eps = F(1, denominator)
        label = "segment/theta%d/e%d" % (d + 1, denominator)
        E.fields(raw, ("direction", "denominator", "answer_intervals", "original_fd_record",
                       "source_record"), label)
        E.equal(raw["direction"], d, label + ".direction")
        E.equal(raw["denominator"], denominator, label + ".denominator")
        sj = jet(raw["answer_intervals"], label)
        b3 = E.absolute_upper(sj[3])
        truncation = E.multiply(E.multiply(eps, eps), b3)
        plus = "theta%d_plus_1_%d" % (d + 1, denominator)
        minus = "theta%d_minus_1_%d" % (d + 1, denominator)
        # Reconstruct the old FD contract with its own direction-0 endpoint values.
        old_fd = E.scale(O / (2 * eps), E.sub(jets[plus][0][0], jets[minus][0][0]))
        old_expanded = E.add(old_fd, E.symmetric(truncation))
        old_direct = jets["baseline"][d][1]
        old_intersection = E.meet(old_direct, old_expanded, path=label + ".old_FD")
        expected_old = {
            "direction": d, "epsilon": E.pair(eps), "plus_theta_id": plus, "minus_theta_id": minus,
            "central_difference": E.out(old_fd), "segment_jet3": E.out(sj[3]),
            "sup_abs_jet3": E.pair(b3), "truncation_bound": E.pair(truncation),
            "direct_derivative": E.out(old_direct),
            "derivative_from_FD_and_bound": E.out(old_expanded),
            "intersection": E.out(old_intersection), "theorem": FD_THEOREM
        }
        E.equal(raw["original_fd_record"], expected_old, label + ".complete_original_FD")
        # Independently narrowed endpoints still enclose the same original function.
        central = E.scale(O / (2 * eps), E.sub(values[plus], values[minus]))
        expanded = E.add(central, E.symmetric(truncation))
        gradient_parts[d].append(expanded)
        segment_data[(d, denominator)] = (sj, b3, raw["source_record"])
        fd_records.append({
            "direction": d, "epsilon": E.pair(eps), "domain": [E.pair(-eps), E.pair(eps)],
            "original_FD_checked": expected_old, "refined_central_difference": E.out(central),
            "normalized_jet3": E.out(sj[3]), "sup_abs_normalized_jet3": E.pair(b3),
            "derivative_from_refined_FD": E.out(expanded),
            "endpoint_enclosure_error_retained": True
        })
    gradients = [
        E.meet(*parts, path="baseline.theta%d.all_derivative_evidence" % (d + 1))
        for d, parts in enumerate(gradient_parts)
    ]
    baseline = values["baseline"]
    candidates = []
    for index, spec in enumerate(registered[1:], 1):
        name, d, sign, a = spec["id"], spec["axis"], spec["sign"], spec["step"]
        denominator = a.denominator
        sj, b3, segment_source = segment_data[(d, denominator)]
        d0 = E.scale(F(sign), gradients[d])
        c2 = jets["baseline"][d][2]
        a2, a3 = E.multiply(a, a), E.multiply(E.multiply(a, a), a)
        value_bound = E.sub(values[name], baseline)
        segment_derivative = E.scale(F(sign), sj[1])
        segment_bound = E.scale(a, segment_derivative)
        taylor_radius = E.multiply(a3, b3)
        taylor_bound = E.add(E.add(E.scale(a, d0), E.scale(a2, c2)),
                            E.symmetric(taylor_radius))
        intersection = E.meet(value_bound, segment_bound, taylor_bound, path=name + ".all_certificates")
        half_condition = (d0[0] > 0 and
            E.add_scalar(E.multiply(a, max(Z, -c2[0])), E.multiply(a2, b3)) <= d0[0] / 2)
        guaranteed_half = E.multiply(a, d0[0]) / 2 if half_condition else None
        E.need(not half_condition or intersection[0] >= guaranteed_half,
               "SUFFICIENT_BOUND_CONSISTENCY", name)
        strict = intersection[0] > 0
        candidates.append({
            "registry_index": index, "id": name, "theta_before": [E.pair(Z)] * 3,
            "theta_candidate": [E.pair(x) for x in spec["theta"]],
            "axis_zero_based": d, "sign": sign, "step": E.pair(a), "parameter_box_verified": True,
            "same_fixed_policy_and_objective": True, "point_value": records[name],
            "baseline_value_enclosure": E.out(baseline), "baseline_directional_derivative": E.out(d0),
            "baseline_normalized_jet2": E.out(c2), "symmetric_segment_source": segment_source,
            "symmetric_segment_derivative": E.out(sj[1]), "directed_segment_derivative": E.out(segment_derivative),
            "normalized_jet3_absolute_bound": E.pair(b3), "taylor_value_remainder": E.pair(taylor_radius),
            "certificates": {"VALUE": E.out(value_bound), "SEGMENT_D1": E.out(segment_bound),
                             "TAYLOR_J2_J3": E.out(taylor_bound)},
            "gain_enclosure": E.out(intersection),
            "strict_improvement_certified": strict,
            "status": "ELIGIBLE_STRICT_IMPROVEMENT" if strict else "HOLD_UNSEPARATED",
            "gain_upper_is_nonpositive": intersection[1] <= 0,
            "half_linear_sufficient_condition": half_condition,
            "half_linear_guarantee": E.pair(guaranteed_half) if guaranteed_half is not None else None
        })
    selected, selected_interval = None, (Z, Z)
    for row in candidates:
        interval = E.oracle_box(row["gain_enclosure"], row["id"] + ".gain")
        if row["strict_improvement_certified"] and (selected is None or interval[0] > selected_interval[0]):
            selected, selected_interval = row, interval
    max_upper = max([Z] + [E.oracle_box(row["gain_enclosure"], row["id"])[1] for row in candidates])
    finite_gap = E.bounded(max_upper - selected_interval[0])
    E.need(finite_gap >= 0, "FINITE_SET_GAP_NONNEGATIVE", "selection")
    theta_after = selected["theta_candidate"] if selected is not None else [E.pair(Z)] * 3
    selection = {
        "status": "CERTIFIED_SAVED_CANDIDATE" if selected is not None else "HOLD_NO_CERTIFIED_STEP",
        "selected_id": selected["id"] if selected is not None else None,
        "theta_before": [E.pair(Z)] * 3, "theta_after": theta_after,
        "incumbent_id_before": "baseline",
        "incumbent_id_after": selected["id"] if selected is not None else "baseline",
        "value_before": E.out(baseline),
        "value_after": records[selected["id"]]["value_enclosure"] if selected is not None else E.out(baseline),
        "gain_enclosure": E.out(selected_interval), "strict_gain_lower": E.pair(selected_interval[0]),
        "registered_13_point_gap_upper": E.pair(finite_gap),
        "selection_rule": "maximum certified gain lower; exact ties keep original registry order",
        "new_forward_executed": False, "parameter_update_applied": False,
        "whole_box_or_optimal_policy_claimed": False,
        "next_iteration_authorized": False
    }
    return {
        "schema": "ndu.q4.candidate-enclosure-improvement-record.v1",
        "input_sha256": INPUT_SHA, "enabled_certificates": ENABLED,
        "parent_bindings": evidence["parent_bindings"], "baseline": records["baseline"],
        "baseline_gradient_enclosures": [E.out(x) for x in gradients],
        "all_13_point_enclosures": [records[x["id"]] for x in registered],
        "all_6_fd_relations": fd_records, "all_12_candidates": candidates,
        "selection": selection, "complete_candidates": 12, "complete_points": 13,
        "complete_segments": 6, "new_roots": 0, "new_parent_math_calls": 0,
        "arithmetic_operations": E.COUNTS["operations"], "actual": None,
        "claim": "A new saved-arithmetic selection record, never a new forward evaluation or applied training update"
    }


"""Independent saved-head and reachability algebra; no population replay."""
import numpy as np

SPAN = -.05-(-.45)
DT = .1/8
RELAXATION = 1.5


def audit_targets(audit, name, parameters, baseline, target_file, q_rows, collocation, protocol):
    _, labels, features, logits, saved_ce = baseline
    weights, bias = parameters[76:156].reshape(8, 10), parameters[156:166]
    audit.close(name+"/affine_readout", logits, audit.head(features, weights, bias))
    baseline_ce = audit.ce(logits, labels)
    audit.close(name+"/baseline_ce", saved_ce, baseline_ce, atol=2e-12, rtol=2e-12)
    output_error = -audit.softmax(logits)
    output_error[np.arange(len(labels)), labels] += 1.0
    system = weights @ weights.T + np.eye(8)
    rhs = output_error @ weights.T
    independent = audit.solve(system, rhs.T, name+"/head32_rhs").T
    feature_cap = protocol["direct_direction"]["feature_infinity_cap"]
    audit.check(name+"/head_settings", target_file["lambda_f"] == 1
                and target_file["feature_infinity_cap"] == feature_cap
                and target_file["trajectory_scale"] == 1)
    u = np.arange(1, 81, dtype=float)/80
    phi = u*(1-u)/np.mean(u*(1-u))
    psi = u-u.mean()*phi
    records = target_file["examples"]
    audit.check(name+"/target_prefix_length", len(records) <= len(labels))
    audit.check(name+"/q_prefix_length", len(q_rows) <= 320*len(records))
    complete, full_constraints, deltas, recomputed = 0, 0, {}, []
    for position, record in enumerate(records):
        prefix = name+f"/target{position:02}"
        audit.check(prefix+"/position", record["position"] == position)
        if "uncapped_direction" not in record:
            audit.check(prefix+"/partial_stage", record["stage"] == "started")
            continue
        direction = np.asarray(record["uncapped_direction"], dtype=float)
        audit.close(prefix+"/head_numpy_solution", direction, independent[position])
        audit.check(prefix+"/label", record["label"] == int(labels[position]))
        audit.close(prefix+"/output_error", record["output_error"], output_error[position])
        residual = system @ direction-rhs[position]
        audit.close(prefix+"/head_residual_vector", record["head_solve_residual"], residual)
        relative = float(np.max(np.abs(residual))/(1+np.max(np.abs(rhs[position]))))
        audit.close(prefix+"/head_relative_residual", record["head_relative_residual"], relative)
        audit.check(prefix+"/head_residual_gate", relative <= 1e-9)
        norm = float(np.max(np.abs(direction)))
        cap = min(1.0, feature_cap/norm) if norm else 1.0
        audit.close(prefix+"/uniform_cap", record["feature_cap_factor"], cap, atol=1e-15, rtol=1e-13)
        capped = direction*cap
        displacement = SPAN/2*(phi[:, None]*capped[:4]+psi[:, None]*capped[4:])
        old = np.vstack((np.zeros((1, 4)), displacement[:-1]))
        expected_dq = ((old+(displacement-old)/(RELAXATION*DT))/SPAN).reshape(-1)
        block = q_rows[320*position:320*(position+1)]
        if len(block):
            audit.close(prefix+"/all_delta_q", block[:, 1], expected_dq[:len(block)], atol=2e-13, rtol=2e-12)
            audit.check(prefix+"/all_original_q_strict", np.all((block[:, 0] > 0) & (block[:, 0] < 1)))
        if "beta" not in record:
            audit.check(prefix+"/head_only_stage", record["stage"] == "head_solved")
            continue
        if not audit.check(prefix+"/complete_constraint_block", len(block) == 320):
            continue
        full_constraints += 1
        q0, dq = block[:, 0], block[:, 1]
        ratios = np.full(320, np.inf)
        positive, negative = dq > 0, dq < 0
        ratios[positive] = (1-q0[positive])/dq[positive]
        ratios[negative] = -q0[negative]/dq[negative]
        bound = float(ratios.min())
        beta = min(1.0, .5*bound)
        audit.check(prefix+"/beta_scalar_rule", float(record["beta"]) == beta)
        if np.isinf(bound):
            audit.check(prefix+"/unbounded_record", record["bound"] is None and record["limiting"] is None)
        else:
            audit.close(prefix+"/global_minimum_bound", record["bound"], bound, atol=1e-15, rtol=1e-13)
            index, limiting = int(np.argmin(ratios)), record["limiting"]
            audit.check(prefix+"/first_minimizing_row", limiting is not None
                        and limiting["time"] == index//4 and limiting["cell"] == 4+index % 4)
            if limiting is not None:
                audit.close(prefix+"/limiting_values", [limiting["q0"], limiting["delta_q"], limiting["bound"]],
                            [q0[index], dq[index], bound])
        if record["stage"] != "complete":
            audit.check(prefix+"/contracted_partial", record["stage"] == "contracted")
            continue
        complete += 1
        adjusted = np.asarray(record["adjusted_target"], dtype=float)
        audit.close(prefix+"/whole_vector_contraction", adjusted, capped*beta, atol=1e-15, rtol=1e-13)
        deltas[position] = adjusted
        alpha = cap*beta
        audit.close(prefix+"/alpha", record["alpha"], alpha, atol=1e-15, rtol=1e-13)
        audit.check(prefix+"/alpha_range", 0 <= alpha <= 1)
        target_logits = audit.head(adjusted[None, :], weights, logits[position])[0]
        target_ce = float(audit.ce(target_logits, [labels[position]])[0])
        logit_direction = direction @ weights
        exact_bound = -alpha*((1-alpha/4)*np.dot(logit_direction, logit_direction)+np.dot(direction, direction))
        correction = alpha*np.dot(residual, direction)
        change, corrected = target_ce-baseline_ce[position], exact_bound+correction
        for field, value in {
            "baseline_ce": baseline_ce[position], "fixed_head_target_ce": target_ce,
            "ce_change": change, "exact_arithmetic_bound": exact_bound,
            "solve_residual_correction": correction, "corrected_bound": corrected,
            "observed_excess_over_bound": change-corrected,
            "direction_rounding": np.max(np.abs(adjusted-alpha*direction)),
        }.items():
            audit.close(prefix+"/"+field, record[field], value, atol=2e-12, rtol=2e-10)
        audit.check(prefix+"/floating_head_descent", change <= 2e-11 and change-corrected <= 2e-11)
        affine = q0+beta*dq
        affine_error = float(record["affine_q_error"])
        audit.check(prefix+"/affine_error_nonnegative", affine_error >= 0)
        audit.close(prefix+"/original_q_extrema", [record["original_q_min"], record["original_q_max"]],
                    [q0.min(), q0.max()], atol=1e-15, rtol=1e-13)
        audit.close(prefix+"/replay_vs_affine_extrema", [record["replay_q_min"], record["replay_q_max"]],
                    [affine.min(), affine.max()], atol=affine_error+2e-15, rtol=1e-14)
        lo, hi = float(record["replay_q_min"]), float(record["replay_q_max"])
        audit.check(prefix+"/reported_q_range", 0 < lo <= hi < 1)
        audit.close(prefix+"/q_margin", record["replay_q_margin"], min(lo, 1-hi))
        audit.check(prefix+"/reported_speed", 0 <= record["maximum_abs_velocity"] <= RELAXATION*SPAN)
        expected_shortfall = max(0.0, float(np.max(.5*q0-affine)), float(np.max(.5*(1-q0)-(1-affine))))
        audit.check(prefix+"/reported_half_slack", 0 <= record["half_slack_shortfall"]
                    <= expected_shortfall+affine_error+2e-15)
        recomputed.append({"position": position, "cap": cap, "beta": beta, "alpha": alpha,
                           "target_ce_change": float(change), "corrected_bound": float(corrected)})
    errors = []
    for position, record in enumerate(collocation["examples"]):
        prefix = name+f"/forced{position:02}"
        audit.check(prefix+"/position", record["position"] == position)
        audit.close(prefix+"/baseline_features", record["baseline_features"], features[position])
        if position not in deltas:
            audit.check(prefix+"/has_complete_target", False)
            continue
        audit.close(prefix+"/target_displacement", record["target_displacement"], deltas[position])
        actual = np.asarray(record["actual_features"], dtype=float)
        error = float(np.max(np.abs((actual-features[position])-deltas[position])))
        errors.append(error)
        audit.check(prefix+"/feature_match_gate", error <= 1e-12)
        audit.check(prefix+"/reported_q", 0 < record["q_min"] <= record["q_max"] < 1)
    if errors:
        audit.close(name+"/maximum_feature_error", collocation["maximum_mean_final_feature_error"], max(errors))
    return {"complete_target_records": complete, "full_constraint_blocks": full_constraints,
            "forced_feature_records": len(collocation["examples"]), "recomputed_targets": recomputed,
            "scope": "Full saved q-row bound reconstruction; no regeneration of the states which produced q0 or observations"}

def build_matrix(legacy, nodes, budgets, root, eta):
    cols = legacy.columns(nodes)
    need(len(cols) == 1453 and ONE <= eta <= budgets["CVaR"], "generic source-bound fixed eta")
    rewards, hinges = legacy.coefficients(nodes, cols, eta)
    need(len(rewards) == len(hinges) == 1453 and all(value >= ZERO for value in hinges),
         "original conditional reward and hinge columns")
    objective = [checked(reward - 5*hinge - CALL_PRICE)
                 for reward, hinge in zip(rewards, hinges)]
    flows = [dict() for _ in nodes]
    for column, (node, action) in enumerate(cols):
        add(flows[node], column, ONE)
        for probability, child in nodes[node]["edges"].get(action, ()):
            add(flows[child], column, -probability)
    eq = [("secondary_flow_" + str(index), row, ONE if index == 0 else ZERO)
          for index, row in enumerate(flows)]
    ub = [
        ("secondary_mean", {j: -value for j, value in enumerate(rewards) if value}, -budgets["mean"]),
        ("secondary_hinge_eta", {j: 20*value for j, value in enumerate(hinges) if value}, budgets["CVaR"]-eta),
        ("secondary_calls", {j: ONE for j in range(1453)}, budgets["calls"])]
    offset = checked(-eta/4 - root["J"])
    structural_upper = checked(ONE - eta/4 - CALL_PRICE - root["J"])
    matrix = {"eta": eta, "cols": cols, "eq": eq, "ub": ub, "objective": objective,
              "offset": offset, "rewards": rewards, "hinges": hinges,
              "structural_upper": structural_upper}
    root_column = cols.index((0, 4))
    residuals = [checked(row.get(root_column, ZERO) - rhs) for _, row, rhs in eq]
    need(residuals == [ZERO]*396, "root occupancy satisfies every flow row")
    root_values = [row.get(root_column, ZERO) for _, row, _ in ub]
    slacks = [checked(rhs-value) for value, (_, _, rhs) in zip(root_values, ub)]
    root_gain = checked(objective[root_column]+offset)
    need(all(value >= ZERO for value in slacks) and root_gain == (ONE-eta)/4 and
         rewards[root_column] == root["mean"] and hinges[root_column] == ZERO and
         eta + 20*hinges[root_column] == eta and structural_upper >= root_gain,
         "root fixed-eta feasibility and negative-or-zero hinge gain")
    need(ub[2][2] == 7 and all(ub[2][1].get(j) == ONE for j in range(1453)),
         "uniform calls repair row")
    matrix["root_hinge_gain"] = root_gain
    matrix["root_check"] = {"flow_residuals": residuals, "budget_values": root_values,
                            "budget_slacks": slacks, "H_eta": eta,
                            "fixed_hinge_gain": root_gain, "actual_root_gain": ZERO,
                            "actual_CVaR": root["CVaR"], "source_R_max_upper": ONE}
    COUNT["new_root_flow_rows_checked"] += 396
    COUNT["fixed_eta_matrices_constructed"] += 1
    return matrix

def packed_matrix(matrix):
    return {"schema": "hepta-secondary-four-eta-matrix-v1",
            "eta": matrix["eta"], "nonnegative_variables":1453, "free_variables":0,
            "equalities":396, "inequalities":3, "columns":matrix["cols"],
            "objective":matrix["objective"], "offset":matrix["offset"],
            "eq":[{"label":label,"rhs":rhs,"entries":sorted(row.items())} for label,row,rhs in matrix["eq"]],
            "ub":[{"label":label,"rhs":rhs,"entries":sorted(row.items())} for label,row,rhs in matrix["ub"]]}

def dual_columns(matrix, y, z):
    need(len(y) == 396 and len(z) == 3, "dual dimensions")
    values = [-value for value in matrix["objective"]]
    for multiplier, (_, row, _) in zip(y, matrix["eq"]):
        for column, coefficient in row.items():
            values[column] = checked(values[column]+multiplier*coefficient)
    for multiplier, (_, row, _) in zip(z, matrix["ub"]):
        for column, coefficient in row.items():
            values[column] = checked(values[column]+multiplier*coefficient)
    rhs = checked(sum((value*row[2] for value, row in zip(y, matrix["eq"])), ZERO) +
                  sum((value*row[2] for value, row in zip(z, matrix["ub"])), ZERO) + matrix["offset"])
    COUNT["exact_dual_columns_checked"] += 1453
    return values, rhs

def certify_dual(matrix, y_float, z_float, prefix, matrix_identity):
    need(len(y_float) == 396 and len(z_float) == 3 and
         all(math.isfinite(float(value)) for value in list(y_float)+list(z_float)),
         "finite proposed dual")
    y = [checked(F(float(value))) for value in y_float]
    raw_z = [checked(F(float(value))) for value in z_float]
    z = [max(value, ZERO) for value in raw_z]
    before, before_rhs = dual_columns(matrix, y, z)
    repair = max(ZERO, -min(before))
    repaired = z.copy()
    repaired[2] += repair
    after, upper = dual_columns(matrix, y, repaired)
    need(all(value >= ZERO for value in repaired) and min(after) >= ZERO and
         all(a == b+repair for b, a in zip(before, after)), "all dual columns repaired exactly")
    need(upper == before_rhs + 7*repair and upper >= matrix["root_hinge_gain"],
         "exact 7e repair and feasible-root fixed-hinge lower")
    weights = save(prefix+"_DUAL_WEIGHTS.private.json.gz",
        {"eta":matrix["eta"],"y":y,"raw_z":raw_z,"nonnegative_z":z,
         "repaired_z":repaired,"repair":repair}, compress=True)
    before_file = save(prefix+"_DUAL_COLUMNS_BEFORE.private.json.gz",
                       {"columns":before,"rhs":before_rhs}, compress=True)
    after_file = save(prefix+"_DUAL_COLUMNS_AFTER.private.json.gz",
                      {"columns":after,"rhs":upper}, compress=True)
    certificate = {"verified":True,"eta":matrix["eta"],"matrix":matrix_identity,
        "dual_weights":weights,"before_columns":before_file,"after_columns":after_file,
        "columns_before":1453,"columns_after":1453,"minimum_before":min(before),
        "minimum_after":min(after),"repair":repair,"repair_row":"secondary_calls",
        "repair_rhs":F(7),"clipped_inequality_multipliers":sum(value < ZERO for value in raw_z),
        "bound_before_repair":before_rhs,"fixed_eta_gain_upper":upper,
        "known_feasible_root_hinge_gain":matrix["root_hinge_gain"],
        "upper_may_be_negative":True,"no_numerical_status_used_as_certificate":True,
        "no_policy_or_PMF_propagation":True}
    save(prefix+"_DUAL_CERTIFICATE.json", certificate)
    COUNT["certified_dual_proposals"] += 1
    return upper, certificate

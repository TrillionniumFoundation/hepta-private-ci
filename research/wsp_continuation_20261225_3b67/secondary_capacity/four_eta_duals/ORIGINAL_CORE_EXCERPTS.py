def build_matrix(legacy, nodes, budgets, root):
    cols = legacy.columns(nodes)
    need(len(cols) == 1453, "secondary variable count")
    rewards, hinges = legacy.coefficients(nodes, cols, ETA)
    objective = [checked(r-5*h-F(1,100)) for r, h in zip(rewards, hinges)]
    flows = [dict() for _ in nodes]
    for j, (node, action) in enumerate(cols):
        add(flows[node], j, ONE)
        for probability, child in nodes[node]["edges"].get(action, ()):
            add(flows[child], j, -probability)
    eq = [("secondary_flow_" + str(i), row, ONE if i == 0 else ZERO) for i, row in enumerate(flows)]
    ub = [
        ("secondary_mean", {j:-r for j,r in enumerate(rewards) if r}, -budgets["mean"]),
        ("secondary_hinge1", {j:20*h for j,h in enumerate(hinges) if h}, budgets["CVaR"]-ETA),
        ("secondary_calls", {j:ONE for j in range(len(cols))}, budgets["calls"])]
    offset = checked(-ETA/4-root["J"])
    maximum_reward = max(r for node in nodes for a in (0,4,5) for r,p in legacy.terminal_atoms(node,a) if p)
    structural_upper = checked(maximum_reward-ETA/4-F(1,100)-root["J"])
    need(structural_upper >= 0, "structural fixed-eta upper")
    return {"cols":cols,"eq":eq,"ub":ub,"objective":objective,"offset":offset,
            "rewards":rewards,"hinges":hinges,"structural_upper":structural_upper}

def packed_matrix(matrix):
    return {"schema":"hepta-secondary-capacity-eta1-matrix-v1", "nonnegative_variables":1453,
            "free_variables":0, "equalities":396, "inequalities":3, "eta":ETA,
            "columns":matrix["cols"], "objective":matrix["objective"], "offset":matrix["offset"],
            "eq":[{"label":label,"rhs":rhs,"entries":sorted(row.items())} for label,row,rhs in matrix["eq"]],
            "ub":[{"label":label,"rhs":rhs,"entries":sorted(row.items())} for label,row,rhs in matrix["ub"]]}

def dual_columns(matrix, y, z):
    need(len(y) == 396 and len(z) == 3, "dual dimensions")
    values = [-v for v in matrix["objective"]]
    for multiplier,(_,row,_) in zip(y,matrix["eq"]):
        for j,coefficient in row.items():
            values[j] = checked(values[j]+multiplier*coefficient)
    for multiplier,(_,row,_) in zip(z,matrix["ub"]):
        for j,coefficient in row.items():
            values[j] = checked(values[j]+multiplier*coefficient)
    rhs = checked(sum((v*row[2] for v,row in zip(y,matrix["eq"])),ZERO) +
                  sum((v*row[2] for v,row in zip(z,matrix["ub"])),ZERO) + matrix["offset"])
    COUNT["exact_dual_columns_checked"] += 1453
    return values,rhs

def certify_dual(matrix, y_float, z_float):
    need(len(y_float) == 396 and len(z_float) == 3 and
         all(math.isfinite(float(v)) for v in list(y_float)+list(z_float)), "finite proposed dual")
    y = [F(float(v)) for v in y_float]
    raw_z = [F(float(v)) for v in z_float]
    z = [max(v,ZERO) for v in raw_z]
    before, before_rhs = dual_columns(matrix,y,z)
    repair = max(ZERO,-min(before))
    repaired = z.copy(); repaired[2] += repair
    after, upper = dual_columns(matrix,y,repaired)
    need(all(v >= 0 for v in repaired) and min(after) >= 0 and
         all(b+repair == a for b,a in zip(before,after)), "full column repair")
    need(upper == before_rhs+matrix["ub"][2][2]*repair and upper >= 0,
         "calls repair RHS and feasible-root lower")
    save("DUAL_WEIGHTS.private.json.gz",{"y":y,"raw_z":raw_z,"nonnegative_z":z,
         "repaired_z":repaired,"repair":repair},compress=True)
    save("DUAL_COLUMNS_BEFORE.private.json.gz",{"columns":before,"rhs":before_rhs},compress=True)
    save("DUAL_COLUMNS_AFTER.private.json.gz",{"columns":after,"rhs":upper},compress=True)
    certificate = {"verified":True,"fixed_eta":ETA,"no_all_eta_upper":True,
        "minimum_before":min(before),"minimum_after":min(after),"repair":repair,
        "repair_row":"secondary_calls","repair_rhs":matrix["ub"][2][2],
        "clipped_inequality_multipliers":sum(v < 0 for v in raw_z),
        "bound_before_repair":before_rhs,"fixed_eta_gain_upper":upper}
    save("DUAL_CERTIFICATE.json",certificate)
    return upper,certificate

"""Pure Farkas proposals for the saved low-eta outer matrix.
No filesystem, solver, policy propagation, model or experiment entry.
"""
from fractions import Fraction as F
import math
ZERO, ONE = F(0), F(1)
X_COUNT, NONNEGATIVE_COUNT, N, NEQ, NUB = 1453, 1468, 1469, 401, 43
GAIN_LABELS = ("fixed_hinge_gain_0", "fixed_hinge_gain_1")
MASS_LABEL = "proved_nonnegative_mass_at_most8"
MEAN_LABEL = "mean_budget_1"
TAIL_LABEL = "VaR_secondary_interval_strict_tail"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_interval_matrix(raw, core):
    r = core.Reader(raw)
    magic = b"HEPTA-VAR-INTERVAL-OUTER-LP-V1\0"
    require(r.take(len(magic)) == magic, "saved interval matrix schema")
    n, tau, neq, nub = r.unpack(">4I")
    require((n, tau, neq, nub) == (N, NONNEGATIVE_COUNT, NEQ, NUB),
            "saved low-interval dimensions")
    groups = []
    for nr in (neq, nub):
        rows = []
        for _ in range(nr):
            length, = r.unpack(">I")
            require(1 <= length <= 100, "label extent")
            label = r.take(length).decode("ascii")
            rhs = r.rational()
            size, = r.unpack(">I")
            require(size <= n, "row extent")
            row, previous = {}, -1
            for _ in range(size):
                col, = r.unpack(">I")
                require(previous < col < n, "ordered unique column")
                value = r.rational()
                require(value != 0, "nonzero stored coefficient")
                row[col], previous = value, col
            rows.append((label, row, rhs))
        require(len({item[0] for item in rows}) == nr, "unique row labels")
        groups.append(rows)
    r.finish()
    p = {"n": n, "tau": tau, "eq": groups[0], "ub": groups[1]}
    labels = {label: i for i, (label, _, _) in enumerate(p["ub"])}
    require(all(label in labels for label in GAIN_LABELS + (MASS_LABEL, MEAN_LABEL, TAIL_LABEL)),
            "required original row labels")
    p["gain_rows"] = tuple(labels[label] for label in GAIN_LABELS)
    p["mass_row"] = labels[MASS_LABEL]
    p["mean_row"], p["tail_row"] = labels[MEAN_LABEL], labels[TAIL_LABEL]
    require(p["ub"][p["mass_row"]][1] == {j: ONE for j in range(tau)} and
            p["ub"][p["mass_row"]][2] == F(8), "original mass certificate row")
    require(p["ub"][p["tail_row"]][2] == F(1, 20), "unchanged strict-tail probability cap")
    require(all(row.get(tau, ZERO) == ZERO for _, row, _ in p["eq"]), "no equality tau")
    for i, (_, row, _) in enumerate(p["ub"]):
        require(row.get(tau, ZERO) == (ONE if i in p["gain_rows"] else ZERO),
                "only two positive free-tau coefficients")
    paired, used_x = [], set()
    for k in range(X_COUNT, NONNEGATIVE_COUNT):
        name = "secondary_nonnegative_" + str(k)
        require(name in labels, "all fifteen original defect nonnegativity rows")
        i = labels[name]
        _, row, rhs = p["ub"][i]
        require(rhs == ZERO and len(row) == 2 and row.get(k, ZERO) > ZERO,
                "defect nonnegativity row structure")
        js = [j for j in row if 0 <= j < X_COUNT]
        require(len(js) == 1 and row[js[0]] < ZERO and js[0] not in used_x,
                "one distinct x coordinate per defect component")
        j = js[0]; used_x.add(j)
        paired.append({"row": i, "x": j, "z": k, "g": row[k], "rho": -row[j]})
    p["defect_pairs"] = paired
    require(len(paired) == 15, "complete defect domain")
    return p


def normalize(problem, y, w, core):
    require(len(y) == NEQ and len(w) == NUB, "proposal dimensions")
    require(all(type(q) is F for q in y + w), "exact proposal coordinates")
    require(all(q >= ZERO for q in w), "nonnegative inequality weights")
    require(all(w[i] == ZERO for i in problem["gain_rows"]), "gain rows fixed zero")
    norm = core.checked(sum((abs(q) for q in y), ZERO) + sum(w, ZERO))
    divisor = max(ONE, norm)
    yy = [core.checked(q / divisor) for q in y]
    ww = [core.checked(q / divisor) for q in w]
    require(sum((abs(q) for q in yy), ZERO) + sum(ww, ZERO) <= ONE,
            "normalized exact absolute coefficient sum")
    return yy, ww, {"original_absolute_sum": norm, "divisor": divisor}


def analytic_proposal(problem, core):
    """One fixed mean-versus-strict-tail proposal, including all defect columns."""
    mi, ti = problem["mean_row"], problem["tail_row"]
    mean, tail = problem["ub"][mi][1], problem["ub"][ti][1]
    require(all(tail.get(j, ZERO) >= ZERO for j in range(X_COUNT)),
            "secondary strict-tail x coefficients are nonnegative")
    ratios, blocked = [], []
    for j in range(X_COUNT):
        m, t = mean.get(j, ZERO), tail.get(j, ZERO)
        if m < ZERO:
            if t == ZERO:
                blocked.append(j)
            else:
                ratios.append((core.checked(-m / t), j))
    note = {"method": "one_secondary_mean_plus_strict_tail",
            "positive_mean_columns": len(ratios) + len(blocked),
            "zero_tail_positive_mean_columns": blocked,
            "ratio_columns_checked": X_COUNT, "new_LP": 0}
    if blocked:
        note.update(available=False, reason="a positive-mean source column has zero strict tail")
        return None, None, note
    ratio = max([ZERO] + [q for q, _ in ratios])
    y, w = [ZERO] * NEQ, [ZERO] * NUB
    w[mi], w[ti] = ONE, ratio
    cancellations = []
    for d in problem["defect_pairs"]:
        j, k, g, rho = d["x"], d["z"], d["g"], d["rho"]
        mj, mk = mean.get(j, ZERO), mean.get(k, ZERO)
        tj, tk = tail.get(j, ZERO), tail.get(k, ZERO)
        require(core.checked(g * mj + rho * mk) == ZERO and
                core.checked(g * tj + rho * tk) == ZERO,
                "exact paired secondary lift for mean and strict tail")
        cx = core.checked(mj + ratio * tj)
        cz = core.checked(mk + ratio * tk)
        require(cx >= ZERO and cz <= ZERO, "paired pre-cancellation signs")
        weight = core.checked(-cz / g)
        w[d["row"]] = weight
        require(core.checked(cx - weight * rho) == ZERO and
                core.checked(cz + weight * g) == ZERO,
                "defect pair exact cancellation")
        cancellations.append({"x": j, "z": k, "row": d["row"], "weight": weight})
    note.update(available=True, ratio=ratio,
                maximizing_ratio_columns=[j for q, j in ratios if q == ratio],
                defect_cancellations=cancellations,
                unnormalized_rhs=core.checked(problem["ub"][mi][2] +
                                              ratio * problem["ub"][ti][2]))
    yy, ww, normalization = normalize(problem, y, w, core)
    note["normalization"] = normalization
    return yy, ww, note


def proposal_lp(problem, np, sparse):
    """A bounded numerical proposal only: 845 variables, 1469 inequalities."""
    nvar = 2 * NEQ + NUB
    rr, cc, values = [], [], []
    objective = [0.0] * nvar
    for i, (_, row, rhs) in enumerate(problem["eq"]):
        objective[i], objective[NEQ + i] = float(rhs), -float(rhs)
        for j, q in sorted(row.items()):
            require(j < NONNEGATIVE_COUNT, "no equality free-tau term")
            rr.extend((j, j)); cc.extend((i, NEQ + i))
            values.extend((-float(q), float(q)))
    for i, (_, row, rhs) in enumerate(problem["ub"]):
        k = 2 * NEQ + i
        objective[k] = float(rhs)
        for j, q in sorted(row.items()):
            if j == NONNEGATIVE_COUNT:
                require(i in problem["gain_rows"] and q == ONE, "bound-zero gain tau")
                continue
            rr.append(j); cc.append(k); values.append(-float(q))
    for k in range(nvar):
        rr.append(NONNEGATIVE_COUNT); cc.append(k); values.append(1.0)
    require(nvar == 845 and all(math.isfinite(v) for v in values + objective),
            "finite fixed proposal data")
    matrix = sparse.csc_matrix((values, (rr, cc)), shape=(NONNEGATIVE_COUNT + 1, nvar))
    bounds = [(0.0, None)] * nvar
    for i in problem["gain_rows"]:
        bounds[2 * NEQ + i] = (0.0, 0.0)
    rhs = np.zeros(NONNEGATIVE_COUNT + 1, dtype=np.float64)
    rhs[-1] = 1.0
    return {"c": np.asarray(objective, dtype=np.float64), "A_ub": matrix, "b_ub": rhs,
            "bounds": bounds}, {"variables": nvar, "inequalities": NONNEGATIVE_COUNT + 1,
                              "equalities": 0, "two_gain_coordinates_fixed_zero": True,
                              "zero_vector_exactly_feasible": True}


def exact_proposal_from_vector(problem, value, core):
    require(value is not None and len(value) == 2 * NEQ + NUB, "complete proposal vector")
    floats = [float(q) for q in value]
    require(all(math.isfinite(q) for q in floats), "finite binary64 proposal vector")
    exact = [F(q) for q in floats]
    y = [core.checked(exact[i] - exact[NEQ + i]) for i in range(NEQ)]
    signed_w = exact[2 * NEQ:]
    w = [max(ZERO, q) for q in signed_w]
    for i in problem["gain_rows"]:
        w[i] = ZERO
    yy, ww, norm = normalize(problem, y, w, core)
    return yy, ww, {"binary64_split_vector": exact,
                    "signed_inequality_coordinates": signed_w,
                    "rule": "y=y_plus-y_minus; clip inequality weights; force both gain weights zero",
                    "normalization": norm}


def repair_data(problem, y, w, before, rhs_before, core):
    require(len(before) == N and before[NONNEGATIVE_COUNT] == ZERO, "free-tau cancellation")
    require(all(q >= ZERO for q in w), "nonnegative pre-repair weights")
    r = core.checked(max(ZERO, -min(before[:NONNEGATIVE_COUNT])))
    fixed = list(w)
    fixed[problem["mass_row"]] = core.checked(fixed[problem["mass_row"]] + r)
    return fixed, {"repair": r, "rhs_before": rhs_before,
                   "rhs_after_expected": core.checked(rhs_before + F(8) * r),
                   "mass_row": problem["mass_row"],
                   "post_repair_normalized_LP_feasibility_claim": False}


def validate_certificate(problem, y, w, before, after, rhs_before, rhs_after, repair, core):
    require(len(y) == NEQ and len(w) == NUB and len(before) == len(after) == N, "certificate extent")
    require(all(q >= ZERO for q in w), "all nonnegative inequality weights")
    require(all(w[i] == ZERO for i in problem["gain_rows"]), "both gain weights remain zero")
    require(before[NONNEGATIVE_COUNT] == after[NONNEGATIVE_COUNT] == ZERO,
            "exact free-tau coefficient zero")
    require(all(q >= ZERO for q in after[:NONNEGATIVE_COUNT]), "all exact nonnegative columns")
    require(all(after[j] == before[j] + repair for j in range(NONNEGATIVE_COUNT)),
            "same original unit mass column repair")
    require(rhs_after == core.checked(rhs_before + F(8) * repair), "exact repaired RHS")
    return {"valid_nonnegative_linear_combination": True,
            "contradiction": rhs_after < ZERO,
            "rhs": rhs_after, "minimum_column_before": min(before[:NONNEGATIVE_COUNT]),
            "minimum_column_after": min(after[:NONNEGATIVE_COUNT]),
            "free_tau_coefficient": after[NONNEGATIVE_COUNT],
            "strict_negative_rhs_required": True, "numeric_solver_status_is_not_evidence": True}

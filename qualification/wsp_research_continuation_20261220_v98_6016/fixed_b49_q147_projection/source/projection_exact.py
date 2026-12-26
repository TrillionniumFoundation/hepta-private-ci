"""Exact certificates for one fixed-feature Euclidean Q147 projection proposal.

No NumPy, optimizer, model, filesystem, or runtime import occurs here. The
numerical proposal is untrusted. All certificate arithmetic uses exact rational
values represented by finite IEEE words and the original saved rows.
"""
from fractions import Fraction as F

import ray_exact as IEEE

ZERO = F(0)
HALF = F(1, 2)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def dot_sparse(coefficients, vector):
    previous = -1
    answer = ZERO
    for index, value in coefficients:
        need(type(index) is int and previous < index < len(vector),
             "ordered distinct sparse coordinate")
        need(type(value) is F and value != 0, "nonzero exact sparse coefficient")
        answer += value * vector[index]
        previous = index
    return answer


def comparison_row(hidden49, fixed_scores6, desired, other, parent, target,
                   source_id, ordinal):
    """gap(theta)=a.theta-b, with actual retained B machine return words.

    Logical Q storage is three blocks (48 weights, then bias). STOP is exactly
    zero. Actions 4/5 are fixed original B returns, not an exact sigmoid model.
    """
    need(len(hidden49) == 49 and hidden49[-1] == 1
         and all(type(x) is F and abs(x) <= 1 for x in hidden49),
         "original exact bounded H49")
    need(len(parent) == len(target) == 147, "fixed Q147 axis")
    need(type(desired) is int and type(other) is int
         and 0 <= desired < 6 and 0 <= other < 6 and desired != other,
         "distinct original six-action indices")
    scores = IEEE.words64(fixed_scores6, 6)
    need(scores[0] == 0 and scores[4] == -scores[5], "fixed paired B returns")
    coefficients = {}
    constant = ZERO
    for action, sign in ((desired, 1), (other, -1)):
        if 1 <= action <= 3:
            start = 49 * (action - 1)
            for j, value in enumerate(hidden49):
                if value:
                    coefficients[start+j] = F(sign) * value
        elif action >= 4:
            constant += F(sign) * scores[action]
    ordered = tuple(sorted(coefficients.items()))
    b = -constant
    alpha = dot_sparse(ordered, parent) - b
    beta = dot_sparse(ordered, tuple(q-p for p, q in zip(parent, target)))
    strict = other < desired
    need(alpha >= 0 and (not strict or alpha > 0),
         "original parent belongs to every half-margin constraint")
    return dict(ordinal=ordinal, source=source_id, desired=desired, other=other,
                strict=strict, coefficients=ordered, b=b, alpha=alpha,
                beta=beta, half_rhs=b+HALF*alpha, translated_rhs=-HALF*alpha)


def compile_rows(records, parent_raw, target_raw, checkpoint=lambda: None):
    parent, target = IEEE.words64(parent_raw, 147), IEEE.words64(target_raw, 147)
    rows = []
    for family, source_id, hidden, b_scores, _qb_scores, desired, legal in records:
        checkpoint()
        need(len(legal) == 6 and all(type(x) is bool for x in legal)
             and type(desired) is int and 0 <= desired < 6 and legal[desired],
             "unchanged original desired action and legal mask")
        for other in range(6):
            if legal[other] and other != desired:
                rows.append(comparison_row(hidden, b_scores, desired, other,
                            parent, target, family+":"+source_id, len(rows)))
    return rows


def original_ray_record(row):
    return dict(alpha=str(row["alpha"]), beta=str(row["beta"]), strict=row["strict"],
                witness=dict(source=row["source"], desired=row["desired"],
                             other=row["other"]))


def row_record(row):
    return dict(ordinal=row["ordinal"], source=row["source"], desired=row["desired"],
                other=row["other"], strict=row["strict"], b=str(row["b"]),
                alpha=str(row["alpha"]), beta=str(row["beta"]),
                half_rhs=str(row["half_rhs"]), translated_rhs=str(row["translated_rhs"]),
                coefficients=[[j, str(value)] for j, value in row["coefficients"]])


def ceil_binary64(value):
    """Least finite binary64 >= rational value; no float-based decision."""
    need(type(value) is F, "exact rational directed numerical RHS")
    raw = IEEE.round_binary(value)
    if IEEE.finite_word(raw) < value:
        bits = int.from_bytes(raw, "little")
        bits = bits-1 if bits >> 63 else bits+1
        raw = bits.to_bytes(8, "little")
    need(IEEE.finite_word(raw) >= value, "directed RHS is conservative")
    return raw


def numerical_problem_words(rows, parent_raw, target_raw, checkpoint=lambda: None):
    """One F64 encoding, with a separately exact acceptance problem.

    A entries are original F64 H values or their negations. Constant rows are
    checked exactly and omitted only from the numerical solver, with retained
    original positions and zero dual values. The target displacement is RN64;
    its error is retained and is never described as an exact conversion.
    """
    parent, target = IEEE.words64(parent_raw, 147), IEEE.words64(target_raw, 147)
    exact_d = tuple(q-p for p, q in zip(parent, target))
    displacement = b"".join(IEEE.round_binary(value) for value in exact_d)
    d_stored = IEEE.words64(displacement, 147)
    active, constant, matrix, rhs = [], [], bytearray(), bytearray()
    coefficient_words = {}
    for row in rows:
        checkpoint()
        need(row["ordinal"] == len(active)+len(constant), "complete original row ordering")
        if not row["coefficients"]:
            need(row["translated_rhs"] <= 0, "exact constant constraint feasible")
            constant.append(row["ordinal"])
            continue
        active.append(row["ordinal"])
        row_bytes = bytearray(147*8)
        for j,value in row["coefficients"]:
            if value not in coefficient_words:
                word = IEEE.round_binary(value)
                need(IEEE.finite_word(word) == value, "exact original coefficient F64 encoding")
                coefficient_words[value] = word
                need(len(coefficient_words) <= 2*1241*49, "fixed coefficient encoding cache bound")
            row_bytes[j*8:(j+1)*8] = coefficient_words[value]
        matrix.extend(row_bytes)
        word = ceil_binary64(row["translated_rhs"])
        need(IEEE.finite_word(word) <= 0, "numeric parent z=0 remains feasible")
        rhs.extend(word)
    return dict(matrix=bytes(matrix), rhs=bytes(rhs), displacement=displacement,
                numerical_row_ordinals=active, exact_constant_row_ordinals=constant,
                exact_center_difference=[str(x) for x in exact_d],
                center_conversion_error=[str(y-x) for x,y in zip(exact_d,d_stored)])


def one_stored_candidate(parent_raw, numerical_displacement_raw):
    """Sole checkpoint proposal: RN64(parent + single returned solver z).

    Raw z is not a second checkpoint. There is no clipping, second solver,
    quantization retry, or fallback candidate. A zero displacement preserves
    the original parent word, including negative zero.
    """
    parent = IEEE.words64(parent_raw, 147)
    displacement = IEEE.words64(numerical_displacement_raw, 147)
    ideal = tuple(p+z for p,z in zip(parent, displacement))
    raw = b"".join(parent_raw[8*j:8*j+8] if displacement[j] == 0
                   else IEEE.round_binary(value) for j,value in enumerate(ideal))
    stored = IEEE.words64(raw, 147)
    return raw, dict(ideal=[str(x) for x in ideal],
                     error=[str(x-y) for x,y in zip(stored,ideal)],
                     rule="one exact sum parent+returned-z, then RN64 ties-to-even",
                     checkpoint_candidates=1, feasibility_repair=False)


def expand_nonnegative_dual(raw_numerical_multipliers, active_ordinals, row_count):
    """A valid dual trial point, not a claim that the solver supplied KKT.

    Negative finite multipliers are replaced by zero; constant rows get zero.
    Raw multipliers remain separate. No active-set re-solve is performed.
    """
    raw = IEEE.words64(raw_numerical_multipliers, len(active_ordinals))
    need(len(active_ordinals) <= row_count
         and active_ordinals == sorted(set(active_ordinals))
         and all(type(j) is int and 0 <= j < row_count for j in active_ordinals),
         "one-to-one retained numerical row map")
    values = [ZERO] * row_count
    negatives = []
    for j,value in zip(active_ordinals,raw):
        if value < 0:
            negatives.append(j)
        else:
            values[j] = value
    encoded = b"".join(IEEE.round_binary(x) for x in values)
    need(IEEE.words64(encoded,row_count) == tuple(values), "dual clamp exact encoding")
    return encoded, dict(negative_finite_multipliers_zeroed=negatives,
                         omitted_constant_multipliers_zero=True,
                         dual_feasibility_not_solver_optimality=True)


def primal_dual_certificate(rows, stored_raw, parent_raw, target_raw, dual_raw,
                            checkpoint=lambda: None):
    """All four KKT conditions and the weak-duality gap checked exactly."""
    theta = IEEE.words64(stored_raw,147)
    parent, target = IEEE.words64(parent_raw,147), IEEE.words64(target_raw,147)
    dual = IEEE.words64(dual_raw,len(rows))
    need(all(value >= 0 for value in dual), "nonnegative exact dual point")
    displacement = tuple(x-p for x,p in zip(theta,parent))
    v = [ZERO]*147
    slacks, original_gaps, violations, strict_failures = [], [], [], []
    dual_linear = ZERO
    complementarity = ZERO
    for ordinal,(row,lam) in enumerate(zip(rows,dual)):
        checkpoint()
        need(row["ordinal"] == ordinal, "original complete constraint ordinal")
        slack = dot_sparse(row["coefficients"],displacement)-row["translated_rhs"]
        original_gap = slack+HALF*row["alpha"]
        slacks.append(slack)
        original_gaps.append(original_gap)
        if slack < 0:
            violations.append(ordinal)
        if original_gap < 0 or (row["strict"] and original_gap <= 0):
            strict_failures.append(ordinal)
        if lam:
            for j,value in row["coefficients"]:
                v[j] += lam*value
            dual_linear += lam*(row["translated_rhs"]-row["beta"])
            complementarity += lam*slack
    primal = HALF*sum(((x-q)**2 for x,q in zip(theta,target)),ZERO)
    dual_value = dual_linear-HALF*sum((x*x for x in v),ZERO)
    stationarity = tuple(x-q-w for x,q,w in zip(theta,target,v))
    stationarity2 = sum((x*x for x in stationarity),ZERO)
    raw_gap = primal-dual_value
    need(raw_gap == HALF*stationarity2+complementarity,
         "exact primal-dual decomposition identity")
    feasible = not violations and not strict_failures
    if feasible:
        need(raw_gap >= 0 and complementarity >= 0,
             "weak duality of the original exact convex problem")
    lower_bound = max(ZERO,dual_value)
    gap = primal-lower_bound
    exact_kkt = feasible and stationarity2 == 0 and complementarity == 0
    if exact_kkt:
        need(gap == 0, "exact optimality has zero certified gap")
    return dict(exact_primal_feasible=feasible, dual_nonnegative=True,
                violated_half_margin_ordinals=violations,
                violated_original_first_legal_ordinals=strict_failures,
                half_margin_slacks=[str(x) for x in slacks],
                original_action_gaps=[str(x) for x in original_gaps],
                primal_objective=str(primal), dual_objective=str(dual_value),
                certified_lower_bound=str(lower_bound), raw_primal_dual_gap=str(raw_gap),
                certified_gap=str(gap) if feasible else None,
                complementarity_sum=str(complementarity),
                stationarity=[str(x) for x in stationarity],
                stationarity_squared=str(stationarity2),
                exact_KKT_optimum=exact_kkt,
                candidate_to_exact_projection_squared_upper=str(2*gap) if feasible else None,
                scope="fixed B returns and exact saved-H halfspaces; not Actor or NDU optimality")


def acceptance(certificate, parent_raw, target_raw, stored_raw, parent_body,
               fixed_b_body, ray_raw, squared_radii, gap_abs, gap_rel):
    need(type(gap_abs) is F and type(gap_rel) is F and gap_abs >= 0 and gap_rel >= 0,
         "fixed nonnegative exact gap tolerances")
    need(len(squared_radii) == 2 and all(type(r) is F and r >= 0 for r in squared_radii),
         "both original exact joint radii")
    body = IEEE.replace_q147(fixed_b_body,stored_raw)
    joint_norm = IEEE.squared_distance(parent_body,body)
    parent_objective = HALF*IEEE.squared_distance(parent_raw,target_raw)
    ray_objective = HALF*IEEE.squared_distance(ray_raw,target_raw)
    primal = F(certificate["primal_objective"])
    threshold = gap_abs+gap_rel*parent_objective
    feasible = certificate["exact_primal_feasible"]
    gap_ok = feasible and F(certificate["certified_gap"]) <= threshold
    radius_ok = all(joint_norm <= r for r in squared_radii)
    improved = primal < parent_objective and primal < ray_objective
    return body, dict(exact_half_margin_feasible=feasible,
        exact_original_full196_radius_pass=radius_ok, gap_tolerance_pass=gap_ok,
        strictly_closer_to_original_Q_than_parent_and_retained_ray=improved,
        parent_objective=str(parent_objective), retained_ray_objective=str(ray_objective),
        stored_joint_norm2=str(joint_norm), squared_radii=[str(x) for x in squared_radii],
        exact_gap_threshold=str(threshold),
        eligible_for_separate_machine_review=feasible and radius_ok and gap_ok and improved,
        exact_KKT_optimum=certificate["exact_KKT_optimum"],
        actual_Actor_verified=False, actual_PMF_quality_verified=False,
        new_confirmatory_quality_used_for_selection=False)

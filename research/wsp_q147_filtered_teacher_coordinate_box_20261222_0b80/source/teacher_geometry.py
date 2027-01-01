"""Unexecuted exact coordinate-box and first-index teacher contracts."""
from fractions import Fraction as F
import math
import struct

MUTABLE = tuple(i for row in range(3) for i in (*range(48*row, 48*(row+1)), 192+row))
PROTECTED = tuple(i for i in range(196) if i not in MUTABLE)
EARLIER_MARGIN = F(1, 1 << 40)
MAX_ROWS = 107085
MAX_NONZERO_PER_ROW = 98


def need(ok, message):
    if not ok:
        raise ValueError(message)


def words(raw, n):
    need(type(raw) is bytes and len(raw) == 8*n, 'exact finite word extent')
    answer = struct.unpack('<'+'d'*n, raw)
    need(all(math.isfinite(x) for x in answer), 'finite original parameter/feature words')
    return answer


def geometry(parent_raw, reference_raw, work):
    parent, reference = words(parent_raw, 196), words(reference_raw, 196)
    need(all(parent_raw[8*i:8*i+8] == reference_raw[8*i:8*i+8] for i in PROTECTED), '49 protected Belief words')
    need(all(abs(x) <= 16 for x in parent+reference), 'bounded original parameter words')
    p = tuple(F(parent[i]) for i in MUTABLE)
    d = tuple(work.sub(F(reference[i]), F(parent[i])) for i in MUTABLE)
    norm = work.sum(work.mul(x, x) for x in d)
    rho = work.div(work.sum(work.mul(x, x) for x in p), F(4))
    need(0 < norm <= rho, 'nonzero original reference within its exact radius')
    return dict(parent=p, delta=d, norm=norm, rho=rho,
        objective=tuple(work.div(work.mul(x, x), norm) for x in d), protected=PROTECTED)


def validate_mask(mask, teacher):
    need(type(mask) is list and len(mask) == 6 and all(type(x) is bool for x in mask), 'six strict boolean legal mask')
    need(type(teacher) is int and 0 <= teacher < 6 and mask[teacher], 'fixed legal teacher action')


def affine_state(parameter, hidden_raw, parent_q_raw, work):
    h = words(hidden_raw, 48)
    q = words(parent_q_raw, 6)
    need(all(-1 <= x <= 1 for x in h), 'cached tanh48 domain')
    need(q[0] == 0 and -1 <= q[4] <= 1 and -1 <= q[5] <= 1, 'protected terminal score domain')
    feature = tuple(F(x) for x in h)+(F(1),)
    base = [F(0)]*4+[F(q[4]), F(q[5])]
    coefficients = [{} for _ in range(6)]
    for a in range(1, 4):
        offset = 49*(a-1)
        base[a] = work.sum(work.mul(parameter['parent'][offset+k], feature[k]) for k in range(49))
        for k in range(49):
            value = work.mul(parameter['delta'][offset+k], feature[k])
            if value:
                coefficients[a][offset+k] = value
    return base, coefficients


def comparison_rows(parameter, hidden_raw, parent_q_raw, mask, teacher, work):
    """Au<=b; positive fixed margin only against earlier legal competitors."""
    validate_mask(mask, teacher)
    base, coefficients = affine_state(parameter, hidden_raw, parent_q_raw, work)
    result = []
    for other in range(6):
        if not mask[other] or other == teacher:
            continue
        columns = sorted(set(coefficients[other]) | set(coefficients[teacher]))
        values = [(j, work.sub(coefficients[other].get(j, F(0)), coefficients[teacher].get(j, F(0)))) for j in columns]
        values = [(j, v) for j, v in values if v]
        margin = EARLIER_MARGIN if other < teacher else F(0)
        need(len(values) <= MAX_NONZERO_PER_ROW, 'at most two fixed affine blocks')
        result.append(dict(teacher=teacher, competitor=other, earlier=other < teacher,
            margin=margin, coefficients=tuple(values), bound=work.sub(work.sub(base[teacher], base[other]), margin)))
    need(len(result) <= 5, 'all and only legal competing actions')
    return result


def solver_row(row, work):
    """Finite scaled float proposal encoding; exact original row remains authority."""
    coefficients = row['coefficients']
    scale = max([F(1), abs(row['bound'])]+[abs(v) for _, v in coefficients])
    encoded = [(j, float(work.div(v, scale))) for j, v in coefficients]
    need(all(math.isfinite(v) and v != 0 for _, v in encoded), 'no nonzero coefficient silently underflows')
    bound = float(work.div(row['bound'], scale))
    need(math.isfinite(bound) and (row['bound'] == 0 or bound != 0), 'finite non-underflowing proposal bound')
    return encoded, bound, scale


def serialize(parent_raw, reference_raw, u_values, parameter, work):
    need(type(u_values) in (list, tuple) and len(u_values) == 147, 'complete solver coordinate vector')
    need(all(type(x) is float and math.isfinite(x) and 0 <= x <= 1 for x in u_values), 'no clipped or tolerance-only box point')
    body = bytearray(parent_raw)
    for j, (word, d, value) in enumerate(zip(MUTABLE, parameter['delta'], u_values)):
        if not d or value == 0:
            continue
        if value == 1:
            body[8*word:8*word+8] = reference_raw[8*word:8*word+8]
        else:
            exact = work.add(parameter['parent'][j], work.mul(F(value), d))
            body[8*word:8*word+8] = struct.pack('<d', float(exact))
    result = bytes(body)
    verify_box(parent_raw, reference_raw, result, parameter, work)
    return result


def verify_box(parent_raw, reference_raw, candidate_raw, parameter, work):
    candidate = words(candidate_raw, 196)
    need(all(candidate_raw[8*i:8*i+8] == parent_raw[8*i:8*i+8] for i in PROTECTED), 'all protected bytes unchanged')
    delta = []
    for j, i in enumerate(MUTABLE):
        value = work.sub(F(candidate[i]), parameter['parent'][j])
        d = parameter['delta'][j]
        need(min(F(0), d) <= value <= max(F(0), d), 'serialized coordinate inside exact original segment')
        if not d:
            need(candidate_raw[8*i:8*i+8] == parent_raw[8*i:8*i+8], 'zero numerical direction retains original word')
        delta.append(value)
    norm = work.sum(work.mul(x, x) for x in delta)
    need(norm <= parameter['norm'] <= parameter['rho'], 'serialized exact edit budget')
    return dict(norm_squared=norm, reference_norm_squared=parameter['norm'], rho_squared=parameter['rho'],
        protected_words=49, coordinate_segments_checked=147, actual_producer_checked=False)


def independently_check_serialized_state(candidate_raw, hidden_raw, parent_q_raw, mask, teacher, work, *, raise_on_failure=True):
    """Direct absolute dot reference, independent of the sparse LP row assembly."""
    validate_mask(mask, teacher)
    body, hidden, parent_q = words(candidate_raw, 196), words(hidden_raw, 48), words(parent_q_raw, 6)
    need(all(-1 <= h <= 1 for h in hidden), 'bounded cached tanh')
    scores = [F(0), F(0), F(0), F(0), F(parent_q[4]), F(parent_q[5])]
    for action in (1, 2, 3):
        start = 48*(action-1)
        scores[action] = work.add(F(body[192+action-1]),
            work.sum(work.mul(F(body[start+k]), F(hidden[k])) for k in range(48)))
    valid = [a for a in range(6) if mask[a]]
    winner = max(valid, key=lambda a: (scores[a], -a))
    failed = []
    for other in valid:
        if other == teacher:
            continue
        margin = EARLIER_MARGIN if other < teacher else F(0)
        if work.sub(scores[teacher], scores[other]) < margin:
            failed.append(other)
    if raise_on_failure:
        need(winner == teacher, 'exact rational first-index teacher winner')
        need(not failed, 'serialized earlier-margin/nonstrict-later contract')
    return dict(comparisons=len(valid)-1, exact_teacher_match=winner == teacher,
        fixed_margin_passed=not failed, failed_competitors=failed, exact_winner=winner,
        actual_producer_checked=False)


def retention_dual_upper_bound(rows, nonnegative_multipliers, weights, work):
    need(len(rows) == len(nonnegative_multipliers) <= MAX_ROWS and len(weights) == 147, 'complete dual row axis')
    need(all(type(y) is F and y >= 0 for y in nonnegative_multipliers), 'exact nonnegative dual proposal')
    aty = [F(0)]*147
    value = F(0)
    for row, y in zip(rows, nonnegative_multipliers):
        if y:
            value = work.add(value, work.mul(y, row['bound']))
            for j, a in row['coefficients']:
                aty[j] = work.add(aty[j], work.mul(y, a))
    return work.add(value, work.sum(max(F(0), work.sub(w, v)) for w, v in zip(weights, aty)))

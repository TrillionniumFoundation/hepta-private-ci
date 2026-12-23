"""Eight fixed scalar residual-bound examples; no models, sampling, or floats."""
from fractions import Fraction as F


def psum(*polys):
    n = max(map(len, polys))
    return tuple(sum((p[i] if i < len(p) else F(0) for p in polys), F(0))
                 for i in range(n))


def pmul(p, q):
    out = [F(0)] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            out[i + j] += a * b
    return tuple(out)


def pscale(a, p):
    return tuple(a * x for x in p)


def reference(p, theta, work):
    work['polynomial_reference_calls'] += 1
    value = sum((a * theta ** i for i, a in enumerate(p)), F(0))
    grad = sum((i * p[i] * theta ** (i - 1) for i in range(1, len(p))), F(0))
    return value, grad


def leaf(v, g, ev, eg):
    assert all(isinstance(x, F) for x in (v, g, ev, eg))
    assert ev >= 0 and eg >= 0
    return dict(v=v, g=g, ev=ev, eg=eg)


def implicit_gate(lo, hi, lower, work):
    work['implicit_gate_calls'] += 1
    assert all(isinstance(x, F) for x in (lo, hi, lower))
    if lo > hi or lower <= 0:
        raise ValueError('unverified_unique_root_or_denominator')
    return dict(root_interval=[lo, hi], denominator_lower=lower)


def bounded_node(ch, v, g, ahat, th, al, delta, eta, a, b, c, work):
    n = len(ch)
    assert n > 0 and len(al) == len(a) == len(b) == len(c) == n
    assert all(len(row) == n for row in c)
    scalars = [v, g, ahat, th, delta, eta, *al, *a, *b]
    flat_c = [x for row in c for x in row]
    assert all(isinstance(x, F) for x in scalars + flat_c)
    assert all(x >= 0 for x in [delta, eta, *a, *b, *flat_c])
    work['bounded_node_calls'] += 1
    r = v - ahat
    k = g - th - sum((al[i] * ch[i]['g'] for i in range(n)), F(0))
    assert abs(r) <= delta and abs(k) <= eta
    ev = delta + sum((a[j] * ch[j]['ev'] for j in range(n)), F(0))
    carried = sum((a[j] * ch[j]['eg'] for j in range(n)), F(0))
    mixed = sum((b[j] * ch[j]['ev'] for j in range(n)), F(0))
    cross = sum((c[i][j] * abs(ch[i]['g']) * ch[j]['ev']
                 for i in range(n) for j in range(n)), F(0))
    out = leaf(v, g, ev, eta + carried + mixed + cross)
    out.update(r=r, k=k, delta=delta, eta=eta, a=a, b=b, c=c,
               H=[abs(x['g']) for x in ch],
               gradient_parts=dict(local=eta, carried=carried, mixed=mixed, cross=cross))
    return out


def common(true, expected_true, child_true, ch, root, errors, bounds, residual):
    assert len(child_true) == len(ch)
    rows = []
    def add(label, actual, expected):
        rows.append((label, actual, expected))
    add('reference_value', true[0], expected_true[0])
    add('reference_gradient', true[1], expected_true[1])
    add('leaf_value_errors', [abs(x['v'] - y[0]) for x, y in zip(ch, child_true)],
        [x['ev'] for x in ch])
    add('leaf_gradient_errors', [abs(x['g'] - y[1]) for x, y in zip(ch, child_true)],
        [x['eg'] for x in ch])
    add('root_value_residual', root['r'], residual[0])
    add('root_gradient_residual', root['k'], residual[1])
    ev, eg = abs(root['v'] - true[0]), abs(root['g'] - true[1])
    add('value_error', ev, errors[0])
    add('gradient_error', eg, errors[1])
    add('value_bound', root['ev'], bounds[0])
    add('gradient_bound', root['eg'], bounds[1])
    add('value_covered', ev <= root['ev'], True)
    add('gradient_covered', eg <= root['eg'], True)
    evidence = dict(true=true, candidate=root, children=ch, true_children=child_true,
                    actual_errors=[ev, eg])
    return rows, evidence


def exercise(emit):
    work = dict(bounded_node_calls=0, polynomial_reference_calls=0,
                implicit_reference_calls=0, implicit_gate_calls=0,
                model_calls=0, rng_calls=0, optimizer_steps=0)
    z = F(0)
    def ref(p):
        return reference(p, z, work)
    def node(ch, v, g, ah, th, al, de, et, a, b, c):
        return bounded_node(ch, v, g, ah, th, al, de, et, a, b, c, work)
    base = (F(1), F(1))
    truth = ref(pscale(F(2), psum(base, base)))
    ch = [leaf(F(3, 4), F(3, 4), F(1, 4), F(1, 4)) for _ in range(2)]
    root = node(ch, F(3), F(3), F(2) * sum(x['v'] for x in ch), z,
                [F(2)] * 2, z, z, [F(2)] * 2, [z] * 2, [[z] * 2 for _ in range(2)])
    rows, ev = common(truth, (F(4), F(4)), [(F(1), F(1))] * 2, ch, root,
                      (F(1), F(1)), (F(1), F(1)), (z, z))
    wrong = sum((F(1, 2) * x['ev'] for x in ch), z)
    rows.append(('physical_weights_understate_error', wrong < abs(root['v'] - truth[0]), True))
    ev['wrong_physical_bound'] = wrong
    emit('C1', rows, ev)

    p, not_p = (F(1, 2), F(1, 4)), (F(1, 2), F(-1, 4))
    mixture = psum(p, pscale(F(-1), not_p))
    truth = ref(mixture)
    ch = [leaf(F(3, 4), z, F(1, 4), z), leaf(F(-3, 4), z, F(1, 4), z)]
    root = node(ch, z, F(3, 8), sum((F(1, 2) * x['v'] for x in ch), z),
                (ch[0]['v'] - ch[1]['v']) / 4, [F(1, 2)] * 2,
                z, z, [F(1, 2)] * 2, [F(1, 4)] * 2, [[z] * 2 for _ in range(2)])
    c2_bound = root['eg']
    rows, ev = common(truth, (z, F(1, 2)), [(F(1), z), (F(-1), z)], ch, root,
                      (z, F(1, 8)), (F(1, 4), F(1, 8)), (z, z))
    wrong = root['eg'] - root['gradient_parts']['mixed']
    rows.append(('omitting_mixed_derivative_understates', wrong < abs(root['g'] - truth[1]), True))
    ev['wrong_without_b'] = wrong
    emit('C2', rows, ev)

    ch = [leaf(z, F(1, 2), F(1), F(1, 2)) for _ in range(2)]
    root = node(ch, z, F(1, 2), z, z, [F(1, 2)] * 2, z, z,
                [F(1)] * 2, [z] * 2, [[F(3, 4)] * 2 for _ in range(2)])
    # Independent reference: rational root and differentiated scalar defining equation.
    work['implicit_reference_calls'] += 1
    y, mprime = F(4, 3), F(1)
    fy = F(1) - F(3, 8) * y
    truth = (y, mprime / fy)
    rows, ev = common(truth, (F(4, 3), F(2)), [(F(1), F(1))] * 2, ch, root,
                      (F(4, 3), F(3, 2)), (F(2), F(5, 2)), (z, z))
    f = lambda yy, mm: yy - mm - F(3, 16) * yy * yy
    rows.extend([
        ('lower_endpoint_F_range', [f(z, F(1)), f(z, z)], [F(-1), z]),
        ('upper_endpoint_F_range', [f(y, F(1)), f(y, z)], [z, F(1)]),
        ('Fy_range', [fy, F(1)], [F(1, 2), F(1)]),
        ('candidate_branch_equation', f(z, z), z),
        ('reference_branch_equation', f(y, F(1)), z),
        ('reference_derivative_equation', fy * truth[1] - mprime, z),
        ('a_from_positive_denominator', F(1, 2) / fy, F(1)),
        ('c_from_positive_denominator', F(3, 32) / fy ** 3, F(3, 4)),
        ('omitting_child_cross_understates', root['eg'] - root['gradient_parts']['cross']
         < abs(root['g'] - truth[1]), True)])
    ev['domain'] = dict(child_box=[[z, F(1)]] * 2, **implicit_gate(z, y, F(1, 2), work))
    emit('C3', rows, ev)

    child = leaf(F(1), F(1), z, z)
    mid = node([child], F(13, 4), F(7, 2), F(3) * child['v'], z,
               [F(3)], F(1, 4), F(1, 2), [F(3)], [z], [[z]])
    root = node([mid], F(51, 8), F(29, 4), F(2) * mid['v'], z,
                [F(2)], F(1, 8), F(1, 4), [F(2)], [z], [[z]])
    truth = ref(pscale(F(6), base))
    rows, ev = common(truth, (F(6), F(6)), [(F(3), F(3))], [mid], root,
                      (F(3, 8), F(5, 4)), (F(5, 8), F(5, 4)), (F(-1, 8), F(1, 4)))
    rows.extend([
        ('middle_value_residual', mid['r'], F(1, 4)),
        ('middle_gradient_residual', mid['k'], F(1, 2)),
        ('middle_value_bound', mid['ev'], F(1, 4)),
        ('middle_gradient_bound', mid['eg'], F(1, 2)),
        ('opposite_value_residual_signs_preserved', mid['r'] > 0 and root['r'] < 0, True)])
    ev['middle'] = mid
    emit('C4', rows, ev)

    truth = ref(pmul(base, (F(2), F(1))))
    ch = [leaf(F(3, 4), F(1), F(1, 4), z), leaf(F(7, 4), F(1), F(1, 4), z)]
    root = node(ch, F(21, 16), F(5, 2), ch[0]['v'] * ch[1]['v'], z,
                [ch[1]['v'], ch[0]['v']], z, z, [F(2), F(1)], [z] * 2,
                [[z, F(1)], [F(1), z]])
    rows, ev = common(truth, (F(2), F(3)), [(F(1), F(1)), (F(2), F(1))], ch, root,
                      (F(11, 16), F(1, 2)), (F(3, 4), F(1, 2)), (z, z))
    rows.extend([
        ('child_cross_matrix', root['c'], [[z, F(1)], [F(1), z]]),
        ('omitting_cross_matrix_understates', root['eg'] - root['gradient_parts']['cross']
         < abs(root['g'] - truth[1]), True)])
    ev['child_box'] = [[F(3, 4), F(1)], [F(7, 4), F(2)]]
    emit('C5', rows, ev)

    ch = [leaf(F(1), F(1), z, z)]
    root = node(ch, F(33, 32), F(65, 64), F(1), z, [F(1)],
                F(1, 32), F(1, 64), [F(1)], [z], [[z]])
    truth = ref(base)
    rows, ev = common(truth, (F(1), F(1)), [(F(1), F(1))], ch, root,
                      (F(1, 32), F(1, 64)), (F(1, 32), F(1, 64)), (F(1, 32), F(1, 64)))
    rows.extend([
        ('declared_observed_residuals', [z, z], [z, z]),
        ('required_numeric_error_budgets', [root['delta'], root['eta']], [F(1, 32), F(1, 64)]),
        ('zero_observed_residuals_do_not_cover', z < abs(root['r']) and z < abs(root['k']), True)])
    ev['evaluation_error_assumption_not_F64_verification'] = True
    emit('C6', rows, ev)

    envelope, refusal = None, None
    try:
        envelope = implicit_gate(z, F(1), z, work)
    except ValueError as exc:
        refusal = str(exc)
    rows = [
        ('two_distinct_roots_y0', z - z - z, z),
        ('two_distinct_roots_y1', F(1) - z - F(1), z),
        ('zero_Fy', F(1) - F(1), z),
        ('unique_branch_gate_refuses', refusal, 'unverified_unique_root_or_denominator'),
        ('finite_envelope_absent', envelope, None)]
    emit('C7', rows, dict(refusal=refusal, requested_root_interval=[z, F(1)]))

    step = F(1, 4)
    old, new = reference(mixture, z, work), reference(mixture, step, work)
    ghat, epsilon = F(3, 8), c2_bound
    lower = ghat * step - epsilon * abs(step)
    gain = new[0] - old[0]
    p0, p1 = reference(p, z, work)[0], reference(p, step, work)[0]
    second = tuple(i * (i - 1) * mixture[i] for i in range(2, len(mixture)))
    rows = [
        ('reference_gradient', old[1], F(1, 2)),
        ('gradient_error_from_C2', abs(ghat - old[1]), epsilon),
        ('probability_segment_endpoints', [p0, p1], [F(1, 2), F(9, 16)]),
        ('both_probabilities_positive_on_segment', min(p0, p1) > 0 and max(p0, p1) < 1, True),
        ('linear_zero_curvature', all(x == 0 for x in second), True),
        ('strict_improvement_lower', lower, F(1, 16)),
        ('actual_improvement', gain, F(1, 8)),
        ('lower_is_valid', lower <= gain, True),
        ('strict_gate_accepts', lower > 0, True),
        ('lower_not_mislabeled_actual', lower != gain, True)]
    emit('C8', rows, dict(step=step, ghat=ghat, epsilon_from_C2=epsilon,
                          curvature=z, old=old, new=new))
    return work

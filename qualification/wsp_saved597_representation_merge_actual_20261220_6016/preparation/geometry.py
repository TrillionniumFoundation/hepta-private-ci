"""Exact diagnostics on saved binary64 states; no network or dynamics calls."""
import ast
import math
import struct
from fractions import Fraction


def public_function(source, namespace, filename):
    nodes = [n for n in ast.parse(source, filename=filename).body
             if isinstance(n, ast.FunctionDef) and n.name == 'public_features']
    if len(nodes) != 1 or nodes[0].decorator_list:
        raise ValueError('public function identity')
    tree = ast.Module(body=nodes, type_ignores=[])
    scope = dict(namespace)
    exec(compile(tree, filename, 'exec'), scope)
    return scope['public_features']


def independent_public(public, state):
    pending = state['pending']
    row = [state['tick'] / 6, state['budget'] / 3, state['elapsed'] / 9,
           state['charges'], float(state['broken']), float(pending is not None),
           (pending['due_tick'] - state['tick']) / 2 if pending else 0.,
           state['last_symbol'], state['last_reliability'],
           public['latency_price'], public['repair_price'],
           public['failure_probability']]
    for index in range(6):
        row.extend([public['duration'][index] / 2, public['reliability'][index],
                    public['read_price'][index], public['read_delay'][index] / 2])
    row.extend(public['drive'])
    row.append(public['prior_distance'])
    if len(row) != 43 or not all(math.isfinite(float(x)) for x in row):
        raise ValueError('independent public dimension or nonfinite')
    return struct.pack('<43d', *row)


def reconstruct(np, world, saved_forward, joint, counts):
    n = len(world['states'])
    if len(saved_forward) != n * 50 * 8:
        raise ValueError('forward length')
    rows = []
    for i, state in enumerate(world['states']):
        values = joint(world['public'], state)
        counts['original_joint_public_calls'] += 1
        counts['original_legacy_public_calls'] += 1
        if not isinstance(values, np.ndarray) or values.shape != (43,) or values.dtype.str != '<f8':
            raise ValueError('original public output shape or dtype')
        observed = values.tobytes(order='C')
        expected = independent_public(world['public'], state)
        counts['independent_public_calls'] += 1
        for k in range(43):
            counts['public_word_comparisons'] += 1
            if observed[8*k:8*k+8] != expected[8*k:8*k+8]:
                raise ValueError('public binary64 mismatch')
        # Frozen original Actor forward row: scores[6], probability, scalar,
        # then prior/posterior mass[33] and forecast bank[9].
        retained = saved_forward[(i*50+8)*8:(i+1)*50*8]
        for value in struct.unpack('<42d', retained):
            counts['saved_mass_bank_finite_checks'] += 1
            if not math.isfinite(value):
                raise ValueError('nonfinite saved mass/bank')
        rows.append(observed + retained)
    return rows


def aliases(rows, target, counts):
    by_value = {}
    for i, raw in enumerate(rows):
        values = struct.unpack('<85d', raw)
        counts['alias_numeric_word_decodes'] += 85
        if not all(math.isfinite(x) for x in values):
            raise ValueError('nonfinite input')
        # Real-valued affine separation treats both IEEE zero signs as zero.
        # Preserve original words separately; this key does not rewrite inputs.
        by_value.setdefault(values, []).append(i)
    groups = []
    for ids in by_value.values():
        if len(ids) < 2:
            continue
        ts = [i for i in ids if i in target]
        cs = [i for i in ids if i not in target]
        groups.append({'rows': ids, 'target_rows': ts, 'protected_rows': cs,
                       'opposed_gate_labels': bool(ts and cs)})
    return {'row_count': len(rows), 'distinct_numeric_inputs': len(by_value),
            'duplicate_groups': groups,
            'opposed_gate_group_count': sum(g['opposed_gate_labels'] for g in groups),
            'scope': 'finite real input equality only; absence does not establish linear separability'}


def exact_f64(raw, counts, counter):
    value, = struct.unpack('<d', raw)
    if not math.isfinite(value):
        raise ValueError('nonfinite binary64')
    counts[counter] += 1
    return Fraction.from_float(value)


def pair_geometry(saved_hidden, network, target, counts, checkpoint):
    n = len(saved_hidden) // (48*8)
    if len(saved_hidden) != n*48*8:
        raise ValueError('hidden byte count')
    h = []
    for i in range(n):
        row = []
        for j in range(48):
            offset = (i*48+j)*8
            q = exact_f64(saved_hidden[offset:offset+8], counts, 'hidden_dyadic_decodes')
            if not -1 <= q <= 1:
                raise ValueError('saved tanh range')
            row.append(q)
        h.append(row)
    w2 = network['w2']
    if len(w2) != 4 or any(len(a) != 48 for a in w2):
        raise ValueError('readout shape')
    ws = []
    for j in range(48):
        ws.append([exact_f64(struct.pack('<d', w2[a][j]), counts,
                             'readout_dyadic_decodes') for a in range(4)])
    pairs = []
    indexed = {}
    for j in range(48):
        checkpoint()
        for k in range(j+1, 48):
            maxima = {'all': None, 'protected': None, 'target': None}
            witness = {name: None for name in maxima}
            for i in range(n):
                d = abs(h[i][j] - h[i][k])
                counts['exact_pair_differences'] += 1
                for name in ('all', 'target' if i in target else 'protected'):
                    counts['exact_maximum_comparisons'] += 1
                    if maxima[name] is None or d > maxima[name]:
                        maxima[name], witness[name] = d, i
            rec = {'j': j, 'k': k,
                   'D': {name: None if v is None else str(v) for name, v in maxima.items()},
                   'lowest_row_witness': witness}
            pairs.append(rec)
            indexed[j, k] = maxima
    units = []
    for j in range(48):
        others = [k for k in range(48) if k != j]
        k = min(others, key=lambda t: (indexed[min(j,t), max(j,t)]['all'], t))
        d = indexed[min(j,k), max(j,k)]
        q = sum((v*v for v in ws[j]), Fraction(0))
        counts['outgoing_square_products'] += 4
        bounds = [abs(v)*d['all'] for v in ws[j]]
        counts['selected_merge_bound_products'] += 4
        units.append({'source_unit': j, 'nearest_receiver_unit': k,
                      'nearest_selection': 'minimum D_all then receiver index',
                      'D': {name: None if v is None else str(v) for name, v in d.items()},
                      'outgoing_dyadics': [str(v) for v in ws[j]],
                      'outgoing_binary64_hex': [struct.pack('<d', w2[a][j]).hex() for a in range(4)],
                      'saved_hidden_algebra_merge_bounds': [str(v) for v in bounds],
                      'parameterization_floor_squared': str(Fraction(3,2)*q),
                      'pure_merge_head_distance_squared': str(2*q)})
    return pairs, units

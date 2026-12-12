"""Exact finite-panel function-space attribution diagnostics.

Research qualification only. Features/labels are supplied numerical values;
this module authenticates neither their origin nor deployment usefulness.
It never allocates a reward, accepts a model, or changes a production gate.
"""
from fractions import Fraction as F

SCHEMA = 'hepta.function-space-attribution-qualification.v1'


def require(value, message):
    if not value:
        raise ValueError(message)


def rational(value):
    require(type(value) in (int, str, F), 'EXACT_RATIONAL_REQUIRED')
    try:
        result = F(value)
    except (ValueError, ZeroDivisionError):
        raise ValueError('EXACT_RATIONAL_REQUIRED') from None
    require(abs(result.numerator) <= 10**12 and result.denominator <= 10**12,
            'INPUT_RATIONAL_BOUND')
    return result


def matrix(value):
    require(type(value) is list and 1 <= len(value) <= 128, 'MATRIX_ROWS')
    require(type(value[0]) is list and 1 <= len(value[0]) <= 32, 'MATRIX_COLUMNS')
    width = len(value[0])
    require(all(type(row) is list and len(row) == width for row in value), 'MATRIX_RECTANGULAR')
    return [[rational(x) for x in row] for row in value]


def weights(values, count):
    require(type(values) is list and len(values) == count, 'WEIGHTS_ROWS')
    answer = [rational(x) for x in values]
    require(all(x > 0 for x in answer) and sum(answer) == 1, 'POSITIVE_NORMALIZED_WEIGHTS')
    return answer


def transpose(a):
    return [list(row) for row in zip(*a)]


def multiply(a, b):
    require(a and b and len(a[0]) == len(b), 'MATRIX_PRODUCT_SHAPE')
    return [[sum((x * y for x, y in zip(row, col)), F(0)) for col in transpose(b)]
            for row in a]


def subtract(a, b):
    return [[x-y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def identity(n):
    return [[F(int(i == j)) for j in range(n)] for i in range(n)]


def pivots(a):
    """Column basis by exact rational row elimination, with no rank tolerance."""
    a = [row[:] for row in a]
    n, d, lead = len(a), len(a[0]), 0
    columns = []
    for j in range(d):
        chosen = next((i for i in range(lead, n) if a[i][j]), None)
        if chosen is None:
            continue
        a[lead], a[chosen] = a[chosen], a[lead]
        scale = a[lead][j]
        a[lead] = [x/scale for x in a[lead]]
        for i in range(n):
            if i != lead and a[i][j]:
                c = a[i][j]
                a[i] = [x-c*y for x, y in zip(a[i], a[lead])]
        columns.append(j)
        lead += 1
        if lead == n:
            break
    return columns


def solve(a, b):
    """Unique exact solution; singular systems are refused rather than jittered."""
    n = len(a)
    require(n and len(a[0]) == n and len(b) == n, 'SOLVE_SHAPE')
    width = len(b[0])
    work = [ar[:] + br[:] for ar, br in zip(a, b)]
    for j in range(n):
        chosen = next((i for i in range(j, n) if work[i][j]), None)
        require(chosen is not None, 'SINGULAR_QUOTIENT_SYSTEM')
        work[j], work[chosen] = work[chosen], work[j]
        c = work[j][j]
        work[j] = [x/c for x in work[j]]
        for i in range(n):
            if i != j and work[i][j]:
                c = work[i][j]
                work[i] = [x-c*y for x, y in zip(work[i], work[j])]
    result = [row[n:n+width] for row in work]
    require(multiply(a, result) == b, 'EXACT_SOLVE_RESIDUAL')
    return result


def gram(a, wt):
    return [[sum((w * row[i] * row[j] for row, w in zip(a, wt)), F(0))
             for j in range(len(a[0]))] for i in range(len(a[0]))]


def cross(a, b, wt):
    return [[sum((w * ar[i] * br[j] for ar, br, w in zip(a, b, wt)), F(0))
             for j in range(len(b[0]))] for i in range(len(a[0]))]


def columns(a, chosen):
    return [[row[j] for j in chosen] for row in a]


def mean_square(a, wt):
    return sum((w * sum((x*x for x in row), F(0)) for w, row in zip(wt, a)), F(0)) / len(a[0])


def mse(pred, target, wt):
    return mean_square(subtract(pred, target), wt)


def coordinates(basis, full):
    """Coordinates of full columns in an independent column basis."""
    wt = [F(1, len(basis))] * len(basis)
    answer = solve(gram(basis, wt), cross(basis, full, wt))
    require(multiply(basis, answer) == full, 'COLUMNS_OUTSIDE_BASIS')
    return answer


def metric_fit(train, target, wt, metric, lam):
    g = gram(train, wt)
    h = [[g[i][j] + lam * metric[i][j] for j in range(len(g))] for i in range(len(g))]
    return solve(h, cross(train, target, wt))


def parameter_ridge(train, target, wt, lam):
    return metric_fit(train, target, wt, identity(len(train[0])), lam)


def span_relation(joined, evaluation):
    """Identify finite-panel column relations and refuse unseen null directions."""
    basis_ids = pivots(joined)
    d = len(joined[0])
    if not basis_ids:
        witness_j = next((j for j in range(d) if any(row[j] for row in evaluation)), None)
        if witness_j is not None:
            return {'identified': False, 'rank': 0,
                    'alias_witness': [F(int(j == witness_j)) for j in range(d)]}
        return {'identified': True, 'rank': 0, 'basis_columns': [], 'coordinates': []}
    basis = columns(joined, basis_ids)
    coords = coordinates(basis, joined)
    eval_basis = columns(evaluation, basis_ids)
    discrepancy = subtract(evaluation, multiply(eval_basis, coords))
    witness_j = next((j for j in range(d) if any(row[j] for row in discrepancy)), None)
    if witness_j is not None:
        witness = [F(int(j == witness_j)) for j in range(d)]
        for k, j in enumerate(basis_ids):
            witness[j] -= coords[k][witness_j]
        column = [[x] for x in witness]
        require(all(row[0] == 0 for row in multiply(joined, column)), 'ALIAS_WITNESS_REFERENCE')
        require(any(row[0] != 0 for row in multiply(evaluation, column)), 'ALIAS_WITNESS_PROBE')
        return {'identified': False, 'rank': len(basis_ids), 'alias_witness': witness,
                'probe_witness_output': multiply(evaluation, column)}
    return {'identified': True, 'rank': len(basis_ids), 'basis_columns': basis_ids,
            'coordinates': coords}


def function_ridge(train, ref, evaluation, target, train_wt, ref_wt, lam):
    """Fit with lam*E_reference[f^2] in an exact quotient space.

    Unique predictions off the reference/training span must be established by
    the supplied probe relations. Otherwise return an explicit null witness.
    """
    joined = train + ref
    relation = span_relation(joined, evaluation)
    if not relation['identified']:
        return relation
    basis_ids = relation['basis_columns']
    d, outputs = len(train[0]), len(target[0])
    if not basis_ids:
        return {'identified': True, 'rank': 0, 'basis_columns': [], 'coordinates': [],
                'coefficient': [[F(0)]*outputs for _ in range(d)],
                'train_prediction': [[F(0)]*outputs for _ in train],
                'reference_prediction': [[F(0)]*outputs for _ in ref],
                'evaluation_prediction': [[F(0)]*outputs for _ in evaluation]}
    coords = relation['coordinates']
    eval_basis = columns(evaluation, basis_ids)
    xt, xr = columns(train, basis_ids), columns(ref, basis_ids)
    beta = metric_fit(xt, target, train_wt, gram(xr, ref_wt), lam)
    coefficient = [[F(0)]*outputs for _ in range(d)]
    for j, row in zip(basis_ids, beta):
        coefficient[j] = row
    return {'identified': True, 'rank': len(basis_ids), 'basis_columns': basis_ids,
            'coordinates': coords, 'coefficient': coefficient,
            'train_prediction': multiply(xt, beta), 'reference_prediction': multiply(xr, beta),
            'evaluation_prediction': multiply(eval_basis, beta)}


def checked_case(case):
    require(type(case) is dict, 'CASE_OBJECT')
    parsed = {}
    for field in ('parent_train', 'parent_reference', 'parent_evaluation',
                  'candidate_train', 'candidate_reference', 'candidate_evaluation',
                  'train_target', 'evaluation_target'):
        parsed[field] = matrix(case[field])
    for prefix in ('parent', 'candidate'):
        require(len({len(parsed[prefix + '_' + suffix][0]) for suffix in ('train','reference','evaluation')}) == 1,
                'FEATURE_DIMENSION_CHANGES')
    for suffix in ('train', 'reference', 'evaluation'):
        require(len(parsed['parent_'+suffix]) == len(parsed['candidate_'+suffix]), 'ARM_ROW_MISMATCH')
    require(len(parsed['train_target']) == len(parsed['parent_train']) and
            len(parsed['evaluation_target']) == len(parsed['parent_evaluation']), 'TARGET_ROW_MISMATCH')
    require(len(parsed['train_target'][0]) == len(parsed['evaluation_target'][0]), 'TARGET_WIDTH_MISMATCH')
    for suffix in ('train', 'reference', 'evaluation'):
        parsed[suffix+'_weights'] = weights(case[suffix+'_weights'], len(parsed['parent_'+suffix]))
    for field in ('lambda', 'additional_cost', 'minimum_net_gain'):
        parsed[field] = rational(case[field])
    require(parsed['lambda'] > 0 and parsed['additional_cost'] >= 0
            and parsed['minimum_net_gain'] >= 0, 'OBJECTIVE_DOMAIN')
    return parsed


def attribution_guard(case):
    """Return exact research diagnostics; `production_gate` is always false."""
    data = checked_case(case)
    wt, wr, we = (data[x+'_weights'] for x in ('train','reference','evaluation'))
    y, ye, lam = data['train_target'], data['evaluation_target'], data['lambda']
    outputs = {}
    for arm in ('parent','candidate'):
        xt, xr, xe = (data[arm+'_'+x] for x in ('train','reference','evaluation'))
        fitted = function_ridge(xt, xr, xe, y, wt, wr, lam)
        raw = parameter_ridge(xt, y, wt, lam)
        fitted['parameter_ridge_evaluation_prediction'] = multiply(xe, raw)
        fitted['parameter_ridge_train_loss'] = mse(multiply(xt, raw), y, wt)
        fitted['parameter_ridge_evaluation_loss'] = mse(multiply(xe, raw), ye, we)
        fitted['parameter_ridge_coefficient'] = raw
        if fitted['identified']:
            fitted['function_ridge_train_loss'] = mse(fitted['train_prediction'], y, wt)
            fitted['function_ridge_evaluation_loss'] = mse(fitted['evaluation_prediction'], ye, we)
            fitted['function_regularizer_value'] = mean_square(fitted['reference_prediction'], wr)
        outputs[arm] = fitted
    result = {'schema': SCHEMA, 'case': case['name'], 'arms': outputs,
              'production_gate': False, 'settlement_authorized': False,
              'input_execution_authenticated': False, 'statistical_population_gain_verified': False,
              'global_function_equivalence_verified': False}
    if not all(x['identified'] for x in outputs.values()):
        result['decision'] = 'INCONCLUSIVE_REFERENCE_ALIAS'
        return result
    pa, ca = outputs['parent'], outputs['candidate']
    bp = data['parent_train'] + data['parent_reference']
    bc = data['candidate_train'] + data['candidate_reference']
    joined_arms = [p+c for p,c in zip(bp,bc)]
    evaluation_arms = [p+c for p,c in zip(data['parent_evaluation'], data['candidate_evaluation'])]
    relation = span_relation(joined_arms, evaluation_arms)
    if not relation['identified']:
        result['decision'] = 'INCONCLUSIVE_REFERENCE_ALIAS'
        result['cross_arm_relation'] = relation
        return result
    joint_rank = relation['rank']
    result['parent_rank'] = pa['rank']
    result['candidate_rank'] = ca['rank']
    result['joint_rank'] = joint_rank
    result['new_function_directions'] = joint_rank - pa['rank']
    if joint_rank > ca['rank']:
        result['decision'] = 'INCONCLUSIVE_NON_NESTED_FUNCTION_SPACE'
        return result
    raw_gain = pa['parameter_ridge_evaluation_loss'] - ca['parameter_ridge_evaluation_loss']
    fair_gain = pa['function_ridge_evaluation_loss'] - ca['function_ridge_evaluation_loss']
    result.update(raw_parameter_ridge_gain=raw_gain, function_ridge_gain=fair_gain,
                  additional_cost=data['additional_cost'],
                  function_ridge_net_gain=fair_gain-data['additional_cost'])
    if joint_rank == pa['rank']:
        require(pa['train_prediction'] == ca['train_prediction'] and
                pa['reference_prediction'] == ca['reference_prediction'] and
                pa['evaluation_prediction'] == ca['evaluation_prediction'],
                'FUNCTION_SPACE_INVARIANCE_FAILURE')
        if pa['rank']:
            parent_basis = columns(bp, pa['basis_columns'])
            transform = coordinates(parent_basis, bc)
            # min ||w||^2 subject to transform*w = beta is
            # beta^T (transform*transform^T)^(-1) beta.
            effective_metric = solve(multiply(transform, transpose(transform)), identity(pa['rank']))
            xt = columns(data['parent_train'], pa['basis_columns'])
            xe = columns(data['parent_evaluation'], pa['basis_columns'])
            matched = metric_fit(xt, y, wt, effective_metric, lam)
            matched_prediction = multiply(xe, matched)
            require(matched_prediction == ca['parameter_ridge_evaluation_prediction'],
                    'MATCHED_METRIC_CONTROL_FAILURE')
            result['matched_parent_parameter_metric'] = effective_metric
            result['matched_parent_evaluation_loss'] = mse(matched_prediction, ye, we)
            result['candidate_gain_over_matched_metric'] = F(0)
        result['decision'] = 'NO_FUNCTIONAL_EXTENSION'
    elif result['function_ridge_net_gain'] > data['minimum_net_gain']:
        result['decision'] = 'STRUCTURAL_GAIN_ON_DECLARED_PANEL'
    else:
        result['decision'] = 'NO_DECLARED_PANEL_GAIN'
    return result


def encode(value):
    if isinstance(value, F):
        return {'rational': str(value), 'decimal': float(value)}
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (list,tuple)):
        return [encode(x) for x in value]
    return value

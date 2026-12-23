"""Read retained VJP arrays without importing a derivative or physical model."""
import numpy as np

from audit_forward_artifact import require

WEIGHTS = {
    'encoder.0.weight': (32, 128), 'encoder.0.bias': (32,),
    'encoder.2.weight': (16, 32), 'encoder.2.bias': (16,),
    'text_head.weight': (10, 16), 'text_head.bias': (10,),
    'image_head.weight': (64, 16), 'image_head.bias': (64,),
}
BODY = {'U_0': (4, 1), 'bias_0': (4,), 'U_1': (4, 4), 'bias_1': (4,)}
ACTIVE = ('bias_0', 'U_1', 'bias_1')


class Retained:
    def __init__(self, cases, arrays):
        self.cases, self.arrays, self.used = cases, arrays, set()

    def get(self, name, role=None):
        require(name in self.cases, 'Missing retained case: '+name)
        self.used.add(name)
        fields = self.cases[name]
        if role is None:
            return fields
        return {key: self.arrays[pair[role]] for key, pair in fields.items() if role in pair}

    def compare(self, name, tolerance, aggregate=False, exact=False):
        fields = self.get(name)
        require(fields and all(set(v) == {'reference', 'candidate'} for v in fields.values()),
                'Compared roles differ: '+name)
        a, b = self.get(name, 'reference'), self.get(name, 'candidate')
        maximum, maximum_ratio, unequal, elements, passed = 0., 0., 0, 0, True
        for key in a:
            left, right = a[key], b[key]
            require(left.shape == right.shape and left.dtype == right.dtype,
                    'Comparison layout: '+name+'/'+key)
            scale = np.abs(left)
            if aggregate and key.startswith('parameters/'):
                scale = np.abs(a['per_sample/'+key.split('/', 1)[1]]).sum(axis=0)
            allowed = tolerance['atol']+tolerance['rtol']*scale
            error = np.abs(right-left)
            maximum = max(maximum, float(error.max(initial=0)))
            maximum_ratio = max(maximum_ratio, float((error/allowed).max(initial=0)))
            unequal += int(np.count_nonzero(left != right))
            elements += left.size
            passed &= bool(np.all(error <= allowed))
            if exact:
                passed &= left.tobytes() == right.tobytes()
        return dict(passed=passed, fields=len(a), elements=int(elements),
                    max_absolute=maximum, max_tolerance_ratio=maximum_ratio, unequal_values=unequal)


def exact_arrays(left, right, label):
    require(set(left) == set(right), 'Field coverage: '+label)
    for name, value in left.items():
        other = right[name]
        require(value.shape == other.shape and value.dtype == other.dtype
                and value.tobytes() == other.tobytes(), 'Array identity: '+label+'/'+name)


def require_adjoint_shapes(values, n, t):
    shapes = {'initial': (n, 2, 4, 2), 'inputs': (t, n, 1)}
    shapes.update({'parameters/'+k: s for k, s in BODY.items()})
    shapes.update({'per_sample/'+k: (n,)+s for k, s in BODY.items()})
    require(set(values) == set(shapes), 'Complete primitive adjoint field set')
    for name, shape in shapes.items():
        require(values[name].shape == shape and values[name].dtype == np.dtype('float64'),
                'Primitive adjoint layout: '+name)
    require(all(np.all(values[k] == 0) for k in ('inputs', 'parameters/U_0', 'per_sample/U_0')),
            'Zero held-input derivative')
    for name in BODY:
        rows = values['per_sample/'+name]
        allowance = 2e-12+2e-11*np.abs(rows).sum(axis=0)
        require(np.all(np.abs(values['parameters/'+name]-rows.sum(axis=0)) <= allowance),
                'Shared parameter sum: '+name)


def dyadic(shape, offset):
    count = int(np.prod(shape))
    numerators = ((np.arange(count, dtype=np.int64)*37+offset) % 29)-14
    numerators[numerators == 0] = 1
    return (numerators.astype(np.float64)/16.).reshape(shape)


def seeds(t, n):
    return {'terminal': dyadic((n, 2, 4, 2), 1), 'margin': dyadic((t, n, 4), 7),
            'channels': dyadic((t, n, 4, 2), 13)}


def objective(values, kind, seed):
    if kind == 'kernel':
        return float(sum(np.sum(values[k]*seed[k]) for k in ('terminal', 'margin', 'channels')))
    target, image, label = values['target'], values['image'], values['label']
    mse = np.array([np.dot(1+3*t, (im-t)**2)/np.sum(1+3*t) for im, t in zip(image, target)])
    p = values['probabilities'][np.arange(len(label)), label]
    quality = p*(1-mse)
    for key, value in (('weighted_mse', mse), ('correct_probability', p), ('quality', quality)):
        require(np.allclose(value, values[key], rtol=2e-14, atol=2e-15), 'Independent objective array: '+key)
    return -float(np.mean(quality))


def close_number(a, b, label):
    require(np.isfinite(a) and np.isfinite(b) and abs(a-b) <= 2e-14*(1+abs(a)+abs(b)), label)


def branch_consistency(values, baseline):
    for name in ('state_x', 'stage_x'):
        labels, x = values['branch/'+name], values[name]
        require(labels.shape == x.shape and labels.dtype == np.dtype('uint8'), 'Branch mask layout')
        require(np.array_equal(labels, baseline['branch/'+name]), 'Branch labels changed')
        require(np.isin(labels, [0, 1, 2, 3]).all(), 'Unknown branch label')
        require(np.array_equal(labels == 0, x <= -0.5)
                and np.array_equal(labels == 3, x >= 1.75), 'Endpoint mask geometry')


def direction(shape):
    value = dyadic(shape, 19)
    return value/np.linalg.norm(value)


def finite_differences(retained, report, protocol, models, training):
    results = []
    specification = protocol['finite_difference']
    require(len(report['models']) == 12, 'FD model count')
    actual_models = {tuple(r['model']) for r in report['models']}
    require(actual_models == set(models), 'FD model identities')
    for model in report['models']:
        key = tuple(model['model'])
        weights, body = models[key]
        prefix = 'finite_difference/'+'/'.join(map(str, key))
        bases = {kind: retained.get(prefix+'/'+kind+'_baseline', 'reference') for kind in ('kernel', 'bridge')}
        seed = seeds(4, 2)
        exact_arrays({k: bases['kernel']['seed/'+k] for k in seed}, seed, 'FD seeds')
        for name in ('target', 'label', 'x'):
            require(np.array_equal(bases['bridge'][name], training[name][:2]), 'FD original training prefix')
        for kind in bases:
            close_number(objective(bases[kind], kind, seed), float(bases[kind]['objective'][0]), 'Baseline objective')
            branch_consistency(bases[kind], bases[kind])
        kernel_grad = retained.get(prefix+'/kernel_candidate_adjoint', 'candidate')
        bridge_grad = retained.get(prefix+'/bridge_candidate_adjoint', 'candidate')
        require_adjoint_shapes(kernel_grad, 2, 4)
        retained.get(prefix+'/kernel_candidate_forward')
        expected = {prefix+'/initial_row_'+str(i) for i in range(2)}
        expected |= {prefix+'/kernel_body/'+name for name in ACTIVE}
        expected |= {prefix+'/bridge_weights/'+name for name in WEIGHTS}
        expected |= {prefix+'/bridge_body/'+name for name in ACTIVE}
        expected.add(prefix+'/bridge_inputs')
        records = model['kernel']+model['bridge']
        require(len(records) == 17 and {r['case'] for r in records} == expected, 'All fixed FD directions')
        for row in records:
            case = row['case']
            is_kernel = case in {r['case'] for r in model['kernel']}
            kind = 'kernel' if is_kernel else 'bridge'
            baseline = bases[kind]
            saved = retained.get(case+'/direction', 'reference')
            vector = saved['direction']
            if '/initial_row_' in case:
                index = int(case.rsplit('_', 1)[1])
                ideal = np.zeros((2, 2, 4, 2)); ideal[index] = direction((2, 4, 2))
                gradient, original, change_name = kernel_grad['initial'], baseline['initial'], 'initial'
            elif '/kernel_body/' in case:
                name = case.rsplit('/', 1)[1]
                ideal = direction(BODY[name]); gradient, original = kernel_grad['parameters/'+name], body[name]
                change_name = name
            elif '/bridge_weights/' in case:
                name = case.rsplit('/', 1)[1]
                ideal = direction(WEIGHTS[name]); gradient, original = bridge_grad['weights/'+name], weights[name]
                change_name = name
            elif '/bridge_body/' in case:
                name = case.rsplit('/', 1)[1]
                ideal = direction(BODY[name]); gradient, original = bridge_grad['body/'+name], body[name]
                change_name = name
            else:
                ideal = direction((2, 128)); gradient, original = bridge_grad['inputs'], training['x'][:2]
                change_name = 'x'
            require(vector.shape == ideal.shape and np.allclose(vector, ideal, rtol=2e-15, atol=0), 'Fixed FD direction')
            require(gradient.shape == vector.shape and gradient.dtype == np.dtype('float64'),
                    'FD gradient/direction F64 layout without broadcasting')
            adjoint_dot = float(np.sum(gradient*vector))
            close_number(adjoint_dot, float(saved['adjoint_dot'][0]), 'Recomputed direction dot')
            close_number(adjoint_dot, row['adjoint_dot'], 'Recorded direction dot')
            values = []
            require(len(row['stencils']) == 4, 'Complete two-sided two-step stencils')
            for j, step in enumerate(specification['steps']):
                pair = []
                for sign, suffix in ((1, 'plus'), (-1, 'minus')):
                    path = case+f'/h{j}_{suffix}'
                    value = retained.get(path, 'candidate')
                    ref = retained.get(path, 'reference')
                    exact_arrays(ref, {k: baseline[k] for k in ref}, 'FD baseline reuse')
                    changed = value['perturbed/'+change_name]
                    require(np.array_equal(changed, original+(sign*step)*vector), 'Exact prescribed perturbation')
                    if change_name in ACTIVE:
                        require(np.max(np.abs(changed)) <= (1 if change_name == 'U_1' else 4), 'FD body box')
                    branch_consistency(value, baseline)
                    result = objective(value, kind, seed)
                    stored = row['stencils'][2*j+(sign == -1)]
                    require(stored['step'] == step and stored['sign'] == sign and stored['error'] is None,
                            'Fixed stencil record')
                    close_number(result, stored['value'], 'Recomputed perturbation objective')
                    # Recompute the recorded stencil from its original F64 scalars.
                    # The independent observable arithmetic was checked just above.
                    pair.append(stored['value'])
                values.append(pair)
            centered = [(v[0]-v[1])/(2*h) for v, h in zip(values, specification['steps'])]
            richardson = (4*centered[1]-centered[0])/3
            recorded_dot = float(saved['adjoint_dot'][0])
            errors = [abs(x-recorded_dot)/(1+abs(x)+abs(recorded_dot)) for x in centered+[richardson]]
            expected_saved = dict(centered=np.array(centered), richardson=np.array([richardson]),
                scaled_errors=np.array(errors), objective_values=np.array(values))
            saved_differences = retained.get(case+'/differences', 'reference')
            for name, expected_array in expected_saved.items():
                require(np.allclose(saved_differences[name], expected_array, atol=2e-14, rtol=2e-12),
                        'Independent numerical difference: '+name)
            passed = (errors[0] <= specification['centered_limit'] and errors[1] <= specification['centered_limit']
                      and errors[2] <= specification['extrapolated_limit'])
            results.append(dict(case=case, passed=passed, centered=centered,
                                richardson=richardson, adjoint_dot=adjoint_dot, scaled_errors=errors))
    require(len(results) == 204, 'All 204 directions retained')
    return results

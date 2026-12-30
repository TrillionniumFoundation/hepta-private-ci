"""One bounded call of frozen graph reference, observed without extra solves."""
from fractions import Fraction as F
import hashlib
import json
import jg_interval as I
import jg_reverse as R
import jg_directional as D
import jg_local_interfaces as L


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def words(value):
    if type(value) is F:
        return I.pair(value)
    if type(value) in (tuple, list):
        return [words(x) for x in value]
    if type(value) is dict:
        return {k: words(v) for k, v in value.items()}
    I.need(value is None or type(value) in (str, bool, int), 'Finite explicit output value type')
    return value


def local(spec):
    u = tuple(I.rat(x) for x in spec['u'])
    seeds = tuple(I.iv(F(i, 16)) for i in range(16))
    alpha = tuple(I.rat(x) for x in spec['alpha'])
    drives = tuple(tuple(I.rat(x) for x in d) for d in spec['drives'])
    held_seed = tuple(I.iv(I.rat(x)) for x in spec['held_seed'])
    law = L.law16(u)
    vjp = L.law_vjp(u, seeds)  # Its one internal law16 call is declared explicitly.
    exposure = L.exposure_vjp(alpha, drives, held_seed)
    law_softmax = L.softmax_seed(law['p'], seeds, I.rat(spec['law_softmax_temperature']))
    actor_softmax = L.softmax_seed(alpha, exposure['share_bar'], I.rat(spec['actor_softmax_temperature']))
    root = I.unpack(spec['counterexample_sqrt2_enclosure'])
    I.need(root[0] > 0 and root[0] ** 2 < 2 < root[1] ** 2, 'Fixed hand square witness')
    wrong = I.scale(I.div(I.iv(F(1)), root), F(-1, 4))
    wrong_logit = I.scale(I.div(I.iv(F(1)), root), F(-1, 16))
    counter = {'p': [['1', '2'], ['1', '2']], 'v': [['0', '1'], ['1', '1']],
        'h': ['1', '4'], 'beta': ['1', '2'], 'sqrt2': I.pack(root),
        'direction': [['-1', '1'], ['1', '1']], 'correct_probability_direction': ['1', '1'],
        'wrong_q_direction': I.pack(wrong), 'correct_second_logit': ['1', '4'],
        'wrong_q_second_logit': I.pack(wrong_logit), 'strict_wrong_sign': True}
    return {'schema': 'ndu.joint-validation.local-interfaces.v1', 'input': spec,
            'law': words(law), 'law_vjp': words(vjp), 'exposure_vjp': words(exposure),
            'law_softmax_seed': words(law_softmax), 'actor_softmax_seed': words(actor_softmax),
            'q_not_g_counterexample': counter}


def mutations(result, loc):
    forward = {x['id']: x for x in result['forward']}
    reverse = {x['id']: x for x in result['reverse']}
    zero = I.pack(I.iv(F(0)))
    reset = reverse['reset_to_shared_continuation0']['child_seeds'][0]['seed']
    direct = next(x['seed'] for x in reverse['request0']['child_seeds'] if x['child'] == 'shared_continuation0')
    p = tuple(I.rat(x) for x in loc['law']['p'])
    u = tuple(I.rat(x) for x in loc['input']['u'])
    omitted = [I.pair(w * (F((i >> 3) & 1) - u[0]) / (u[0] * (1 - u[0]))) for i, w in enumerate(p)]
    doubled = I.add(I.unpack(result['gradient'][0]), I.scale(I.unpack(reverse['leaf0']['upstream']), F(1, 64)))
    cases = [
        ('Q_AS_PROBABILITY_SEED', 'forward/shared_continuation0/g', forward['shared_continuation0']['g'],
         forward['shared_continuation0']['q']),
        ('OMIT_VALUE_PATH', 'reverse/leaf0/upstream', reverse['leaf0']['upstream'], zero),
        ('DISCOUNT_RESET', 'reverse/reset_to_shared_continuation0/child_seed', reset,
         I.pack(I.scale(I.unpack(reset), F(4, 5)))),
        ('OVERWRITE_SHARED_SEED', 'reverse/shared_continuation0/upstream',
         reverse['shared_continuation0']['upstream'], direct),
        ('USE_MU_AS_TOP_RISK_SEED', 'forward/fixed_mu_initial_risk/q', forward['fixed_mu_initial_risk']['q'],
         [I.pack(I.iv(F(1, 2)))] * 2),
        ('OMIT_CORRELATION_DERIVATIVE', 'local/du/0', loc['law']['du_law_order'][0], omitted),
        ('WRONG_MODAL_PERMUTATION', 'local/project_probability_bar',
         loc['law_vjp']['project_probability_bar'], loc['law_vjp']['law_probability_bar']),
        ('DUPLICATE_TOTAL_STATE_DERIVATIVE', 'gradient/0', result['gradient'][0], I.pack(doubled)),
    ]
    return {'schema': 'ndu.joint-validation.saved-mutations.v1',
        'semantics': 'patch_saved_relation_not_new_model_or_training_run',
        'cases': [{'id': i, 'target': t, 'original': o, 'replacement': r,
                   'actual_rejection_by_separate_reader': None} for i, t, o, r in cases]}


def run(reference, local_input, emit, guard):
    """No filesystem or H calls. emit persists each complete original immediately."""
    guard()
    I.need(reference['actual'] is None and reference['root_review_passed'] is False,
           'Reference JSON is source, never a substituted approval')
    observer = {'schema': 'ndu.joint-validation.call-observer.v1', 'forward': [], 'reverse': [],
                'observer_semantics': 'original_called_once_same_arguments_and_original_return'}
    counts = {'forward': 0, 'reverse': 0, 'sqrt_intervals': 0, 'jvp': 0, 'jvp_scalar_roots': 0,
              'law16': 0, 'law_vjp': 0, 'exposure_vjp': 0, 'softmax_seed': 0}
    old_forward, old_reverse, old_sqrt = R.forward, R.reverse, I.sqrt_enclosure

    def observed_forward(model, theta):
        guard(); I.need(counts['forward'] < 17, 'Declared forward call cap')
        out = old_forward(model, theta)
        observer['forward'].append({'index': counts['forward'], 'theta': [I.pair(x) for x in theta],
            'forward_sha256': hashlib.sha256(canonical(out[2])).hexdigest()})
        counts['forward'] += 1
        return out

    def observed_reverse(model, theta, values, risks):
        guard(); I.need(counts['reverse'] == 0, 'Only one reverse call')
        out = old_reverse(model, theta, values, risks)
        observer['reverse'].append({'index': 0, 'theta': [I.pair(x) for x in theta],
            'reverse_sha256': hashlib.sha256(canonical(out[1])).hexdigest()})
        counts['reverse'] += 1
        return out

    def observed_sqrt(radicand):
        guard(); I.need(counts['sqrt_intervals'] < 255, 'Original forward square-root interval cap')
        out = old_sqrt(radicand)
        counts['sqrt_intervals'] += 1
        return out

    R.forward, R.reverse, I.sqrt_enclosure = observed_forward, observed_reverse, observed_sqrt
    try:
        result = R.produce(reference['model'], reference['theta'], reference['directions'])
    finally:
        R.forward, R.reverse, I.sqrt_enclosure = old_forward, old_reverse, old_sqrt
    I.need((counts['forward'], counts['reverse'], counts['sqrt_intervals']) == (17, 1, 255),
           'Exactly the original fixed graph evaluations')
    emit('REFERENCE_RESULT.json', result)
    emit('CALL_OBSERVER.json', observer)
    old_root = D.root_bound
    jvp_index, local_index = -1, 0

    def observed_root(value):
        nonlocal local_index
        guard(); I.need(counts['jvp_scalar_roots'] < 40 and 0 <= jvp_index < 4 and local_index < 10,
                       'Original independent scalar root call cap')
        out = old_root(value)
        emit('JVP_ROOT_WITNESSES.jsonl', {'index': counts['jvp_scalar_roots'], 'jvp_index': jvp_index,
             'local_index': local_index, 'radicand': I.pair(value), 'root': I.pack(out)})
        counts['jvp_scalar_roots'] += 1; local_index += 1
        return out

    D.root_bound = observed_root
    try:
        for jvp_index, direction in enumerate(reference['directions']):
            guard(); local_index = 0
            answer = D.directional(reference['model'], reference['theta'], direction)
            counts['jvp'] += 1
            I.need(local_index == 10, 'Five independent risk nodes, two endpoint roots each')
            emit('JVP_' + str(jvp_index).zfill(2) + '.json', {'direction': direction, 'result': answer})
    finally:
        D.root_bound = old_root
    originals = {name: getattr(L, name) for name in ('law16', 'law_vjp', 'exposure_vjp', 'softmax_seed')}

    def observed_local(name):
        def call(*args, **kwargs):
            guard(); counts[name] += 1
            I.need(counts[name] <= (2 if name in ('law16', 'softmax_seed') else 1), 'Declared local interface call cap')
            return originals[name](*args, **kwargs)
        return call

    for name in originals:
        setattr(L, name, observed_local(name))
    try:
        loc = local(local_input)
    finally:
        for name, function in originals.items():
            setattr(L, name, function)
    emit('LOCAL_INTERFACES.json', loc)
    emit('NEGATIVE_MUTATIONS.json', mutations(result, loc))
    expected = {'forward': 17, 'reverse': 1, 'sqrt_intervals': 255, 'jvp': 4, 'jvp_scalar_roots': 40,
                'law16': 2, 'law_vjp': 1, 'exposure_vjp': 1, 'softmax_seed': 2}
    I.need(counts == expected and R.forward is old_forward and R.reverse is old_reverse
           and I.sqrt_enclosure is old_sqrt and D.root_bound is old_root
           and all(getattr(L, name) is fn for name, fn in originals.items()),
           'Exact finite call ledger and restored original function bindings')
    return {'schema': 'ndu.joint-validation.producer-result.v1', 'passed': True,
        'call_counts': counts, 'graph_nodes': 10, 'graph_edges': 11, 'negative_mutations': 8,
        'finite_differences': 8, 'reference_root_value': result['value'], 'reference_gradient': result['gradient'],
        'parent_source_manifest': '8cd860734a7916d6ecab40a86a6be08f38075dde56ad225e04f1011471b11486',
        'independent_whole_saved_admission': None, 'runtime_admission': None,
        'actual_model_gradient_qualified': False, 'actual_training': None,
        'same_target_endpoint_acceptance': None, 'all_original_math_bytes_unchanged': True,
        'directional_overlap_is_only_necessary': True, 'old_DS_or_W_result_reclassified': False}

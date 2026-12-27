"""Read-only independent arithmetic and evidence audit of the completed T5 normalized run.

No experiment module is imported and no native function or training fit is run.
Backward vector sensitivities reconstruct all four saved gradient definitions.
"""
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import statistics
import sys

S = 1 << 32


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def near(a, b, message, tolerance=2e-12):
    require(math.isfinite(a) and math.isfinite(b), message + ': nonfinite')
    require(abs(a-b) <= tolerance * (1+abs(b)), message + ': numeric discrepancy')
    return abs(a-b)


def qmul(a, b):
    product = a*b
    answer = (abs(product)//S) * (-1 if product < 0 else 1)
    require(-(1 << 63) <= answer < (1 << 63), 'signed Q32 overflow')
    return answer


def oracle(args):
    value = qmul(qmul(qmul(args[0], args[1]), args[2]), args[3])
    return max(args[4], min(args[5], value))


def independent(theta, world, horizon, method):
    zero = theta[0]*0
    pi = [[(1-x)/2, (1+x)/2] for x in theta]
    transition = [[sum(pi[s][a]*world['transition'][s][a][n] for a in range(2))
                   for n in range(2)] for s in range(2)]
    c = [sum(pi[s][a]*world['reward'][s][a] for a in range(2)) for s in range(2)]
    dr = [(world['reward'][s][1]-world['reward'][s][0])/2 for s in range(2)]
    dp = [[(world['transition'][s][1][n]-world['transition'][s][0][n])/2
           for n in range(2)] for s in range(2)]
    values = world['terminal'][:]
    exact = [[zero, zero], [zero, zero]]
    approximate = [[zero, zero], [zero, zero]]
    for _ in range(horizon):
        z = [sum(transition[s][n]*values[n] for n in range(2)) for s in range(2)]
        k = [world['beta']+2*world['gamma']*v for v in z]
        b = [dr[s]+k[s]*sum(dp[s][n]*values[n] for n in range(2)) for s in range(2)]
        q = [1, 1] if method == 'unit' else ([world['beta']]*2 if method == 'fixed_discount' else k)
        exact = [[(b[s] if s == j else zero)+k[s]*sum(transition[s][n]*exact[n][j] for n in range(2))
                  for j in range(2)] for s in range(2)]
        approximate = [[(b[s] if s == j else zero)+q[s]*sum(transition[s][n]*approximate[n][j] for n in range(2))
                        for j in range(2)] for s in range(2)]
        values = [c[s]+world['beta']*z[s]+world['gamma']*z[s]*z[s] for s in range(2)]
        require(max(map(abs, values)) <= Fraction(2, 3)+1e-14, 'strong invariant bound')
    utility = sum(world['initial'][s]*values[s] for s in range(2))
    ref = [sum(world['initial'][s]*exact[s][j] for s in range(2)) for j in range(2)]
    grad = [sum(world['initial'][s]*approximate[s][j] for s in range(2)) for j in range(2)]
    if method == 'shared_broadcast':
        grad = [sum(ref)/2]*2
    return utility, grad, ref


def mean_score(theta, worlds, horizon):
    return statistics.mean(independent(theta, world, horizon, 'recursive')[0] for world in worlds)


def distribution(values):
    return {'min': min(values), 'mean': statistics.mean(values), 'median': statistics.median(values), 'max': max(values)}


def review(root, attempt):
    read = lambda name: json.loads(((attempt if name.startswith("results/") else root)/name).read_text())
    protocol = read('PROTOCOL.json')
    lock = read('SOURCE_LOCK.json')
    require(len(lock['files']) == 18, 'source file count')
    require(sha256((root/'SOURCE_LOCK.json').read_bytes()).hexdigest() == '047671bc8a5ed289feab7af264ff1fd159ef0e855540d1cc6beff45d98957500', 'remote source lock identity')
    for name, expected in lock['files'].items():
        data = (root/name).read_bytes()
        require(sha256(data).hexdigest() == expected, 'source '+name)
    require(sha256((root/'../t4/source/native_reference/program.elf').read_bytes()).hexdigest() == protocol['native_image_sha256'], 'native source')
    seeds, methods = protocol['replicate_seeds'], protocol['methods']
    require(seeds == list(range(275001, 275025)), 'new frozen T5 seeds')
    require(protocol['learning_rate_q32'] == protocol['delta_bound_q32'] == S//32, 'T5 proposal rule')
    count = len(seeds)*len(methods)*protocol['iterations']*2
    require((len(seeds), len(methods), protocol['iterations'], count) == (24, 4, 48, 9216), 'frozen counts')
    require(count == protocol['expected_native_calls'], 'declared count')
    result, receipt = read('results/RESULT.json'), read('results/NATIVE_RECEIPT.json')
    require(result['native'] == receipt, 'receipt identity')
    training, assessment = read('results/TRAINING_INPUTS.json'), read('results/ASSESSMENT_INPUTS.json')
    require(set(training['worlds']) == set(assessment) == set(map(str, seeds)), 'input seeds')
    for seed in seeds:
        require(len(training['worlds'][str(seed)]) == 12 and len(assessment[str(seed)]) == 32, 'world counts')
        for world in training['worlds'][str(seed)]+assessment[str(seed)]:
            require(world['beta'] == .6 and world['gamma'] == (.15 if seed % 2 else -.15), 'world coefficients')
            require(all(abs(x) <= .2+1e-15 for row in world['reward'] for x in row), 'reward bound')
            require(all(abs(x) <= .2 for x in world['terminal']), 'terminal bound')
            for probs in [world['initial']]+[row for state in world['transition'] for row in state]:
                require(all(0 <= x <= 1 for x in probs), 'probability bound')
                near(sum(probs), 1, 'probability mass')
    journal_bytes = (attempt/'results/NATIVE_CALLS.jsonl').read_bytes()
    journal = [json.loads(line) for line in journal_bytes.splitlines()]
    require(len(journal) == count*2, 'journal rows')
    trace = sha256()
    previous_ns = 0
    for n in range(count):
        intent, returned = journal[2*n:2*n+2]
        require(intent['sequence'] == returned['sequence'] == n+1, 'journal sequence')
        require(intent['phase'] == 'intent' and returned['phase'] == 'returned', 'journal pairing')
        require(previous_ns <= intent['monotonic_ns'] <= returned['monotonic_ns'], 'journal clock ordering')
        previous_ns = returned['monotonic_ns']
        gradient = intent['input_gradient']
        require(math.isfinite(gradient) and abs(gradient) <= protocol['gradient_absolute_limit'], 'native gradient guard')
        args = [round(gradient*S), -S, protocol['learning_rate_q32'], S, -protocol['delta_bound_q32'], protocol['delta_bound_q32']]
        require(intent['arguments'] == args, 'native argument contract')
        require(intent['expected'] == returned['value'] == oracle(args), 'integer oracle')
        trace.update((json.dumps([args, returned['value']], separators=(',', ':'))+'\n').encode())
    require(receipt['calls'] == receipt['journal']['intent_sequences'] == receipt['journal']['validated_return_sequences'] == count, 'receipt counts')
    require(receipt['mismatches'] == 0 and receipt['journal']['all_intents_completed'] is True, 'receipt completion')
    require(receipt['trace_sha256'] == trace.hexdigest(), 'trace digest')
    require(receipt['journal']['sha256'] == sha256(journal_bytes).hexdigest() and receipt['journal']['bytes'] == len(journal_bytes), 'journal identity')
    curves = [json.loads(line) for line in (attempt/'results/TRAINING_CURVES.jsonl').read_text().splitlines()]
    fits = read('results/FIT_RESULTS.json')
    require(len(curves) == 4608 and len(fits) == 96, 'fit and curve counts')
    maximum_errors = defaultdict(float)
    meter = {m: defaultdict(int) for m in methods}
    geometry = {m: defaultdict(list) for m in methods}
    family_metrics = []
    curve_index = 0
    for fit, (seed, method) in zip(fits, ((s, m) for s in seeds for m in methods), strict=True):
        require((fit['seed'], fit['method']) == (seed, method), 'fit ordering')
        data = training['worlds'][str(seed)]
        raw, previous_value, first_value, previous_after = [0, 0], None, None, None
        wrong = adverse = negative_steps = clipped = projected = normalized_nonzero = clamp_changed = zero_actual = 0
        largest_after_error = 0.0
        path_length = 0.0
        for iteration in range(48):
            curve = curves[curve_index]
            require((curve['seed'], curve['method'], curve['iteration']) == (seed, method, iteration), 'curve ordering')
            require(curve['parameters_q32'] == raw, 'parameter continuity')
            reconstructed = [independent([v/S for v in raw], world, protocol['horizon'], method) for world in data]
            value = statistics.mean(row[0] for row in reconstructed)
            gradient = [statistics.mean(row[1][j] for row in reconstructed) for j in range(2)]
            reference = [statistics.mean(row[2][j] for row in reconstructed) for j in range(2)]
            raw_gradient = gradient[:]
            scale = max(map(abs, raw_gradient))
            for j in range(2):
                maximum_errors['raw_gradient'] = max(maximum_errors['raw_gradient'], near(raw_gradient[j], curve['raw_gradient'][j], 'mean gradient before normalization'))
            near(scale, curve['normalization_scale'], 'normalization denominator')
            if scale:
                gradient = [v/scale for v in raw_gradient]
                normalized_nonzero += 1
            require(max(map(abs, gradient)) <= 1, 'normalized gradient bound')
            exact_saved_scale = max(map(abs, curve['raw_gradient']))
            require(curve['normalization_scale'] == exact_saved_scale, 'saved normalization scale exact identity')
            require(curve['gradient'] == ([v/exact_saved_scale for v in curve['raw_gradient']] if exact_saved_scale else curve['raw_gradient']), 'saved normalization rule exact identity')
            if previous_after is not None:
                maximum_errors['after_training_utility'] = max(maximum_errors['after_training_utility'], near(previous_after, value, 'previous after score recomputed from next parameter state'))
            if previous_value is not None:
                near(previous_after-previous_value, curves[curve_index-1]['observed_training_change'], 'previous measured change')
            maximum_errors['training_utility'] = max(maximum_errors['training_utility'], near(value, curve['ndu_before_update'], 'curve value'))
            for j in range(2):
                maximum_errors['gradient'] = max(maximum_errors['gradient'], near(gradient[j], curve['gradient'][j], 'curve gradient'))
                maximum_errors['reference_gradient'] = max(maximum_errors['reference_gradient'], near(reference[j], curve['reference_gradient'][j], 'curve reference'))
                intent, returned = journal[4*curve_index+2*j:4*curve_index+2*j+2]
                require(curve['native_wrapper_input'][j] == -curve['gradient'][j] == intent['input_gradient'], 'ascent wrapper sign')
                require(curve['native_delta_q32'][j] == returned['value'], 'curve native delta')
                clipped += abs(returned['value']) == protocol['delta_bound_q32']
                args = intent['arguments']
                clamp_changed += returned['value'] != qmul(qmul(qmul(args[0], args[1]), args[2]), args[3])
            if scale:
                require(max(map(abs, curve['native_delta_q32'])) == S//32, 'post-Q32 proposed L-infinity step equals 1/32')
            else:
                require(curve['native_delta_q32'] == [0,0], 'zero gradient proposal')
            updated = [max(-protocol['parameter_bound_q32'], min(protocol['parameter_bound_q32'], raw[j]+curve['native_delta_q32'][j])) for j in range(2)]
            require(updated == curve['next_parameters_q32'], 'host parameter projection')
            projected += sum(updated[j] != raw[j]+curve['native_delta_q32'][j] for j in range(2))
            zero_actual += updated == raw
            geometry[method]['proposed_linf_step'].append(max(abs(v/S) for v in curve['native_delta_q32']))
            geometry[method]['proposed_l2_step'].append(math.hypot(*(v/S for v in curve['native_delta_q32'])))
            geometry[method]['actual_linf_step'].append(max(abs((updated[j]-raw[j])/S) for j in range(2)))
            geometry[method]['actual_l2_step'].append(math.hypot(*((updated[j]-raw[j])/S for j in range(2))))
            if method == 'shared_broadcast':
                require(updated[0] == updated[1], 'shared policy tied-coordinate invariant')
            dot = sum(curve['gradient'][j]*curve['reference_gradient'][j] for j in range(2))
            actual_dot = sum(curve['reference_gradient'][j]*(updated[j]-raw[j])/S for j in range(2))
            near(dot, curve['gradient_dot_reference'], 'direction diagnostic')
            near(actual_dot, curve['reference_dot_actual_update'], 'projected direction diagnostic')
            wrong += dot < 0
            adverse += actual_dot < 0
            path_length += math.sqrt(sum(((updated[j]-raw[j])/S)**2 for j in range(2)))
            gn, rn = math.hypot(*raw_gradient), math.hypot(*reference)
            if rn and gn:
                geometry[method]['norm_ratio_over_exact_own_path'].append(gn/rn)
                geometry[method]['cosine_with_exact_own_path'].append(sum(raw_gradient[j]*reference[j] for j in range(2))/(gn*rn))
                if iteration == 0:
                    geometry[method]['common_initial_norm_ratio'].append(gn/rn)
                    geometry[method]['common_initial_cosine'].append(sum(raw_gradient[j]*reference[j] for j in range(2))/(gn*rn))
            if previous_value is not None:
                negative_steps += value < previous_value-1e-12
            else:
                first_value = value
            previous_value, raw, previous_after = value, updated, curve['ndu_after_update']
            curve_index += 1
        final_value = mean_score([v/S for v in raw], data, protocol['horizon'])
        maximum_errors['after_training_utility'] = max(maximum_errors['after_training_utility'], near(previous_after, final_value, 'final after score recomputation'))
        near(final_value-previous_value, curves[curve_index-1]['observed_training_change'], 'final measured change')
        negative_steps += final_value < previous_value-1e-12
        require(fit['parameters_q32'] == raw and fit['parameters'] == [v/S for v in raw], 'fit final parameters')
        near(fit['initial_training_ndu'], first_value, 'fit initial utility')
        near(fit['final_training_ndu'], final_value, 'fit final utility')
        require(fit['gradient_wrong_directions'] == wrong and fit['actual_adverse_first_order_updates'] == adverse, 'fit diagnostics')
        require(fit['normalized_nonzero_steps'] == normalized_nonzero, 'normalized step count')
        require(fit['actual_training_objective_decreases'] == negative_steps, 'actual measured objective decrease count')
        require(fit['logical_counts'] == {'method_world_evaluations': 576, 'independent_sensitivity_world_evaluations': 576, 'initial_and_final_world_scores': 24, 'after_update_world_scores': 576, 'native_updates': 96, 'horizon': 10}, 'logical model counts')
        for key, value in {'wrong_directions': wrong, 'adverse_updates': adverse, 'negative_actual_training_steps_beyond_1e_minus_12': negative_steps, 'native_coordinates_at_bound': clipped, 'native_clamp_changed_coordinates': clamp_changed, 'host_projected_coordinates': projected, 'zero_actual_updates': zero_actual, 'normalized_nonzero_steps': normalized_nonzero, 'final_coordinates_at_host_bound': sum(abs(x) == protocol['parameter_bound_q32'] for x in raw)}.items():
            meter[method][key] += value
        geometry[method]['parameter_path_length'].append(path_length)
        geometry[method]['final_parameter_norm'].append(math.hypot(*(v/S for v in raw)))
        family_metrics.append({'seed': seed, 'method': method, 'negative_training_steps': negative_steps, 'native_coordinates_at_bound': clipped, 'host_projected_coordinates': projected, 'parameter_path_length': path_length, 'zero_actual_updates': zero_actual})
    require([row['seed'] for row in result['families']] == seeds, 'assessment family order')
    for row in result['families']:
        seed = row['seed']
        initial = mean_score([0.0, 0.0], assessment[str(seed)], protocol['horizon'])
        maximum_errors['assessment_utility'] = max(maximum_errors['assessment_utility'], near(initial, row['initial_ndu'], 'assessment initial'))
        for method in methods:
            fit = next(f for f in fits if (f['seed'], f['method']) == (seed, method))
            value = mean_score(fit['parameters'], assessment[str(seed)], protocol['horizon'])
            saved = row['methods'][method]
            maximum_errors['assessment_utility'] = max(maximum_errors['assessment_utility'], near(value, saved['ndu'], 'assessment final'))
            near(saved['gain_over_initial'], value-initial, 'assessment gain')
    for method in methods:
        summary = result['methods'][method]
        vals = [row['methods'][method]['ndu'] for row in result['families']]
        gains = [row['methods'][method]['ndu']-row['initial_ndu'] for row in result['families']]
        for key, val in {'mean_assessment_ndu': statistics.mean(vals), 'mean_gain_over_initial': statistics.mean(gains), 'worst_gain_over_initial': min(gains)}.items():
            near(summary[key], val, 'method summary '+key)
        for key, val in {'improved_families': sum(x > 0 for x in gains), 'worsened_families': sum(x < 0 for x in gains), 'equal_families': sum(x == 0 for x in gains), 'gradient_wrong_directions': meter[method]['wrong_directions'], 'actual_adverse_first_order_updates': meter[method]['adverse_updates']}.items():
            require(summary[key] == val, 'method count '+key)
        require(summary['normalized_nonzero_steps'] == meter[method]['normalized_nonzero_steps'], 'normalized summary')
        require(summary['actual_training_objective_decreases'] == meter[method]['negative_actual_training_steps_beyond_1e_minus_12'], 'observed decrease summary')
        for clock in ('cpu', 'wall'):
            name = 'training_'+clock+'_seconds_including_reference'
            near(summary[name], sum(f[name] for f in fits if f['method'] == method), 'clock summary')
        if method != 'recursive':
            gaps = [row['methods']['recursive']['ndu']-row['methods'][method]['ndu'] for row in result['families']]
            comparison = result['paired_comparisons'][method]
            near(comparison['mean_recursive_minus_other'], statistics.mean(gaps), 'paired mean')
            near(comparison['worst_recursive_minus_other'], min(gaps), 'paired worst')
            require((comparison['recursive_wins'], comparison['recursive_losses'], comparison['ties']) == (sum(x > 0 for x in gaps), sum(x < 0 for x in gaps), sum(x == 0 for x in gaps)), 'paired count')
    exact = read('results/EXACT_CHECKS.json')
    f = Fraction
    base = {'reward': [[f(1,10), f(-1,5)], [f(1,20), f(3,20)]],
            'transition': [[[f(3,4), f(1,4)], [f(1,3), f(2,3)]], [[f(2,5), f(3,5)], [f(4,5), f(1,5)]]],
            'terminal': [f(1,5), f(-1,5)], 'initial': [f(1,3), f(2,3)], 'beta': f(3,5)}
    require(len(exact['exact_cases']) == 18 and exact['all_equal'] is True, 'exact case count')
    for case in exact['exact_cases']:
        utility, gradient, reference = independent(list(map(f, case['theta'])), {**base, 'gamma': f(case['gamma'])}, case['horizon'], 'recursive')
        require(utility == f(case['value']) and gradient == reference == list(map(f, case['gradient'])), 'exact rational replay')
    environment = read('results/CHILD_ENVIRONMENT.json')
    require(environment['limits'] == {'RLIMIT_CORE': [0,0], 'RLIMIT_CPU': [220,220], 'RLIMIT_AS': [1073741824,1073741824], 'RLIMIT_FSIZE': [33554432,33554432]}, 'actual resource limits')
    outer = json.loads((attempt/'EXECUTION.json').read_text())
    require(outer['successful_child'] is True, 'outer success')
    require(outer['changed_sources_after_execution'] == [] and outer['protocol_modified_after_start'] is False, 'unchanged execution source')
    require(outer['source_lock_sha256'] == sha256((root/'SOURCE_LOCK.json').read_bytes()).hexdigest(), 'execution source lock')
    require(outer['retry'] is False and outer['timeout'] is False and outer['exit_code'] == 0, 'attempt outcome')
    for field in ('independent_data_custody', 'native_forward_or_gradient', 'production_nonlinear_ndu_registered', 'full_lifecycle_net_benefit_claimed'):
        require(result[field] is False, 'research scope '+field)
    require(result['new_agentd_acknowledgements'] == 0 and result['true_model_known'] is True, 'model scope')
    paired_identity = {}
    for method in methods:
        if method == 'recursive':
            continue
        identities = []
        for seed in seeds:
            exact_fit = next(f for f in fits if (f['seed'], f['method']) == (seed, 'recursive'))
            other_fit = next(f for f in fits if (f['seed'], f['method']) == (seed, method))
            if exact_fit['parameters_q32'] == other_fit['parameters_q32']:
                identities.append({'seed': seed, 'parameters_q32': exact_fit['parameters_q32'], 'both_coordinates_at_bound': all(abs(x) == protocol['parameter_bound_q32'] for x in exact_fit['parameters_q32'])})
        paired_identity[method] = identities
    broadcast_cycles = []
    for seed in seeds:
        selected = [c for c in curves if c['seed'] == seed and c['method'] == 'shared_broadcast']
        path = [c['parameters_q32'] for c in selected]+[selected[-1]['next_parameters_q32']]
        repeats = sum(path[i] == path[i+2] and path[i] != path[i+1] for i in range(len(path)-2))
        if repeats:
            broadcast_cycles.append({'seed': seed, 'two_step_return_windows': repeats})
    negative_steps = [{k: c[k] for k in ('seed','method','iteration','parameters_q32','next_parameters_q32','raw_gradient','ndu_before_update','ndu_after_update','observed_training_change','reference_dot_actual_update')}
                      for c in curves if c['observed_training_change'] < -1e-12]
    return {'schema': 'hepta.T5.independent-review.v1', 'passed': True,
            'source_commit': '90a03492417982213b6230476bd33c8f20499831',
            'github_source_lock_blob': 'e5d6e982b2012292b888c511e5dac83dae0009f6',
            'source_lock_sha256': sha256((root/'SOURCE_LOCK.json').read_bytes()).hexdigest(),
            'source_files_verified': len(lock['files']),
            'counts': {'families': 24, 'fits': 96, 'training_worlds': 288, 'assessment_worlds': 768, 'curves': 4608, 'native_calls': count, 'journal_rows': len(journal), 'unresolved_intents': 0, 'exact_rational_checks': 18},
            'maximum_recomputation_errors': dict(maximum_errors),
            'native_receipt': receipt, 'methods': result['methods'], 'paired_comparisons': result['paired_comparisons'],
            'additional_diagnostics': meter,
            'geometry': {method: {name: distribution(vals) for name, vals in entries.items()} for method, entries in geometry.items()},
            'family_diagnostics': family_metrics,
            'paired_exact_endpoint_identities': paired_identity,
            'broadcast_two_step_returns': broadcast_cycles,
            'negative_training_steps': negative_steps,
            'shared_policy_tied_coordinate_invariant_verified': True,
            'proposal_rule_verified': {'mean_before_normalization': True, 'maximum_component_normalization': True, 'post_Q32_nonzero_proposal_linf': '1/32', 'equal_L2_claim': False, 'equal_projected_path_claim': False},
            'stronger_exact_model_bounds': {'value_absolute': '2/3', 'k_minimum': '2/5', 'k_maximum': '4/5', 'local_credit_absolute': '11/15', 'recursive_gradient_coordinate_absolute': '(11/3)*(1-(4/5)^10)', 'unit_gradient_coordinate_absolute': '22/3'},
            'outer_execution': outer, 'child_result_cpu_seconds': result['total_child_cpu_seconds'], 'child_result_wall_seconds': result['total_child_wall_seconds'],
            'artifact_sha256': {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted((attempt/'results').iterdir()) if p.is_file()},
            'audit_scope': {'original_training_rerun': False, 'additional_native_calls': 0, 'additional_assessment_worlds': 0, 'source_modified': False, 'production_claim': False}}


if __name__ == '__main__':
    print(json.dumps(review(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True, indent=2, allow_nan=False))

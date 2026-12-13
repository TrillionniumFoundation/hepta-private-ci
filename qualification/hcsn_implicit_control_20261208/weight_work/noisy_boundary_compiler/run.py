"""Execute the predeclared noisy conditional hidden-weight experiment."""
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np

import robust_compiler as robust
from robust_compiler import sealed_compiler as compiler
from qualify import fixture
from tight_bounds import TightLayer
import oracle

HERE = Path(__file__).resolve().parent
UPSTREAM = robust.UPSTREAM


def convert(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.integer, np.floating)):
        return value.item()
    if isinstance(value, dict):
        return {k: convert(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [convert(v) for v in value]
    return value


def new_context(rng, layer):
    return {'inputs': rng.uniform(-1.2, 1.2, 2),
            'laws': tuple(rng.dirichlet(np.full(n, 2.)) for n in layer.state_sizes)}


def predict(layer, program, context):
    return compiler.evaluate(layer, program, context['inputs'], context['laws'])


def independent(layer, program, context):
    _, gains, links = program.expand()
    floors = np.array([c.minimum_cost for c in layer.cells])
    return oracle.solve(layer.cells, program.drive(context['inputs']), context['laws'], gains, links, floors)


def systems(layer, contexts, controls):
    rows = [compiler.design_context(layer, ctx['inputs'], ctx['laws'], u)
            for ctx, u in zip(contexts, controls)]
    return np.stack([x[0] for x in rows]), np.stack([x[1] for x in rows])


def singular_summary(design, bases):
    return [{'row': i,
             'full_singular_values': np.linalg.svd(design[:, i, :], compute_uv=False),
             'reduced_singular_values': np.linalg.svd(design[:, i, :]@bases[i], compute_uv=False)}
            for i in range(4)]


def feature_perturbation_constants(layer):
    values = []
    for i in range(4):
        terms = np.r_[layer.value_control_bounds[i], layer.boundary_control_bounds[i]]
        if i >= 2:
            terms = np.r_[terms, layer.boundary_control_bounds[:2]]
        values.append(robust.stable_norm(terms))
    return np.asarray(values)


def uniform_feature_bounds(layer):
    """Fixed support, unit-mass law and |raw input|<=1.2, all legal controls."""
    local = [layer.local(i, 0.) for i in range(4)]
    values = np.stack([np.max(abs(x['fields']), axis=0) for x in local])
    values += layer.limits[:, None]*layer.value_control_bounds
    boundaries = abs(np.array([x['boundary'] for x in local]))+layer.limits*layer.boundary_control_bounds
    bounds = []
    for i in range(2):
        bounds.append(robust.stable_norm(np.r_[1., 1.2, 1.2, values[i], boundaries[i]]))
    for i in range(2, 4):
        bounds.append(robust.stable_norm(np.r_[1., values[i], boundaries[i], boundaries[:2]]))
    return np.asarray(bounds)


def parameter_bounds(layer, original, teacher, bases, Dret, tret, Dclean, tclean,
                     Dnoisy, tnoisy, observed, eta, method, fitted, weights, protocol):
    perturbation = feature_perturbation_constants(layer)
    m = len(Dnoisy)
    output = []
    for i in range(4):
        N = bases[i]
        zstar = N.T@(teacher.rows[i]-original.rows[i])
        projection_error = robust.stable_norm(teacher.rows[i]-original.rows[i]-N@zstar)
        _, beta, _ = robust.ridge_parameter(eta, observed, layer.limits, weights, i,
            protocol['contraction_budget'], protocol['trust_radius_per_row'])
        if method == 'exact_projection':
            A = np.concatenate([Dret[:, i, :], Dnoisy[:, i, :]])
            clean = np.concatenate([Dret[:, i, :], Dclean[:, i, :]])
            y = np.r_[tret[:, i], tnoisy[:, i]]
            residual_at_teacher = y-A@teacher.rows[i]
            clean_residual = np.r_[tret[:, i], tclean[:, i]]-clean@teacher.rows[i]
            teacher_parameter = teacher.rows[i]
        else:
            A = Dnoisy[:, i, :]@N
            clean = Dclean[:, i, :]@N
            y = tnoisy[:, i]-Dnoisy[:, i, :]@original.rows[i]
            residual_at_teacher = y-A@zstar
            clean_residual = (tclean[:, i]-Dclean[:, i, :]@original.rows[i])-clean@zstar
            teacher_parameter = zstar
        singular = np.linalg.svd(A, compute_uv=False)
        clean_singular = np.linalg.svd(clean, compute_uv=False)
        smin = float(singular[-1])
        residual_norm = robust.stable_norm(residual_at_teacher)
        noise_residual_bound = math.sqrt(m)*beta*eta+robust.stable_norm(clean_residual)
        if method != 'exact_projection':
            # The teacher is in the exact retention affine space up to the
            # sealed projection's floating roundoff. Account for that part.
            noise_residual_bound += np.linalg.norm(Dnoisy[:, i, :]-Dclean[:, i, :], 2)*projection_error
        design_change_bound = math.sqrt(m)*eta*perturbation[i]
        weyl = float(clean_singular[-1]-design_change_bound)
        apriori = (noise_residual_bound/weyl+projection_error) if weyl > 0 else None
        actual_error = None
        posterior_bound = None
        ridge_bias_bound = None
        if fitted['program'] is not None:
            delta = fitted['program'].rows[i]-teacher.rows[i]
            actual_error = robust.stable_norm(delta)
            if method in ('exact_projection', 'retention_ls'):
                posterior_bound = residual_norm/smin+projection_error
            elif method == 'retention_ridge':
                lam = fitted['solver_records'][i]['regularization']
                if lam == 0:
                    posterior_bound = residual_norm/smin+projection_error
                else:
                    normalized = singular/math.sqrt(m)
                    ridge_bias_bound = lam/(normalized[-1]**2+lam)*robust.stable_norm(zstar)
                    gain = float(np.max(normalized/(normalized*normalized+lam)))
                    posterior_bound = (ridge_bias_bound+gain*residual_norm/math.sqrt(m)
                                       +projection_error)
            else:
                zfit = fitted['solver_records'][i]['z']
                residual_fit = A@zfit-y
                observed_fit_bound = (robust.stable_norm(residual_fit)+residual_norm)/smin+projection_error
                trust_bound = (protocol['trust_radius_per_row']+robust.stable_norm(zstar)
                               +projection_error)
                posterior_bound = (min(observed_fit_bound, trust_bound)
                    if robust.stable_norm(zfit) <= protocol['trust_radius_per_row'] else observed_fit_bound)
        output.append({'row': i, 'noise_to_residual_constant': beta,
            'actual_teacher_residual_norm': residual_norm,
            'noise_to_residual_bound': noise_residual_bound,
            'source_outside_retention_nullspace_roundoff': projection_error,
            'noisy_smallest_singular_value': smin,
            'noisy_condition_number': float(singular[0]/singular[-1]),
            'clean_smallest_singular_value': float(clean_singular[-1]),
            'worst_case_design_perturbation_norm_bound': design_change_bound,
            'weyl_lower_bound': weyl,
            'worst_case_unregularized_parameter_bound': apriori,
            'actual_parameter_error': actual_error,
            'posterior_parameter_error_bound': posterior_bound,
            'ridge_bias_bound': ridge_bias_bound,
            'teacher_parameter_norm_for_bound': robust.stable_norm(teacher_parameter)})
    return output


def autonomous_checks(layer, program, teacher, contexts, teacher_outputs, clean_design,
                      clean_rhs, weights, row_bounds, param_bound_rows):
    kappa = float(np.max(row_bounds))
    boundary_factor = float(np.max(layer.boundary_control_bounds*weights))
    parameter_error = np.array([robust.stable_norm(program.rows[i]-teacher.rows[i]) for i in range(4)])
    records = []
    for j, (ctx, reference) in enumerate(zip(contexts, teacher_outputs)):
        actual = predict(layer, program, ctx)
        ctrl_error = abs(actual['control']-reference['control'])
        b_error = abs(actual['boundary']-reference['boundary'])
        candidate_residual = float(np.max(abs(actual['residual'])/weights))
        teacher_eq_residual = float(np.max(abs(
            np.sum(clean_design[j]*teacher.rows, axis=1)-clean_rhs[j])/weights))
        parameter_effect = float(np.max(abs(np.sum(clean_design[j]*(program.rows-teacher.rows), axis=1))/weights))
        behavioral_bound = boundary_factor*(parameter_effect+teacher_eq_residual+candidate_residual)/(1-kappa)
        cauchy = float(np.max(np.linalg.norm(clean_design[j], axis=1)*parameter_error/weights))
        cauchy_bound = boundary_factor*(cauchy+teacher_eq_residual+candidate_residual)/(1-kappa)
        noise_bound = None
        if all(x['posterior_parameter_error_bound'] is not None for x in param_bound_rows):
            pp = np.array([x['posterior_parameter_error_bound'] for x in param_bound_rows])
            feature_bound = float(np.max(np.linalg.norm(clean_design[j], axis=1)*pp/weights))
            noise_bound = boundary_factor*(feature_bound+teacher_eq_residual+candidate_residual)/(1-kappa)
        records.append({'index': j, 'reference_control': reference['control'],
            'control': actual['control'], 'reference_boundary': reference['boundary'],
            'boundary': actual['boundary'], 'control_max_error': float(ctrl_error.max()),
            'boundary_max_error': float(b_error.max()),
            'upper_boundary_max_error': float(b_error[2:].max()),
            'boundary_squared_error_sum': float(b_error@b_error),
            'weighted_control_error': float(np.max(ctrl_error/weights)),
            'parameter_effect_boundary_bound': behavioral_bound,
            'parameter_cauchy_boundary_bound': cauchy_bound,
            'noise_parameter_boundary_bound': noise_bound,
            'candidate_weighted_residual': candidate_residual,
            'root_iterations': actual['iterations']})
    return records


def main():
    started = time.perf_counter()
    protocol = json.loads((HERE/'PROTOCOL.json').read_text())
    sealed = json.loads((UPSTREAM/'COMPILER_RESULTS.json').read_text())
    hashes_before = {name: hashlib.sha256((UPSTREAM/name).read_bytes()).hexdigest()
                     for name in sealed['source_hashes']}
    if hashes_before != sealed['source_hashes']:
        raise RuntimeError('A sealed upstream source changed before this experiment')
    old_layer, _, _ = fixture()
    layer = TightLayer(old_layer.cells)
    original = compiler.Program(sealed['original_program'])
    teacher = compiler.Program(sealed['conditional_source_program'])
    weights = np.asarray(protocol['norm_weights'])
    source_certificate = compiler.weighted_row_bounds(layer, teacher, weights)
    assert source_certificate.max() < protocol['contraction_budget']
    retention, requested = [], []
    for record in sealed['independent_replay']:
        ctx = {'inputs': np.asarray(record['inputs']),
               'laws': tuple(np.asarray(x) for x in record['laws'])}
        if record['group'] == 'retention':
            retention.append(ctx)
        elif record['group'] == 'requested_targets':
            requested.append(ctx)
    training_rng = np.random.default_rng(protocol['new_training_context_seed'])
    requested += [new_context(training_rng, layer) for _ in range(24)]
    holdout_rng = np.random.default_rng(protocol['holdout_seed'])
    holdout = [new_context(holdout_rng, layer) for _ in range(protocol['holdout_contexts'])]
    costs = {}
    tick = time.perf_counter()
    retention_reference = [predict(layer, original, ctx) for ctx in retention]
    retention_teacher = [predict(layer, teacher, ctx) for ctx in retention]
    requested_reference = [predict(layer, teacher, ctx) for ctx in requested]
    costs['clean_training_and_retention_target_acquisition_seconds'] = time.perf_counter()-tick
    retention_error = max(float(np.max(abs(a['control']-b['control'])))
                          for a, b in zip(retention_reference, retention_teacher))
    tick = time.perf_counter()
    holdout_reference = [predict(layer, teacher, ctx) for ctx in holdout]
    holdout_original = [predict(layer, original, ctx) for ctx in holdout]
    costs['holdout_reference_and_no_edit_baseline_seconds'] = time.perf_counter()-tick
    clean_requested_controls = np.stack([x['control'] for x in requested_reference])
    retention_controls = np.stack([x['control'] for x in retention_reference])
    Dret, tret = systems(layer, retention, retention_controls)
    Dclean, tclean = systems(layer, requested, clean_requested_controls)
    Dhold, thold = systems(layer, holdout, np.stack([x['control'] for x in holdout_reference]))
    bases, retention_info = robust.retention_bases(Dret)
    baseline_errors = np.stack([a['boundary']-b['boundary']
                               for a, b in zip(holdout_reference, holdout_original)])
    no_edit = {'max_boundary_error': float(np.max(abs(baseline_errors))),
               'rms_boundary_error': float(np.sqrt(np.mean(baseline_errors**2))),
               'max_upper_boundary_error': float(np.max(abs(baseline_errors[:, 2:])))}
    context_bundle = {'scope': protocol['scope'], 'retention': retention,
        'requested_contexts': requested, 'holdout_contexts': holdout,
        'retention_controls': retention_controls, 'clean_requested_controls': clean_requested_controls,
        'holdout_reference_control': np.stack([x['control'] for x in holdout_reference]),
        'holdout_reference_boundary': np.stack([x['boundary'] for x in holdout_reference]),
        'original_program': original.rows, 'teacher_program': teacher.rows}
    context_path = HERE/'CONTEXTS.json'
    if context_path.exists():
        raise RuntimeError('Refusing to overwrite CONTEXTS.json')
    context_path.write_text(json.dumps(convert(context_bundle), indent=2, allow_nan=False)+'\n')
    noise_directions = {seed: np.random.default_rng(seed).uniform(-1., 1., (32, 4))
                        for seed in protocol['uniform_noise_seeds']}
    methods = list(protocol['methods'])
    records = []
    case_number = 0
    global_features = uniform_feature_bounds(layer)
    for count in protocol['training_new_context_counts']:
        for eta in protocol['noise_absolute_control_bounds']:
            repeats = [('uniform', seed) for seed in protocol['uniform_noise_seeds']]+[('quantization', None)]
            for noise_kind, seed in repeats:
                case_number += 1
                clean_controls = clean_requested_controls[:count]
                if eta == 0:
                    observed = clean_controls.copy()
                elif noise_kind == 'uniform':
                    observed = clean_controls+eta*noise_directions[seed][:count]
                else:
                    observed = 2*eta*np.rint(clean_controls/(2*eta))
                observed_error = float(np.max(abs(observed-clean_controls)))
                tick = time.perf_counter()
                domain_error = None
                try:
                    noisy_design, noisy_target = systems(layer, requested[:count], observed)
                except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
                    domain_error = str(error)
                design_seconds = time.perf_counter()-tick
                for method in methods:
                    record = {'case': case_number, 'new_training_contexts': count,
                        'eta': eta, 'noise_kind': noise_kind, 'seed': seed, 'method': method,
                        'observed_target_max_error': observed_error,
                        'target_open_box_margin': float(np.min(layer.limits-abs(observed))),
                        'target_field_design_seconds': design_seconds,
                        'target_domain_error': domain_error}
                    if domain_error is not None:
                        record.update({'accepted': False, 'refusals': ['target_domain: '+domain_error]})
                        records.append(record)
                        continue
                    tick = time.perf_counter()
                    try:
                        fitted = robust.fit(layer, original, Dret, tret, noisy_design, noisy_target,
                            observed, bases, weights, eta, method,
                            protocol['contraction_budget'], protocol['global_edit_budget'],
                            protocol['trust_radius_per_row'])
                    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
                        fitted = {'program': None, 'accepted': False,
                                  'refusals': ['fit_exception: '+str(error)], 'certificate': None,
                                  'solver_records': []}
                    record['fit_and_certificate_seconds'] = time.perf_counter()-tick
                    record.update({k: v for k, v in fitted.items() if k != 'program'})
                    if fitted['program'] is not None:
                        candidate = fitted['program']
                        record['program'] = candidate.rows
                        record['parameter_error_to_teacher'] = robust.stable_norm(candidate.rows-teacher.rows)
                        record['parameter_change_from_original'] = robust.stable_norm(candidate.rows-original.rows)
                        record['maximum_requested_preactivation_residual'] = float(np.max(abs(
                            np.einsum('nij,ij->ni', noisy_design, candidate.rows)-noisy_target)))
                    pbound = parameter_bounds(layer, original, teacher, bases, Dret, tret,
                        Dclean[:count], tclean[:count], noisy_design, noisy_target,
                        observed, eta, method, fitted, weights, protocol)
                    record['parameter_perturbation_bounds'] = pbound
                    if fitted['accepted']:
                        tick = time.perf_counter()
                        # Only autonomous solves; target controls are not fed to these forwards.
                        played = autonomous_checks(layer, fitted['program'], teacher,
                            holdout, holdout_reference, Dhold, thold, weights,
                            fitted['certificate']['weighted_row_bounds'], pbound)
                        retained = [predict(layer, fitted['program'], ctx) for ctx in retention]
                        independent_value = independent(layer, fitted['program'], holdout[0])
                        first = played[0]
                        independent_error = float(max(
                            np.max(abs(independent_value['control']-first['control'])),
                            np.max(abs(independent_value['boundary']-first['boundary']))))
                        record['autonomous_validation_seconds'] = time.perf_counter()-tick
                        retention_b_error = max(float(np.max(abs(x['boundary']-y['boundary'])))
                            for x, y in zip(retained, retention_reference))
                        retention_u_error = max(float(np.max(abs(x['control']-y['control'])))
                            for x, y in zip(retained, retention_reference))
                        maximum_b_error = max(x['boundary_max_error'] for x in played)
                        record['holdout'] = {'maximum_boundary_error': maximum_b_error,
                            'rms_boundary_error': math.sqrt(sum(x['boundary_squared_error_sum'] for x in played)/(4*len(played))),
                            'maximum_upper_boundary_error': max(x['upper_boundary_max_error'] for x in played),
                            'maximum_control_error': max(x['control_max_error'] for x in played),
                            'fidelity_gate': maximum_b_error <= protocol['predeclared_behavior_thresholds']['holdout_boundary_max_error'],
                            'maximum_bound_violation': max(max(0., x['boundary_max_error']-x['parameter_effect_boundary_bound']) for x in played),
                            'independent_oracle_first_context_error': independent_error,
                            'autonomous_records': played}
                        record['retention'] = {'maximum_boundary_error': retention_b_error,
                            'maximum_control_error': retention_u_error,
                            'retention_gate': retention_b_error <= protocol['predeclared_behavior_thresholds']['retention_boundary_max_error']}
                        record['rms_error_relative_to_no_edit'] = record['holdout']['rms_boundary_error']/max(no_edit['rms_boundary_error'], 1e-30)
                        bb = np.array([x['posterior_parameter_error_bound'] for x in pbound])
                        contraction = float(max(fitted['certificate']['weighted_row_bounds']))
                        record['whole_declared_context_domain_boundary_bound'] = float(
                            max(layer.boundary_control_bounds*weights)/(1-contraction)
                            *np.max(global_features*bb/weights))
                    records.append(record)
                if case_number % 5 == 0:
                    print(json.dumps({'completed_noise_cases': case_number,
                                      'fit_records': len(records)}, separators=(',', ':')), flush=True)

    rejections = {}
    for name, test_control in [('target_on_open_box_edge', retention_controls[0].copy()),
                                ('nonfinite_target', retention_controls[0].copy())]:
        test_control[0] = layer.limits[0] if name == 'target_on_open_box_edge' else float('nan')
        try:
            compiler.design_context(layer, retention[0]['inputs'], retention[0]['laws'], test_control)
            rejections[name] = False
        except compiler.CompilationRefused:
            rejections[name] = True
    accepted = [x for x in records if x['accepted']]
    exact_zero = [x for x in accepted if x['method'] == 'exact_projection' and x['eta'] == 0]
    summaries = []
    for count in protocol['training_new_context_counts']:
        for kind in ('uniform', 'quantization'):
            for eta in protocol['noise_absolute_control_bounds']:
                for method in methods:
                    group = [x for x in records if x['new_training_contexts'] == count and x['noise_kind'] == kind
                             and x['eta'] == eta and x['method'] == method]
                    legal = [x for x in group if x['accepted']]
                    summaries.append({'new_training_contexts': count, 'noise_kind': kind, 'eta': eta,
                        'method': method, 'attempts': len(group), 'accepted': len(legal),
                        'holdout_gate_passes': sum(x['holdout']['fidelity_gate'] for x in legal),
                        'retention_gate_passes': sum(x['retention']['retention_gate'] for x in legal),
                        'maximum_holdout_boundary_error': max((x['holdout']['maximum_boundary_error'] for x in legal), default=None),
                        'median_holdout_boundary_error': float(np.median([x['holdout']['maximum_boundary_error'] for x in legal])) if legal else None,
                        'maximum_teacher_parameter_error': max((x['parameter_error_to_teacher'] for x in legal), default=None),
                        'refusal_reasons': [x['refusals'] for x in group if not x['accepted']]})
    hash_unchanged = all(hashlib.sha256((UPSTREAM/k).read_bytes()).hexdigest() == v
                         for k, v in hashes_before.items())
    gates = {
        'upstream_unchanged': hash_unchanged,
        'zero_noise_original_projection': len(exact_zero) == 8 and max(x['holdout']['maximum_boundary_error'] for x in exact_zero) < 3e-9,
        'teacher_retention': retention_error < 3e-9,
        'accepted_retention': all(x['retention']['retention_gate'] for x in accepted),
        'accepted_certificates': all(x['certificate']['accepted'] for x in accepted),
        'boundary_perturbation_bounds': all(x['holdout']['maximum_bound_violation'] < 5e-11 for x in accepted),
        'independent_oracle': all(x['holdout']['independent_oracle_first_context_error'] < 3e-9 for x in accepted),
        'explicit_target_rejections': all(rejections.values())}
    parameter_bound_violation = max((max(0., row['actual_parameter_error']-row['posterior_parameter_error_bound'])
        for record in records if record.get('program') is not None
        for row in record['parameter_perturbation_bounds']), default=0.)
    residual_bound_violation = max((max(0., row['actual_teacher_residual_norm']-row['noise_to_residual_bound'])
        for record in records if 'parameter_perturbation_bounds' in record
        for row in record['parameter_perturbation_bounds']), default=0.)
    gates['parameter_perturbation_bounds'] = parameter_bound_violation < 5e-8
    gates['noise_residual_bounds'] = residual_bound_violation < 5e-10
    source_paths = [HERE/'PROTOCOL.json', HERE/'robust_compiler.py', Path(__file__), context_path]
    result = {'schema': 'hcsn.noisy-boundary-compiler.results.v1',
        'status': 'PASS' if all(gates.values()) else 'QUALIFICATION_FAILED',
        'qualification_gates': gates, 'scope': protocol['scope'],
        'summary': {'fit_attempts': len(records), 'accepted': len(accepted),
                    'holdout_fidelity_gate_passes': sum(x['holdout']['fidelity_gate'] for x in accepted),
                    'teacher_retention_max_control_error': retention_error,
                    'no_edit_holdout_baseline': no_edit,
                    'maximum_parameter_bound_violation': parameter_bound_violation,
                    'maximum_noise_residual_bound_violation': residual_bound_violation,
                    'elapsed_seconds_context_only': time.perf_counter()-started},
        'cost_accounting': costs, 'teacher_weighted_row_bounds': source_certificate,
        'teacher_row_edit_norms': [robust.stable_norm(teacher.rows[i]-original.rows[i]) for i in range(4)],
        'retention_svd': retention_info,
        'clean_design_singular_values': {str(n): singular_summary(np.concatenate([Dret, Dclean[:n]]), bases)
                                        for n in protocol['training_new_context_counts']},
        'global_feature_norm_bounds': global_features,
        'explicit_rejections': rejections, 'group_summaries': summaries, 'records': records,
        'upstream_source_hashes': hashes_before,
        'source_sha256': {str(p.relative_to(HERE)): hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths},
        'limits': ['All clean targets come from a known admissible teacher; no target discovery from labels.',
                   'Fresh holdout laws are fixed during each simultaneous solve; no evolving-law trajectory assertion.',
                   'Zero-noise uniform/quantization repeats are duplicates, not independent evidence.',
                   'Failed behavior gates and compiler refusals are substantive outcomes, not qualification errors.',
                   'Regularization uses observed training controls and the predeclared noise upper bound, never holdout.']}
    destination = HERE/('RESULTS.json' if all(gates.values()) else 'RESULTS_INITIAL.json')
    if destination.exists():
        raise RuntimeError('Refusing to overwrite '+str(destination))
    destination.write_text(json.dumps(convert(result), indent=2, allow_nan=False)+'\n')
    print(json.dumps(convert({'status': result['status'], 'summary': result['summary'], 'gates': gates}), indent=2), flush=True)
    if not all(gates.values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()

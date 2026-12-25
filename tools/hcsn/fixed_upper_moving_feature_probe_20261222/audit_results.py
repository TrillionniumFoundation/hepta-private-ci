"""Read-only independent audit of all fixed moving-feature seeds; no fitting or ODE replay."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import numpy as np
import audit_support as s

HERE, BASE, base = s.HERE, s.BASE, s.base
MEMBERS = {'RESULTS.json', 'TRACE.json', 'PARAMETERS.npz', 'OUTPUTS.npz'}
STATUS = {'completed', 'failed', 'budget_exhausted'}


def inventories(audit, p, o, refs, r, complete):
    expected_p = {f'body_{key}_{layer}' for key in s.KEYS for layer in range(2)} | {'initial_state'}
    expected_p.update(kind+'_'+name for name in s.NEW for kind in
                      ('mean', 'scale', 'prior', 'head', 'last_retained_head'))
    expected_p.update('baseline_'+kind+'_'+name for name in s.SAVED for kind in ('mean', 'scale', 'prior', 'head'))
    expected_p.add('baseline_reservoir_B')
    expected_o = {split+'_'+kind for split in ('fit', 'development') for kind in ('x', 'y', 'ids')}
    expected_o.update('moving_'+split+'_'+kind for split in ('fit', 'development')
                      for kind in ('states', 'observations', 'mr_jacobians'))
    expected_o.update(name+'_'+split+'_'+kind for name in {**s.NEW, **s.SAVED}
                      for split in ('fit', 'development') for kind in ('features', 'logits'))
    audit.require('inventory/parameters', set(p)-refs == expected_p if complete else set(p)-refs <= expected_p)
    audit.require('inventory/outputs', set(o) == expected_o if complete else set(o) <= expected_o)
    audit.require('inventory/trace_arrays', {key for key in p if key.startswith('trace__')} == refs)
    audit.require('identity/parameter_arrays', r['parameter_arrays'] == {key: s.identity(v) for key, v in p.items()})
    audit.require('identity/output_arrays', r['output_arrays'] == {key: s.identity(v) for key, v in o.items()})
    return dict(parameter_arrays=len(p), output_arrays=len(o), dense_trace_arrays=len(refs))


def saved_baselines(audit, seed, p, o, r, records, complete):
    if 'saved_baseline_receipt' not in r:
        audit.require('saved/receipt', not complete)
        return dict(status='not_reached')
    record, receipt = records[str(seed)], r['saved_baseline_receipt']
    raw = (BASE.parent.parent/record['artifact_path']).read_bytes()
    audit.require('saved/archive_identity', s.sha(raw) == record['artifact_sha256'] and
                  len(raw) == record['artifact_bytes'])
    old_members = base.read_zip(raw)
    audit.require('saved/member_identity', set(old_members) == MEMBERS and
                  {key: s.sha(v) for key, v in old_members.items()} == record['member_sha256'])
    for name, want in record['selected_arrays']['PARAMETERS.npz'].items():
        audit.require('saved/parameter/'+name, s.identity(p['baseline_'+name]) == want)
    for name, want in record['selected_arrays']['OUTPUTS.npz'].items():
        if name.startswith('reservoir_') and name.endswith('_history'):
            split = name.split('_')[1]
            value = o['reservoir_history48_'+split+'_features'].reshape(-1, 8, 6)
        else:
            value = o[name]
        audit.require('saved/output/'+name, s.identity(value) == want)
    mappings = dict(artifact_sha256='artifact_sha256', frozen_commit='frozen_commit',
                    protocol_sha256='protocol_sha256', original_route='original_route',
                    original_environment='environment', original_phases='original_phases',
                    original_compute_envelope='original_compute_envelope', selected_arrays='selected_arrays',
                    source_sha256='source_sha256', optimizer_status='retained_optimizer_status')
    for field, source in mappings.items():
        audit.require('saved/receipt/'+field, receipt[field] == record[source])
    audit.require('saved/no_new_work', receipt['new_optimizer_calls'] == receipt['new_neural_forward_calls'] ==
                  receipt['new_bp_calls'] == 0)
    for name in s.SAVED:
        for split in ('fit', 'development'):
            value = s.raw_features(o, split, name)
            audit.require('saved/representation_identity/'+name+'/'+split,
                          s.identity(value) == receipt['representation_arrays'][name][split])
    return dict(route=record['original_route'], old_environment=record['environment'],
                old_timing=record['original_compute_envelope'], new_baseline_fit=False)


def audit_seed(path, seed, spec, data, records, expected_sources, protocol_sha, commit):
    report = dict(seed=seed, status='missing', eligible_for_complete_aggregate=False, artifact=str(path))
    if not path.exists():
        report['audit'] = dict(passed=False, checks=0, errors=[dict(check='artifact/missing')])
        return report
    audit = base.Audit()
    try:
        raw = path.read_bytes()
        report['artifact_sha256'] = s.sha(raw)
        files = base.read_zip(raw)
        audit.require('archive/four_members', set(files) == MEMBERS)
        if set(files) != MEMBERS:
            raise ValueError('unexpected moving-feature outer archive')
        r = s.strict_json(files['RESULTS.json'])
        p, o = s.numeric_npz(files['PARAMETERS.npz']), s.numeric_npz(files['OUTPUTS.npz'])
        refs = set()
        trace = s.restore_trace(s.strict_json(files['TRACE.json']), p, refs)
        complete = r['status'] == 'completed'
        report.update(status=r['status'], result=r)
        audit.require('identity/schema', r['schema'] == 'hepta.hcsn.fixed-H.moving-feature-results.v1')
        audit.require('identity/status_seed', r['status'] in STATUS and r['seed'] == seed)
        audit.require('identity/protocol_commit', r['protocol_sha256'] == protocol_sha and r['frozen_commit'] == commit)
        audit.require('identity/sources', r['source_sha256'] == expected_sources)
        audit.require('identity/request', r['request_id'] == spec['execution']['request_id_template'].format(seed=seed))
        audit.require('identity/environment_id', r['selected_environment_id'] == spec['execution']['environment_id'])
        for key, value in spec['execution']['versions'].items():
            audit.require('identity/environment/'+key, r['environment'][key] == value)
        audit.require('identity/threads', r['environment']['blas_thread_environment'] ==
                      {key:'1' for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')})
        audit.require('identity/payloads', r['output_sha256'] == {name: s.sha(files[name])
                      for name in ('TRACE.json', 'PARAMETERS.npz', 'OUTPUTS.npz')})
        audit.require('identity/zero_body_training', r['body_bp_calls'] == r['body_updates'] == 0)
        audit.require('identity/arm_order', r['newly_fitted_arms'] == list(s.NEW) and r['saved_baseline_arms'] == list(s.SAVED))
        audit.require('trace/arms', set(trace) == set(s.NEW) if complete else set(trace) <= set(s.NEW))
        audit.require('trace/statuses', r['optimizer_status'] == {name: entry.get('status') for name, entry in trace.items()})
        for key, array in data.items():
            if key in o:
                audit.require('data/'+key, s.identity(o[key]) == s.identity(array))
                audit.require('data/'+key+'/descriptor', r['input_arrays'][key] == s.identity(array))
            else:
                audit.require('data/'+key+'/present', not complete)
        audit.section('inventory', inventories, p, o, refs, r, complete)
        audit.section('initial', s.initial, seed, p, r, spec, complete)
        audit.section('history', s.histories, p, o, r, spec, complete)
        math_result = audit.section('heads', s.head_math, p, o, r, trace, data, spec, complete)
        report['recomputed_metrics'] = {} if math_result is None else math_result['metrics']
        audit.section('nested', s.nested, p, o, data)
        audit.section('saved_baselines', saved_baselines, seed, p, o, r, records, complete)
        audit.section('diagnostics', s.diagnostics, p, o, r, complete)
        audit.section('timing', s.durations, r, spec, complete)
        if complete:
            audit.require('complete/metrics', set(report['recomputed_metrics']) == set(s.NEW)|set(s.SAVED)
                          and all(set(v) == {'fit', 'development'} for v in report['recomputed_metrics'].values()))
            audit.require('complete/parameter_counts', r['parameter_counts'] == dict(fixed_body=78,
                hidden_state_coordinates=18, learned_heads={name:(width+1)*10 for name,width in s.NEW.items()},
                saved_reservoir_fixed_matrix=30, saved_input_flat40_fixed_body=0))
            audit.require('complete/setup_inverse_count', r['construction_cost_inverse_calls_from_qualified_source'] == 4)
        report['eligible_for_complete_aggregate'] = complete and not audit.errors
    except Exception as error:
        audit.errors.append(dict(check='artifact/exception', exception=type(error).__name__, detail=str(error)))
        report['eligible_for_complete_aggregate'] = False
    report['audit'] = audit.report()
    return report


def run(results, protocol_sha, commit):
    if not re.fullmatch('[0-9a-f]{64}', protocol_sha or '') or not re.fullmatch('[0-9a-f]{40}', commit or ''):
        raise ValueError('explicit sealed protocol SHA and published commit required')
    protocol_raw = (HERE/'PROTOCOL.json').read_bytes()
    if s.sha(protocol_raw) != protocol_sha:
        raise ValueError('current protocol differs from explicit sealed pin')
    spec = s.strict_json(protocol_raw)
    if spec['status'] != 'sealed_before_new_fitting':
        raise ValueError('real result audit requires the sealed scientific protocol')
    source_ids = {name:s.sha((BASE/name).read_bytes()) for name in spec['science_source_sha256']}
    if source_ids != spec['science_source_sha256']:
        raise ValueError('scientific source closure differs')
    source_ids['fixed_upper_moving_feature_probe_20261222/PROTOCOL.json'] = protocol_sha
    data_raw = (BASE/'fixed_upper_pilot_20261222'/'data'/'DATA.npz').read_bytes()
    manifest_raw = (BASE/'fixed_upper_pilot_20261222'/'data'/'DATA_MANIFEST.json').read_bytes()
    if (s.sha(data_raw), s.sha(manifest_raw)) != (spec['data']['data_sha256'], spec['data']['manifest_sha256']):
        raise ValueError('selected data identity differs')
    data = s.numeric_npz(data_raw)
    if set(data) != {split+'_'+kind for split in ('fit', 'development') for kind in ('x', 'y', 'ids')}:
        raise ValueError('selected data inventory differs')
    manifest = s.strict_json(manifest_raw)
    for key, array in data.items():
        if s.identity(array) != manifest['arrays'][key]:
            raise ValueError('selected data array identity differs: '+key)
    baseline_raw = (HERE/'BASELINE_IDENTITIES.json').read_bytes()
    if s.sha(baseline_raw) != spec['baselines']['identities_sha256']:
        raise ValueError('baseline identity manifest differs')
    baseline = s.strict_json(baseline_raw)
    reports = [audit_seed(results/f'MOVING_FEATURE_SEED_{seed}.zip', seed, spec, data,
               baseline['records'], source_ids, protocol_sha, commit) for seed in s.SEEDS]
    return dict(schema='hepta.hcsn.fixed-H.moving-feature-saved-audit.v1',
        frozen_commit=commit, protocol_sha256=protocol_sha, source_sha256=source_ids,
        auditor_sha256=s.sha(Path(__file__).read_bytes()),
        support_sha256=s.sha((HERE/'audit_support.py').read_bytes()),
        inherited_algebra_sha256=s.BASE_SHA, bounded_npz_reader_sha256=s.HISTORY_SHA,
        selected_data_sha256=s.sha(data_raw), data_manifest_sha256=s.sha(manifest_raw),
        baseline_identities_sha256=s.sha(baseline_raw),
        scope=dict(new_fitting=False, ode_integration_replayed=False, neural_vjp_replayed=False,
            saved_boundary_recurrence_recomputed=True, static_reference_risk_formula_recomputed=True,
            feature_authenticity='conditional on retained x/v trajectories and scalar-field observations; no hidden-state ODE replay or execution attestation',
            optimizer='all saved Newton gradients/Hessians/Armijo candidates and endpoints independently recomputed; no linear solve or optimizer update',
            normal_residuals='Stored and independently rounded Kronecker residuals must each satisfy the unchanged 1e-10 gate. Their numerical difference is reported, not required to equal below a second unrelated tolerance. This rule was fixed before any moving-feature result.',
            armijo='Roundoff-ambiguous independent comparisons are listed; the saved exact decision is separately checked.',
            endpoint_lock='Source review and recorded markers are not independent timing attestation.',
            baselines='Exact old ZIP/member/array identities retained; no baseline fitting, trajectory replay or contemporaneous speed control.'),
        tolerances=dict(absolute=base.ATOL, relative=base.RTOL, original_linear_residual_gate=1e-10),
        interpretation=spec['interpretation'], status_counts=dict(Counter(r['status'] for r in reports)),
        seeds=reports, aggregate=base.aggregate(reports, list(s.NEW)+list(s.SAVED)))


def self_check():
    audit = base.Audit()
    scoped = s.Scoped(audit, 'synthetic')
    scoped.close('newton/state_0/saved_residual', 4.29e-15, 8.88e-11)
    bad = base.Audit()
    s.Scoped(bad, 'synthetic').close('newton/state_0/saved_residual', 1.01e-10, 4e-15)
    audit.require('synthetic/both_original_gates_enforced', not audit.errors and len(bad.errors) == 1)
    labels = np.arange(10)
    z = np.column_stack((np.zeros((10, 6)), np.ones(10)))
    prior = np.zeros((7, 10))
    values, _, gradient = base.ce_values(z, labels, prior, prior)
    norm = float(np.max(np.abs(gradient)))
    settings = dict(max_iterations=30, stationarity_relative=1e-10, armijo_c=1e-4, shrink=.5, max_backtracks=20)
    trace = dict(status='stationary', states=[dict(iteration=0, weights=prior, gradient=gradient,
                 gradient_inf=norm, **values)], solves=[], trials=[], threshold=1e-10*(1+norm),
                 counts=dict(objective=1, gradient=1, hessian=0, spd_solve=0, lstsq=0))
    base.audit_newton(s.Scoped(audit, 'balanced'), trace, z, labels, prior, prior, settings)
    key = 'trace__moving_mr_last6__states__0__weights'
    encoded = dict(moving_mr_last6=dict(states=[dict(weights=dict(npz='PARAMETERS.npz', key=key,
                   shape=[7, 10], dtype='float64'))]))
    refs = set()
    restored = s.restore_trace(encoded, {key:prior}, refs)
    audit.require('synthetic/trace_roundtrip', refs == {key} and
                  np.array_equal(restored['moving_mr_last6']['states'][0]['weights'], prior))
    wrong = {**encoded['moving_mr_last6']['states'][0]['weights'], 'key':key+'_wrong'}
    try:
        s.restore_trace(wrong, {key:prior}, set(), path=key)
    except ValueError:
        rejected = True
    else:
        rejected = False
    audit.require('synthetic/alias_rejected', rejected)
    return dict(schema='hepta.hcsn.fixed-H.moving-feature-auditor-self-check.v1',
                status='passed' if not audit.errors else 'failed', audit=audit.report(),
                auditor_sha256=s.sha(Path(__file__).read_bytes()),
                support_sha256=s.sha((HERE/'audit_support.py').read_bytes()),
                real_data_read=False, real_results_read=False, real_fits=0, synthetic_optimizer_calls=0,
                linear_solves=0, neural_forward=0, neural_vjp=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=HERE/'results')
    parser.add_argument('--protocol-sha256')
    parser.add_argument('--frozen-commit')
    parser.add_argument('--self-check', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = self_check() if args.self_check else run(args.results, args.protocol_sha256, args.frozen_commit)
    with args.output.open('x') as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write('\n')
    if args.self_check:
        print(json.dumps(dict(status=result['status'], checks=result['audit']['checks'],
                              errors=result['audit']['errors'], sha256=s.sha(args.output.read_bytes()))))
    else:
        print(json.dumps(dict(status_counts=result['status_counts'],
                              verified_complete_seeds=result['aggregate']['verified_complete_seeds'],
                              complete=result['aggregate']['complete_five_seed_aggregate'],
                              errors={str(r['seed']):r.get('audit', {}).get('errors') for r in result['seeds']},
                              sha256=s.sha(args.output.read_bytes()))))

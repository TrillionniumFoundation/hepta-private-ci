"""Independent saved-array/Newton audit for the sealed phase head refit."""
import argparse
import json
import math
from pathlib import Path
import re
import sys
import time
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE/'fixed_upper_phase_pilot_20261222'))
import analysis_common as common
base = common.base
RUNNER_SHA = '6401e9ab93d83e413ee425e366e0e51c8262d1f4c3b99f953a5e5760367ac345'
HELPER_SHA = 'd25455d86500aac9500a35b33e87338591f6c54751fb2973a3a4826a3ca4f041'
NEW_ARM = 'phase_joint_head_refit_ce_newton'
ARMS = ('saved_phase_joint_adam', NEW_ARM, 'saved_phase_frozen_ce_newton')
OUTER = {'RESULTS.json','TRACE.json','PARAMETERS.npz','OUTPUTS.npz'}
BODY = ('U_0','U_1','bias_0','bias_1')
ORIGINAL_PARAMETERS = tuple(prefix+key for prefix in ('body0_','body_joint_') for key in BODY)+(
    'head0','head_phase_joint_adam','head_phase_frozen_ce_newton','phase_mean','phase_scale','initial_state')
ORIGINAL_OUTPUTS = ('fit_x','fit_y','fit_ids','development_x','development_y','development_ids')+tuple(
    source+'_'+split+'_features' for source in ('phase_initial','phase_joint') for split in ('fit','development'))+tuple(
    arm+'_'+split+'_logits' for arm in ('phase_joint_adam','phase_frozen_ce_newton') for split in ('fit','development'))


def identity(value):
    return dict(shape=list(value.shape), dtype=str(value.dtype),
                sha256=common.sha(np.ascontiguousarray(value).tobytes()))


def problem_design(parameters, outputs, feature_source, split):
    return base.design(outputs[feature_source+'_'+split+'_features'],
                       parameters['phase_mean'], parameters['phase_scale'])


def inspect_context(protocol_sha, frozen_commit):
    if re.fullmatch('[0-9a-f]{40}', frozen_commit) is None:
        raise ValueError('explicit published commit required')
    raw = (HERE/'PROTOCOL.json').read_bytes()
    if common.sha(raw) != protocol_sha:
        raise ValueError('explicit protocol pin differs from repository bytes')
    spec = base.strict_json(raw)
    if spec['status'] != 'sealed_before_new_fitting' or spec['seeds'] != list(common.SEEDS):
        raise ValueError('sealed fixed-five-seed protocol required')
    if spec['frozen_ce']['lambda'] != 1 or tuple(spec['arms']) != ARMS:
        raise ValueError('independent audit supports this fixed lambda and arm contract only')
    if common.sha(Path(common.__file__).read_bytes()) != HELPER_SHA:
        raise ValueError('original artifact helper changed')
    expected = {**spec['dependencies'], 'fixed_upper_phase_head_refit_20261222/PROTOCOL.json': protocol_sha,
                'fixed_upper_phase_head_refit_20261222/run_seed.py': RUNNER_SHA}
    if any(common.sha((BASE/name).read_bytes()) != digest for name,digest in expected.items()):
        raise ValueError('sealed source dependency changed')
    return spec, expected


def audit_identity(audit, result, members, seed, spec, sources, protocol_sha, commit):
    audit.require('identity/schema', result['schema'] == 'hepta.hcsn.fixed-H.phase-head-refit-results.v1')
    audit.require('identity/seed', result['seed'] == seed)
    audit.require('identity/new_protocol', result['protocol_sha256'] == protocol_sha)
    audit.require('identity/new_commit', result['frozen_commit'] == commit)
    audit.require('identity/source_map', result['source_sha256'] == sources)
    audit.require('identity/original_experiment', result['original_experiment'] == spec['source_experiment'])
    audit.require('identity/request', result['request_id'] == spec['request']['id_template'].format(seed=seed))
    audit.require('identity/route', result['execution'] == dict(route='rog', environment_id=spec['transport']['environment_id']))
    audit.require('identity/development_exposed', result['development_exposed'] is True)
    audit.require('identity/payloads', result['output_sha256'] == {
        name: common.sha(raw) for name,raw in members.items() if name != 'RESULTS.json'})
    env = result['environment']
    audit.require('identity/environment_versions', (env['python'],env['numpy'],env['scipy']) == ('3.14.4','2.3.5','1.16.3'))
    audit.require('identity/blas_threads', env['blas_thread_environment'] == {
        key:'1' for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')})


def audit_original_arrays(audit, result, parameters, outputs, original):
    audit.require('arrays/parameter_inventory', set(parameters) == set(ORIGINAL_PARAMETERS)|
                  {'head_'+NEW_ARM,'head_refit_last_retained'})
    audit.require('arrays/output_inventory', set(outputs) == set(ORIGINAL_OUTPUTS)|
                  {NEW_ARM+'_fit_logits',NEW_ARM+'_development_logits'})
    expected_retained = {}
    for collection, names in ((parameters,ORIGINAL_PARAMETERS),(outputs,ORIGINAL_OUTPUTS)):
        original_collection = original['parameters'] if collection is parameters else original['outputs']
        for name in names:
            actual, expected = collection[name], original_collection[name]
            audit.require('arrays/'+name, identity(actual) == identity(expected))
            expected_retained[name] = identity(expected)
    audit.require('arrays/retained_before_fitting', result['retained_array_sha256_before_fitting'] == expected_retained)
    audit.require('arrays/original_artifact', result['original_artifact_sha256'] == original['artifact_sha256'])
    audit.require('arrays/original_raw_inputs', result['original_input_arrays'] == original['result']['input_arrays'])
    audit.require('arrays/original_manifest', result['original_data_manifest'] == original['result']['data_manifest'])
    audit.require('arrays/parameter_descriptors', result['parameter_arrays'] == {
        name:identity(value) for name,value in parameters.items()})
    audit.require('arrays/output_descriptors', result['output_arrays'] == {
        name:identity(value) for name,value in outputs.items()})


def audit_metrics(audit, result, parameters, outputs):
    computed = {}
    for arm, source, head_name in (
        ('saved_phase_joint_adam','phase_joint','head_phase_joint_adam'),
        (NEW_ARM,'phase_joint','head_'+NEW_ARM),
        ('saved_phase_frozen_ce_newton','phase_initial','head_phase_frozen_ce_newton')):
        computed[arm] = {}
        for split in ('fit','development'):
            z = problem_design(parameters, outputs, source, split)
            logits = z@parameters[head_name]
            name = (arm[len('saved_'):] if arm.startswith('saved_') else arm)+'_'+split+'_logits'
            audit.close('metrics/'+arm+'/'+split+'/logits', outputs[name], logits)
            values, _ = base.metrics(logits, outputs[split+'_y'])
            base.check_values(audit, 'metrics/'+arm+'/'+split, result['metrics'][arm][split], values)
            computed[arm][split] = values
    z = problem_design(parameters, outputs, 'phase_joint', 'fit')
    comparisons = {}
    for label, head_name in (('saved_joint','head_phase_joint_adam'),('refit','head_'+NEW_ARM)):
        value, _, gradient = base.ce_values(z, outputs['fit_y'], parameters[head_name], parameters['head0'])
        comparisons[label] = dict(penalized_sum_ce=value['objective'], gradient_l2=float(np.linalg.norm(gradient)),
            gradient_inf=float(np.max(np.abs(gradient))), prior_penalty=value['prior_penalty'])
        base.check_values(audit, 'objective/'+label, result['fixed_body_objective_comparison'][label], comparisons[label])
    gap = comparisons['refit']['gradient_l2']**2/2
    difference = comparisons['refit']['penalized_sum_ce']-comparisons['saved_joint']['penalized_sum_ce']
    tolerance = 2e-8*(1+abs(comparisons['saved_joint']['penalized_sum_ce']))
    audit.require('objective/strong_convex_feasible_comparison', difference <= gap+tolerance,
                  dict(refit_minus_saved=difference,gradient_gap_bound=gap,numerical_tolerance=tolerance))
    body_penalty = .05*sum(float(np.sum((parameters['body_joint_'+key]-parameters['body0_'+key])**2)) for key in BODY)
    audit.close('objective/unchanged_body_constant',result['unchanged_body_sum_penalty'],body_penalty)
    return dict(metrics=computed, comparisons=comparisons, gradient_gap_bound=gap,
                refit_minus_saved_penalized_fit=difference, numerical_tolerance=tolerance)


def audit_durations(audit, result, trace):
    expected = {'source_validation','retain_source_arrays','assemble_fixed_problem',
                'head_refit_optimization','endpoint_scoring'}
    audit.require('timing/complete_phases',set(result['phases'])==expected)
    for phase,times in {**result['phases'],'compute_envelope':result['compute_envelope']}.items():
        audit.require('timing/'+phase,all(isinstance(times[key],(int,float)) and math.isfinite(times[key])
                       and times[key]>=0 for key in ('wall_seconds','cpu_seconds')))
    for clock in ('wall_seconds','cpu_seconds'):
        audit.require('timing/phase_sum_'+clock,
            sum(row[clock] for row in result['phases'].values()) <= result['compute_envelope'][clock]+1e-8)
        audit.require('timing/optimizer_subset_'+clock,
            trace[NEW_ARM]['timing'][clock] <= result['phases']['head_refit_optimization'][clock]+1e-8)
    lock, score, wall = (result['fit_endpoint_lock_elapsed_seconds'],
        result['first_new_endpoint_scoring_elapsed_seconds'], result['compute_envelope']['wall_seconds'])
    audit.require('timing/recorded_endpoint_clock', math.isfinite(lock) and math.isfinite(score) and 0<=lock<=score<=wall)
    audit.require('timing/recorded_lock_flag', result['fit_endpoint_locked'] is True)
    audit.require('timing/science_budget', wall<=555+1.)
    return 'Only recorded duration/clock consistency is checked; these fields alone do not prove execution order.'


def audit_seed(path, seed, spec, sources, protocol_sha, commit):
    response = dict(seed=seed,status='missing',eligible_for_complete_aggregate=False)
    if not path.exists():
        return response
    audit = base.Audit()
    try:
        raw = path.read_bytes()
        if len(raw)>base.LIMIT:
            raise ValueError('outer artifact exceeds 16 MiB')
        response['artifact_sha256'] = common.sha(raw)
        members = base.read_zip(raw)
        if set(members)!=OUTER:
            raise ValueError('requires exact four-member scientific archive')
        result, trace = base.strict_json(members['RESULTS.json']),base.strict_json(members['TRACE.json'])
        parameters, outputs = base.read_npz(members['PARAMETERS.npz']),base.read_npz(members['OUTPUTS.npz'])
        response.update(status=result['status'],result=result)
        audit.section('identity',audit_identity,result,members,seed,spec,sources,protocol_sha,commit)
        audit.require('trace/single_refit_arm',set(trace).issubset({NEW_ARM}))
        original = common.load_seed(seed)
        if result['status']=='completed':
            audit.section('retained_arrays',audit_original_arrays,result,parameters,outputs,original)
            z = problem_design(parameters,outputs,'phase_joint','fit')
            audit.section('newton',base.audit_newton,trace[NEW_ARM],z,outputs['fit_y'],parameters['head0'],
                          parameters['head_'+NEW_ARM],spec['frozen_ce'])
            audit.close('trace/final_head_retained',parameters['head_refit_last_retained'],parameters['head_'+NEW_ARM])
            audit.require('trace/optimizer_status',result['optimizer_status']==trace[NEW_ARM]['status'])
            metrics = audit.section('metrics',audit_metrics,result,parameters,outputs)
            if metrics is not None:
                response['recomputed_metrics'] = metrics['metrics']
                response['optimization_comparison'] = metrics
            audit.require('work/no_neural_update', {key:result['work'][key] for key in
                ('neural_forward','neural_reverse','body_parameter_updates')} ==
                dict(neural_forward=0,neural_reverse=0,body_parameter_updates=0))
            audit.require('work/solver_counts',result['work']['readout_counts']==trace[NEW_ARM]['counts'])
            audit.section('durations',audit_durations,result,trace)
        else:
            audit.require('failure/status_retained',result['status'] in ('failed','budget_exhausted'))
            audit.require('failure/reason_present',isinstance(result.get('error'),dict))
            partial = trace.get(NEW_ARM,{})
            accepted = [row for row in partial.get('trials',[]) if row.get('accepted')]
            states = partial.get('states',[])
            if accepted or states:
                expected = np.asarray((accepted[-1] if accepted else states[-1])['weights'])
                audit.close('failure/latest_accepted_head',parameters['head_refit_last_retained'],expected)
            response['partial_optimizer_status'] = partial.get('status')
    except Exception as exc:
        audit.errors.append(dict(check='archive_or_schema',exception=type(exc).__name__,detail=str(exc)))
    response['audit'] = audit.report()
    response['eligible_for_complete_aggregate'] = (response['status']=='completed' and response['audit']['passed']
                                                   and 'recomputed_metrics' in response)
    return response


def run(results, protocol_sha, commit):
    wall, cpu = time.perf_counter(),time.process_time()
    spec, sources = inspect_context(protocol_sha,commit)
    reports = [audit_seed(results/spec['request']['artifact_template'].format(seed=seed),
                         seed,spec,sources,protocol_sha,commit) for seed in common.SEEDS]
    aggregate = base.aggregate(reports,ARMS)
    _, after = inspect_context(protocol_sha,commit)
    states = [row.get('result',{}).get('optimizer_status') for row in reports]
    status_counts = {status:sum(row['status']==status for row in reports) for status in sorted({row['status'] for row in reports})}
    return dict(schema='hepta.hcsn.fixed-H.phase-head-refit-independent-audit.v1',
        complete=aggregate['complete_five_seed_aggregate'] and sources==after,
        all_five_stationary=aggregate['complete_five_seed_aggregate'] and states==['stationary']*5,
        protocol_sha256=protocol_sha,frozen_commit=commit,source_sha256=sources,sources_unchanged=sources==after,
        audit_source_sha256=common.sha(Path(__file__).read_bytes()),original_archive_helper_sha256=HELPER_SHA,
        independent_algebra_helper_sha256=common.BASE_AUDITOR_SHA,
        planned_seeds=list(common.SEEDS),status_counts=status_counts,seeds=reports,aggregate=aggregate,
        original_experiment=spec['source_experiment'],development_exposed=True,
        work=dict(neural_forward=0,neural_reverse=0,optimizer_calls=0,refits=0),
        scope=['Verifies exact four-member artifacts, source/protocol/data identities and unchanged retained original arrays.',
               'Independently reconstructs all logits/metrics and every Newton gradient, Hessian solve, Armijo decision and stationarity.',
               'The feasible saved-head comparison uses the lambda=1 strong-convexity gradient bound and explicit numerical slack.',
               'A completed bounded solver endpoint is distinguished from a stationary solver endpoint.',
               'No physical replay, optimization, seed selection or new development data is performed.',
               'All incremental timings exclude the already-paid body training cost; recorded clocks alone do not attest execution order.'],
        timing=dict(wall_seconds=time.perf_counter()-wall,cpu_seconds=time.process_time()-cpu))


def self_check():
    audit = base.Audit()
    z = np.zeros((20,7)); z[:,-1] = 1.
    labels, prior = np.tile(np.arange(10),2),np.zeros((7,10))
    values, probability, gradient = base.ce_values(z,labels,prior,prior)
    audit.close('selfcheck/CE',values['mean_ce'],math.log(10.))
    audit.require('selfcheck/correct',values['correct']==2)
    audit.close('selfcheck/gradient',gradient,np.zeros_like(gradient),atol=1e-13,rtol=0)
    norm = float(np.max(np.abs(gradient)))
    trace = dict(status='stationary',threshold=1e-10*(1+norm),trials=[],solves=[],
        states=[dict(iteration=0,weights=prior.tolist(),gradient=gradient.tolist(),gradient_inf=norm,**values)],
        counts=dict(objective=1,gradient=1,hessian=0,spd_solve=0,lstsq=0),
        timing=dict(wall_seconds=0.,cpu_seconds=0.))
    settings = dict(max_iterations=30,stationarity_relative=1e-10,armijo_c=1e-4,shrink=.5,max_backtracks=20)
    audit.section('stationary_trace',base.audit_newton,trace,z,labels,prior,prior,settings)
    perturbed = prior.copy(); perturbed[-1,0] = .7
    changed,_,g = base.ce_values(z,labels,perturbed,prior)
    audit.require('selfcheck/strong_convex_gap', changed['objective']-values['objective'] <= float(np.sum(g*g))/2+1e-12)
    return dict(schema='hepta.hcsn.fixed-H.phase-head-refit-auditor-self-check.v1',
        source_sha256=common.sha(Path(__file__).read_bytes()),audit=audit.report(),
        work=dict(real_data_reads=0,original_artifact_reads=0,optimizer_calls=0,neural_forward=0,neural_reverse=0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,default=HERE/'results')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--protocol-sha256')
    parser.add_argument('--frozen-commit')
    parser.add_argument('--self-check',action='store_true')
    args = parser.parse_args()
    if args.self_check:
        report = self_check()
        output = args.output or HERE/'AUDITOR_SELF_CHECK.json'
        passed = report['audit']['passed']
    else:
        if not args.protocol_sha256 or not args.frozen_commit or not args.output:
            parser.error('audit requires --protocol-sha256, --frozen-commit and --output')
        report = run(args.results,args.protocol_sha256,args.frozen_commit)
        output,passed = args.output,report['complete']
    with output.open('x') as target:
        json.dump(report,target,indent=2,sort_keys=True,allow_nan=False)
        target.write('\n')
    print(json.dumps(dict(passed=passed,path=str(output),sha256=common.sha(output.read_bytes()))))
    if not passed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()

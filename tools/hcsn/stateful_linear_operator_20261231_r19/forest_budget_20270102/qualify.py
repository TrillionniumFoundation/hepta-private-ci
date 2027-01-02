"""Frozen independent numerical qualification; preserve failures and source IDs."""

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
CORE = HERE.parent
sys.path.insert(0,str(CORE))
import forest_budget_feedback as forest
import fixed_budget_feedback as old
import independent_reference as reference
import mpmath
import scipy

SOURCE_PATHS = [CORE/name for name in ('budget_messages.py','forest_budget_feedback.py',
    'count_potential.py','entropy_control.py','fixed_budget_feedback.py','transient_reference.py')]
SOURCE_PATHS += [HERE/name for name in ('independent_reference.py','qualify.py','PROTOCOL.json')]
SCALARS = ('h','log_h','unpenalized_log_h','conditional_risk','conditional_feasible',
           'penalized_value','original_policy_value','constraint_extra_cost','h_horizon_over_h','V_horizon','risk_horizon')


def identity():
    return {str(path.relative_to(CORE)):hashlib.sha256(path.read_bytes()).hexdigest() for path in SOURCE_PATHS}


def dump(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n')


def qualify(output):
    output.mkdir(parents=True,exist_ok=False)
    protocol = json.loads((HERE/'PROTOCOL.json').read_text())
    frozen = json.loads((HERE/'SOURCE_FREEZE.json').read_text())
    observed = identity()
    if frozen['sha256'] != observed:
        raise ValueError('source/protocol identity differs from pre-run freeze')
    dump(output/'SOURCE_BEFORE.json',observed)
    limits = protocol['limits']
    checks,small,large,guards,root_fits,benchmarks,boundaries = [],[],[],[],[],[],[]
    counts = dict(candidate_evaluations=0,old_enumerator_evaluations=0,independent_enumerations=0,
                  independent_uncapped_transfers=0,assertions=0,training_updates=0,task_episodes=0)
    def check(name,actual,expected,tolerance=None,relative=False):
        if type(expected) in (str,bool) or expected is None:
            error = 0. if actual==expected else 1.
            allowed = 0.
        else:
            denominator = abs(expected) if relative else 1+abs(expected)
            if denominator==0:
                error = 0. if actual==0 else math.inf
            else:
                error = abs(actual-expected)/denominator
            allowed = limits['scaled_tolerance'] if tolerance is None else tolerance
        record = dict(name=name,actual=actual,expected=expected,
                      error=error if math.isfinite(error) else 'nonfinite',tolerance=allowed,passed=error<=allowed)
        checks.append(record);counts['assertions']+=1
        if not record['passed']:
            raise AssertionError(f'{name}: actual={actual}, expected={expected}, error={error}, tolerance={allowed}')
    def compare(prefix,actual,expected):
        for key in SCALARS:
            if key in expected:check(prefix+'.'+key,actual[key],expected[key])
        for i,(a,b) in enumerate(zip(actual['cells'],expected['cells'])):
            for key in b:check(f'{prefix}.cell{i}.{key}',a[key],b[key])
        for i,(a,b) in enumerate(zip(actual['controlled_count_marginals'],expected['controlled_count_marginals'])):
            check(f'{prefix}.marginal{i}.length',len(a),len(b),0)
            for k,(x,y) in enumerate(zip(a,b)):check(f'{prefix}.marginal{i}.{k}',x,y)
        for key in ('linear_residual_ratio','hjb_residual','risk_martingale_residual'):
            check(prefix+'.'+key,actual[key]/actual['temperature'] if key=='hjb_residual' else actual[key],0.)
        for key in ('conditional_risk','conditional_feasible'):
            if 0<expected[key]<1e-6:
                check(prefix+'.rare.'+key,actual[key],expected[key],limits['rare_tail_relative_tolerance'],True)
        check(prefix+'.no_joint_materialization',actual['counters']['joint_rows_materialized'],0,0)
    def evaluate(p,s,d,**kwargs):
        counts['candidate_evaluations']+=1
        return forest.evaluate_forest_feedback(p,s,d,**kwargs)
    status,error = 'running',None
    started = datetime.now(timezone.utc).isoformat()
    start_wall,start_cpu = time.perf_counter(),time.process_time()
    try:
        by_id={case['id']:case for case in protocol['small_cases']}
        for case in protocol['small_cases']:
            a=evaluate(case['problem'],case['state'],case['dual'])
            counts['independent_enumerations']+=1
            b=reference.enumerate_reference(case['problem'],case['state'],case['dual'])
            compare(case['id'],a,b)
            legacy=old.evaluate_fixed_feedback(case['problem'],case['state'],case['dual'])
            counts['old_enumerator_evaluations']+=1
            for key in SCALARS:
                if key in legacy:check(case['id']+'.compatibility.'+key,a[key],legacy[key])
            if case['tiny_relative']:
                check(case['id']+'.tiny_original_value',a['original_policy_value'],b['original_policy_value'],
                      limits['tiny_value_relative_tolerance'],True)
                if b['constraint_extra_cost']!=0:
                    check(case['id']+'.tiny_incremental_cost',a['constraint_extra_cost'],b['constraint_extra_cost'],
                          limits['tiny_value_relative_tolerance'],True)
                for i,(x,y) in enumerate(zip(a['cells'],b['cells'])):
                    if y['u_star']!=0:
                        check(f"{case['id']}.tiny_control.{i}",x['u_star'],y['u_star'],limits['tiny_value_relative_tolerance'],True)
            small.append(dict(id=case['id'],candidate=a,independent_reference=b,
                              old_original_value=legacy['original_policy_value'],
                              old_entropy_objective=legacy['original_objective_via_entropy']))
        for case in protocol['large_cases']:
            before=time.perf_counter()
            fit=forest.solve_initial_forest_budget(case['problem'],case['violation_limit'])
            counts['candidate_evaluations']+=1+int(fit['binding'])
            candidate_seconds=time.perf_counter()-before
            before=time.perf_counter()
            b=reference.path_reference(case['problem'],fit['dual'])
            counts['independent_uncapped_transfers']+=1
            reference_seconds=time.perf_counter()-before
            a=fit['result']
            for key in SCALARS:
                if key in b:check(case['id']+'.'+key,a[key],b[key])
            for i,row in b['selected_cells'].items():
                for key in ('u_star','risk_x','log_h_x'):
                    check(f'{case["id"]}.selected_cell{i}.{key}',a['cells'][i][key],row[key])
            check(case['id']+'.root_risk',a['conditional_risk'],case['violation_limit'],limits['root_risk_tolerance'])
            check(case['id']+'.no_joint_materialization',a['counters']['joint_rows_materialized'],0,0)
            for key in ('linear_residual_ratio','hjb_residual','risk_martingale_residual'):
                check(case['id']+'.'+key,a[key],0.)
            large.append(dict(id=case['id'],dual=fit['dual'],candidate=a,independent_reference=b,
                              root_fit_seconds=candidate_seconds,reference_seconds=reference_seconds))
        for case in protocol['guards']:
            try:
                evaluate(case['problem'],case['state'],case['dual'],**case['kwargs'])
            except (ValueError,ArithmeticError) as exc:
                guards.append(dict(id=case['id'],exception=type(exc).__name__,message=str(exc)))
                check(case['id']+'.rejected',True,True)
            else:
                check(case['id']+'.rejected',False,True)
        for case in protocol['root_fits']:
            p=by_id[case['case_id']]['problem']
            a=forest.solve_initial_forest_budget(p,case['epsilon'])
            b=old.solve_initial_budget(p,case['epsilon'])
            counts['candidate_evaluations']+=1+int(a['binding'])
            counts['old_enumerator_evaluations']+=1+int(b['binding'])
            for key in ('dual','binding'):check(case['case_id']+'.rootfit.'+key,a[key],b[key])
            for key in ('original_policy_value','conditional_risk'):
                check(case['case_id']+'.rootfit.'+key,a['result'][key],b['result'][key])
            root_fits.append(dict(case=case,dual=a['dual'],binding=a['binding'],risk=a['result']['conditional_risk']))
        boundary=protocol['boundary'];p=copy.deepcopy(by_id[boundary['base_case_id']]['problem'])
        d=boundary['dual'];before=forest.initial_forest_state(p);before['elapsed']=.25
        for c in before['cells']:c['coordinate']=.5
        before['cells'][0]['coordinate']=boundary['hit_approach']
        after=copy.deepcopy(before);after['cells'][0].update(kind='refractory',coordinate=0.,added_count=1)
        a,b=evaluate(p,before,d),evaluate(p,after,d)
        jump=p['hit_costs'][0]+sum(fee*p['cells'][j]['count'] for i,j,fee in p['pair_costs'] if i==0)
        check('hit_boundary.value',a['penalized_value'],b['penalized_value']+jump,limits['boundary_tolerance'])
        check('hit_boundary.risk',a['conditional_risk'],b['conditional_risk'],limits['boundary_tolerance'])
        boundaries.append(dict(kind='hit',before=a['penalized_value'],after=b['penalized_value'],jump=jump,
                               before_risk=a['conditional_risk'],after_risk=b['conditional_risk']))
        before=copy.deepcopy(after);before['elapsed']=.75;before['cells'][0]['coordinate']=.5-boundary['release_approach']
        after=copy.deepcopy(before);after['cells'][0].update(kind='active',coordinate=.4)
        a,b=evaluate(p,before,d),evaluate(p,after,d)
        check('release_boundary.value',a['penalized_value'],b['penalized_value'],limits['boundary_tolerance'])
        check('release_boundary.risk',a['conditional_risk'],b['conditional_risk'],limits['boundary_tolerance'])
        boundaries.append(dict(kind='release',before=a['penalized_value'],after=b['penalized_value'],
                               before_risk=a['conditional_risk'],after_risk=b['conditional_risk']))
        p['resource_budget']=0
        a,b=evaluate(p,after,d),evaluate(p,after,0.)
        check('certain.original',a['original_policy_value'],b['original_policy_value'])
        check('certain.penalty',a['penalized_value']-b['penalized_value'],d)
        check('certain.risk',a['conditional_risk'],1.,0)
        for i,(x,y) in enumerate(zip(a['cells'],b['cells'])):check(f'certain.control{i}',x['u_star'],y['u_star'])
        case=by_id[protocol['benchmark']['case_id']]
        for repetition in range(protocol['benchmark']['paired_repeats']):
            timing={}
            names=['candidate','old_enumerator'] if repetition%2==0 else ['old_enumerator','candidate']
            for name in names:
                start=time.perf_counter()
                if name=='candidate':evaluate(case['problem'],case['state'],case['dual'])
                else:
                    old.evaluate_fixed_feedback(case['problem'],case['state'],case['dual'])
                    counts['old_enumerator_evaluations']+=1
                timing[name]=time.perf_counter()-start
            benchmarks.append(dict(repetition=repetition,order=names,seconds=timing))
        check('source_identity_after',identity()==observed,True)
        status='passed'
    except Exception as exc:
        status,error='failed',dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    finally:
        summary=dict(schema=protocol['schema'],status=status,started_utc=started,
          finished_utc=datetime.now(timezone.utc).isoformat(),wall_seconds=time.perf_counter()-start_wall,
          cpu_seconds=time.process_time()-start_cpu,counts=counts,error=error,source_sha256=observed,
          environment=dict(python=sys.version,platform=platform.platform(),scipy=scipy.__version__,mpmath=mpmath.__version__),
          completed=dict(small=len(small),large=len(large),guards=len(guards),root_fits=len(root_fits),benchmarks=len(benchmarks)),
          maximum_scaled_error=max((r['error'] for r in checks if isinstance(r['error'],(int,float)) and r['tolerance']==limits['scaled_tolerance']),default=0),
          benchmark_medians={name:statistics.median(r['seconds'][name] for r in benchmarks) for name in ('candidate','old_enumerator')} if benchmarks else {})
        for name,value in [('SUMMARY',summary),('CHECKS',checks),('SMALL_CASES',small),('LARGE_CASES',large),
                           ('GUARDS',guards),('ROOT_FITS',root_fits),('BOUNDARIES',boundaries),('BENCHMARK',benchmarks)]:
            dump(output/(name+'.json'),value)
        dump(output/'SOURCE_AFTER.json',identity())
        print(json.dumps(summary,ensure_ascii=False,allow_nan=False),flush=True)
    if status!='passed':raise SystemExit(1)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--freeze',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if args.freeze:
        target=HERE/'SOURCE_FREEZE.json'
        if target.exists():raise SystemExit('refusing to overwrite a source freeze')
        dump(target,dict(schema='source_identity_v1',sha256=identity()))
        print('SOURCE_FREEZE.json written')
    elif args.output:qualify(args.output.resolve())
    else:parser.error('--output or --freeze is required')

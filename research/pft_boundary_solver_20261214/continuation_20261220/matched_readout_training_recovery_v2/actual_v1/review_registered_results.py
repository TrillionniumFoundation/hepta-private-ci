"""Independent emitted-result audit. No model, optimizer, worker or timing rerun."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import sys
import time

for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name] = '1'
import numpy as np


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def adigest(value):
    value = np.ascontiguousarray(value)
    data = str(value.dtype).encode('ascii')+repr(tuple(value.shape)).encode('ascii')+value.tobytes(order='C')
    return hashlib.sha256(data).hexdigest()


def inner_product(a,b):
    return math.fsum(float(x)*float(y) for x,y in zip(a,b))


def product(a,b):
    return np.array([[inner_product(row,col) for col in b.T] for row in a],dtype=np.float64)


def squared(a):
    return math.fsum(float(x)*float(x) for x in np.asarray(a).ravel())


def metrics(H,P,R,U):
    residual = product(H,U)-R
    protection = product(P,U)
    return {'boundary_max_abs':float(np.max(np.abs(residual))),
        'boundary_relative_frobenius':math.sqrt(squared(residual))/max(1.0,math.sqrt(squared(R))),
        'protection_max_abs':float(np.max(np.abs(protection))),
        'objective':squared(residual)/2,'energy':squared(U)/2,
        'increment_frobenius':math.sqrt(squared(U))}


def review(results, inputs, protocol_path):
    began = time.perf_counter()
    checks = []
    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)
    def load(path):
        return json.loads(Path(path).read_text())
    def close(a,b):
        return math.isclose(a,b,rel_tol=1e-11,abs_tol=1e-11)
    protocol = load(protocol_path)
    check('original_scientific_protocol_unchanged',digest(protocol_path)=='8b21ca2fa35b52f786afc310e4b42df0ddd1765dee3d87adf58a80284728fb7c')
    index = load(results/'STUDY_BUNDLE_INDEX.json')
    check('all_138_originals_present',len(index['files'])==138)
    for row in index['files']:
        path = (results/row['path']).resolve()
        check('raw_file_'+row['path'],path.is_relative_to(results.resolve()) and path.stat().st_size==row['bytes'] and digest(path)==row['sha256'])
    wrapper = load(results/'study_v1_RECOVERY_EXECUTION.json')
    study_path = results/'study_v1/STUDY_RESULTS.json'
    study = load(study_path)
    check('wrapper_binds_terminal_study',digest(study_path)==wrapper['study_sha256'])
    check('wrapper_complete_without_retry',wrapper['complete'] is True and wrapper['scientific_success'] is True and wrapper['returncode']==0 and wrapper['timed_out'] is False and wrapper['automatic_retries']==0 and wrapper['integrity_errors']==[])
    check('whole_study_complete_27_no_unrun',study['complete'] is True and len(study['records'])==27 and study['planned_workers']==27 and study['unrun_plan_entries']==[] and study['integrity_errors']==[])
    check('original_attempt_not_relabelled',wrapper['original_attempt_resumed'] is False and wrapper['original_attempt_terminal_status']=='unavailable_after_executor_key_change')
    check('zero_model_calls',study['actual_model_calls']==wrapper['actual_model_calls']==0)
    manifest = load(inputs/'REGISTERED_INPUTS.json')
    check('manifest_identity',digest(inputs/'REGISTERED_INPUTS.json')=='8c6a911cfb310ec154500e4664efc87b297d68d58f0efaaf89509df0cef56e14'==study['input_manifest_sha256'])
    case_arrays = {}; references = {}; reference_metrics = {}; stationarity = {}
    for case in ('case_01','case_02','case_03'):
        spec=manifest['cases'][case];path=inputs/spec['archive']
        check('input_archive_'+case,digest(path)==spec['archive_sha256']==wrapper['prepared_archive_sha256'][case])
        with np.load(path,allow_pickle=False) as z:
            arrays={name:np.array(z[name],copy=True) for name in ('H','P','R','targets','writable')}
        check('five_array_identity_'+case,all(adigest(a)==spec['arrays_sha256'][n] for n,a in arrays.items()))
        case_arrays[case]=arrays
        with np.load(results/'study_v1'/(case+'_svd_r0')/'CANDIDATE.npz',allow_pickle=False) as z:
            U=np.array(z['update'],copy=True)
        references[case]=U
        H,P,R=(arrays[n] for n in ('H','P','R'))
        reference_metrics[case]=metrics(H,P,R,U)
        # Independent original-coordinate stationarity check. This reconstructs
        # multipliers of the emitted SVD reference; it does not solve/rerun any arm.
        C=np.concatenate((P,H),axis=0)
        multiplier,_,rank,_=np.linalg.lstsq(C.T,U,rcond=1e-12)
        residual=float(np.max(np.abs(product(C.T,multiplier)-U)))
        stationarity[case]={'stacked_original_constraint_rank':int(rank),
            'expected_full_row_rank':int(C.shape[0]),'original_space_stationarity_max_abs':residual}
        check('reference_original_space_rank_and_stationarity_'+case,rank==C.shape[0] and residual<1e-10)
    expected=[(case,arm,rep) for case in ('case_01','case_02','case_03')
        for rep,order in enumerate(protocol['execution_plan']['order_by_repetition']) for arm in order]
    observed=[(r['case_id'],r['arm'],r['repetition']) for r in study['records']]
    check('exact_27_order_no_duplicates',observed==expected and len(set(observed))==27)
    plan=load(results/'study_v1/RUN_PLAN.json')
    check('plan_published_before_array_read',plan['plan']==[{'case_id':c,'repetition':r,'arm':a} for c,a,r in expected] and plan['actual_array_reads_before_plan_commit']==0 and plan['worker_wall_limit_seconds']==120)
    gates=protocol['common_quality_gates']; records=[];cache_ids={}; all_by_key={}
    phases=['backend_initialization','common_P_nullspace_setup','target_SVD_used_by_optimizer','optimizer_and_reconstruction','target_SVD_only_for_comparison_validation','common_numerical_validation']
    for row in study['records']:
        case,arm,rep=row['case_id'],row['arm'],row['repetition'];label=f'{case}_{arm}_r{rep}'
        wpath=results/'study_v1'/label/'RESULTS.json';w=load(wpath);a=w['result'];quality=a['quality'];alg=a['algorithm'];cost=a['costs']
        check('receipt_and_worker_identity_'+label,load(results/'study_v1'/(label+'.receipt.json'))==row and w==row['worker_result'] and digest(wpath)==row['worker_result_sha256'])
        check('worker_registered_completed_'+label,row['returncode']==0 and row['worker_complete'] is True and row['scientific_success'] is True and row['failure'] is None and w['complete'] is True and w['integrity_errors']==[] and w['failure'] is None and w['actual_model_calls']==0 and w['input_arrays_read']==5 and w['source_commit']==study['source_commit'] and w['source_freeze_sha256']==study['source_freeze_sha256'] and w['input_manifest_sha256']==study['input_manifest_sha256'])
        cpath=results/'study_v1'/label/'CANDIDATE.npz'
        check('candidate_archive_hash_'+label,digest(cpath)==w['candidate_sha256'])
        arrays=case_arrays[case];H,P,R=(arrays[n] for n in ('H','P','R'))
        with np.load(cpath,allow_pickle=False) as z:
            U=np.array(z['update'],copy=True);writable=np.array(z['writable'],copy=True)
        check('candidate_array_and_shape_'+label,U.dtype==np.float64 and U.shape==(128,R.shape[1]) and np.isfinite(U).all() and np.array_equal(writable,arrays['writable']) and adigest(U)==quality['metrics']['increment_sha256'])
        m=metrics(H,P,R,U);ref=reference_metrics[case];delta=math.sqrt(squared(U-references[case]))/max(1.0,ref['increment_frobenius']);ediff=abs(m['energy']-ref['energy'])/max(1.0,ref['energy']);gap=m['objective']-ref['objective']
        criteria={'boundary_max_abs_pass':m['boundary_max_abs']<=gates['boundary_max_abs'],
            'boundary_relative_frobenius_pass':m['boundary_relative_frobenius']<=gates['boundary_relative_frobenius'],
            'original_protection_pass':m['protection_max_abs']<=gates['protection_max_abs'],
            'reference_boundary_max_abs_pass':ref['boundary_max_abs']<=gates['boundary_max_abs'],
            'reference_boundary_relative_frobenius_pass':ref['boundary_relative_frobenius']<=gates['boundary_relative_frobenius'],
            'reference_original_protection_pass':ref['protection_max_abs']<=gates['protection_max_abs'],
            'update_relative_difference_pass':delta<=gates['update_relative_difference_from_svd'],
            'energy_relative_difference_pass':ediff<=gates['energy_relative_difference_from_svd'],
            'objective_gap_pass':gap<=gates['objective_gap_relative_to_max_one_initial_objective']*max(1.0,squared(R)/2)}
        check('all_nine_quality_gates_recomputed_'+label,all(criteria.values()) and criteria==quality['criteria'] and quality['same_boundary_and_minimum_norm_quality'] is True)
        check('reported_metrics_agree_with_fsum_'+label,all(close(m[n],quality['metrics'][n]) for n in m) and close(delta,quality['update_relative_difference']) and close(ediff,quality['energy_relative_difference']))
        check('rank_and_algorithm_gates_'+label,a['protection_rank']==16 and a['target_rank']==len(H) and quality['numerical_rank_eligible'] is True and alg['initial_increment_is_zero'] is True and alg['failure'] is None and alg['candidate_available'] is True)
        identity=(a['input_sha256'],a['prepared_sha256'],a['cache_sha256'])
        if case not in cache_ids:cache_ids[case]=identity
        check('same_case_input_and_factors_'+label,identity==cache_ids[case])
        check('all_costs_finite_nonnegative_'+label,all(isinstance(cost[n][clock],(float,int)) and math.isfinite(cost[n][clock]) and cost[n][clock]>=0 for n in phases+['conditional_solve','array_computation_including_comparison_validation'] for clock in ('wall_seconds','cpu_seconds')))
        for clock in ('wall_seconds','cpu_seconds'):
            check('cost_accounting_'+clock+'_'+label,close(cost['conditional_solve'][clock],sum(cost[n][clock] for n in phases[1:4])) and close(cost['array_computation_including_comparison_validation'][clock],sum(cost[n][clock] for n in phases)))
        if arm!='lbfgs_native':
            check('shared_target_SVD_paid_'+label,cost['target_SVD_used_by_optimizer']['wall_seconds']>0 and cost['target_SVD_only_for_comparison_validation']['wall_seconds']==0)
        else:
            check('native_reference_SVD_separate_'+label,cost['target_SVD_used_by_optimizer']['wall_seconds']==0 and cost['target_SVD_only_for_comparison_validation']['wall_seconds']>0)
        trace=alg['trace'];count=alg['closure_calls'];warm=a['backend']['backend_warmup_closure_calls']
        check('all_calls_accounted_'+label,len(trace)==count and alg['backward_calls']==alg['backward_calls_completed']==count and alg['closure_invocations']==count+alg['closure_budget_refusals'] and a['all_closure_calls_including_backend_warmup']==count+warm and a['all_backward_calls_including_backend_warmup']==count+warm and count<=5000 and alg['optimizer_iterations']<=1000)
        if arm=='svd':
            check('svd_no_autograd_'+label,count==warm==0)
        else:
            check('fixed_torch_and_backend_warmup_'+label,warm==2 and a['backend']['backend_warmup_backward_calls']==2 and a['backend']['torch_version']=='2.10.0+cpu' and a['backend']['lbfgs_source_sha256']=='dcc45934c2407d4b186db383ba8d329961fb8237c30cb1ec56ffff6d96c24651' and a['backend']['torch_threads']==a['backend']['torch_interop_threads']==1 and a['backend']['backend_warmup_has_no_actual_case_inputs'] is True)
            check('first_real_closure_is_zero_initialization_'+label,close(trace[0]['loss'],squared(R)/2) and [t['closure'] for t in trace]==list(range(1,count+1)))
        check('timing_scope_and_no_pipeline_claim_'+label,a['full_pipeline_cost_complete'] is False and a['full_pipeline_speedup'] is None and row['fresh_worker_wall_seconds']>=w['worker_elapsed_after_source_preflight']['wall_seconds']>=cost['array_computation_including_comparison_validation']['wall_seconds'] and a['numpy_version']=='2.3.5' and set(a['environment_threads'].values())=={'1'})
        check('empty_stderr_'+label,(results/'study_v1'/(label+'.stderr.log')).stat().st_size==0)
        detail={'case_id':case,'arm':arm,'repetition':rep,'independent_metrics':m,'update_relative_difference':delta,'energy_relative_difference':ediff,'all_nine_gates_passed':True,'closure_calls':count,'backward_calls':alg['backward_calls'],'warmup_backward_calls':warm,'optimizer_iterations':alg['optimizer_iterations'],'gradient_tolerance_reached':alg.get('gradient_tolerance_reached_numpy'),'termination':alg.get('termination'),'costs':cost,'fresh_worker_wall_seconds':row['fresh_worker_wall_seconds'],'fresh_worker_cpu_seconds':row['fresh_worker_cpu_seconds']}
        records.append(detail);all_by_key[(case,arm,rep)]=detail
    comparisons=[]
    for case in ('case_01','case_02','case_03'):
        for other in ('lbfgs_shared_svd','lbfgs_native'):
            row=next(x for x in study['summary']['comparisons'] if x['case_id']==case and x['comparator']==other)
            entry={'case_id':case,'comparator':other,'primary':other=='lbfgs_shared_svd','all_three_repetitions_matched':True}
            for clock,key in [('wall_seconds','conditional_wall_ratio'),('cpu_seconds','conditional_cpu_ratio')]:
                med={arm:statistics.median(all_by_key[(case,arm,i)]['costs']['conditional_solve'][clock] for i in range(3)) for arm in ('svd',other)}
                ratio=med[other]/med['svd'];entry[key]=ratio;entry['median_'+clock]=med
                check('independent_summary_'+case+'_'+other+'_'+clock,row['all_three_repetitions_matched'] is True and close(row[key],ratio) and row['median_'+clock]==med and row['full_pipeline_speedup'] is None)
            comparisons.append(entry)
    check('fresh_cpu_sum',close(math.fsum(x['fresh_worker_cpu_seconds'] for x in records),study['launcher_elapsed_after_initial_preflight']['fresh_worker_cpu_seconds_sum']))
    check('primary_summary_qualified',study['summary']['entire_registered_execution_complete'] is True and study['summary']['all_primary_pairs_matched'] is True and study['summary']['rejected_successful_worker_records']==[] and study['summary']['full_pipeline_speedup'] is None)
    return {'schema':'pft.matched-readout-independent-emitted-result-review.v2','passed':True,'check_count':len(checks),'checks':checks,'original_artifacts_verified':138,'registered_workers_verified':27,'original_space_reference_checks':stationarity,'independent_quality_records':records,'comparisons':comparisons,'source_commit':study['source_commit'],'source_freeze_sha256':study['source_freeze_sha256'],'input_manifest_sha256':study['input_manifest_sha256'],'study_sha256':digest(study_path),'wrapper_sha256':digest(results/'study_v1_RECOVERY_EXECUTION.json'),'review_wall_seconds':time.perf_counter()-began,'review_numpy_version':np.__version__,'models_loaded':0,'optimizers_run':0,'scientific_workers_reexecuted':0,'offline_reference_multiplier_checks':3,'scope':'Independent raw-byte, stored-candidate, original-equation fsum, rank/stationarity, call-count and descriptive timing-summary audit. Timings are preserved measurements, not remeasured. Ordinary F64 diagnostics are not rigorous interval bounds.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,required=True)
    parser.add_argument('--inputs',type=Path,required=True)
    parser.add_argument('--protocol',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();report=review(args.results,args.inputs,args.protocol)
    args.output.write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print(json.dumps({'passed':report['passed'],'checks':report['check_count'],'workers':report['registered_workers_verified'],'review_wall_seconds':report['review_wall_seconds']}))


if __name__=='__main__':
    main()

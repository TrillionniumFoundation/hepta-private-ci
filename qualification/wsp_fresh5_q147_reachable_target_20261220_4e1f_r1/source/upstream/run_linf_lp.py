#!/usr/bin/env python3
"""One frozen LP; original exact/Actor/value gates remain authoritative."""
import argparse,datetime,importlib,json,os,resource,shutil,sys,time,traceback
from fractions import Fraction as F
from pathlib import Path
from event_io import need,read_json,write_json,Budget
from validation_support import identity,bind_inputs,numeric_profile,norm_report

def bind_solver_runtime(public,event):
    spec=read_json(public/'RUNTIME_BINDINGS.json')
    required={'scipy.optimize._linprog','scipy.optimize._linprog_highs','scipy.optimize._linprog_util','scipy.optimize._highspy._highs_wrapper','scipy.optimize._highspy._core'}
    need({r['module'] for r in spec['files']}==required,'Exact frozen solver implementation files')
    for row in spec['files']:
        mod=importlib.import_module(row['module']);expected={k:row[k] for k in ('bytes','sha256')}
        need(identity(Path(mod.__file__).resolve())==expected,'Installed solver differs: '+row['module'])
        snap=(event/row['snapshot_relative_to_event']).resolve();need(snap.is_relative_to(event.resolve()),'Snapshot containment')
        need(identity(snap)==expected,'Archived solver bytes differ: '+row['module'])
    core=importlib.import_module('scipy.optimize._highspy._core')
    need([core.HIGHS_VERSION_MAJOR,core.HIGHS_VERSION_MINOR,core.HIGHS_VERSION_PATCH]==spec['highs']==[1,8,0],'Actual frozen HiGHS version')
    return {'files':len(spec['files']),'bytes':sum(r['bytes'] for r in spec['files']),'installed_and_snapshot_identities_match':True,'highs':spec['highs'],'manifest_sha256':identity(public/'RUNTIME_BINDINGS.json')['sha256']}

def verify_preparation(receipt_path,archive_path,protocol_sha,freeze_sha):
    rec=read_json(receipt_path)
    need(rec['library']['status']=='succeeded','Actual preparation Library save required')
    need(rec['protocol_sha256']==protocol_sha and rec['source_freeze_sha256']==freeze_sha,'Saved preparation identities')
    need(identity(archive_path)==rec['archive'],'Saved preparation archive identity')
    return {'Library_preparation_saved_before_science':True,'archive_bytes':rec['archive']['bytes'],'archive_sha256':rec['archive']['sha256'],'receipt_source_freeze_matches':True}

def prepare_context(args,public,event,roots,protocol,result):
    result['initial_binding']=bind_inputs(public,roots,protocol,args.source_freeze_sha)
    need(shutil.disk_usage(event/'private').free>=128*1024*1024,'Evidence output needs128MiB free')
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[key]='1'
    need(0 in os.sched_getaffinity(0),'CPU0 permitted');os.sched_setaffinity(0,{0})
    import numpy as np
    import scipy
    import scipy.optimize
    import compiler as jc
    need(numeric_profile(np,scipy)==read_json(public/'NUMERIC_PROFILE_FROZEN.json'),'Original numerical profile identity')
    result['solver_runtime_binding']=bind_solver_runtime(public,event)
    chosen=args.screen_root/'private/UNIQUE_SELECTED_TARGET.private.json'
    need(identity(chosen)==protocol['selected_target_identity'],'Same unique selected target bytes')
    selected=read_json(chosen);p=jc.load_problem(args.r3_root/'precheck_recompiled')
    base=read_json(args.r3_root/'candidate/CANDIDATE_FROZEN_PRIVATE.json.gz')
    need(len(p['rows'])==19943 and len(p['centers'])==8202,'Original problem extent')
    return {'np':np,'scipy':scipy,'jc':jc,'problem':p,'base':base,'theta0':jc.head(base),'selected':selected,'r3_result':read_json(args.r3_root/'RESULT.json'),'r3_root':args.r3_root}

def initial_record(args,protocol,prep,cost):
    return {'schema':'hepta.q147-linf-lp.result.v1','status':'STARTED','accepted':False,
            'protocol_sha256':args.protocol_sha,'source_freeze_sha256':args.source_freeze_sha,
            'input_manifest_sha256':protocol['input_manifest_sha256'],'preparation':prep,'cost':cost,
            'fixed_Belief_is_R3_not_reference':True,'editable_parameters':147,'same_target_and_protected_path':True,
            'absolute_Q_variables':True,'no_warm_start_no_target_switch_no_retry':True,
            'reference_norm_cap_removed_original_parent_radius4_retained':True,
            'fresh_OOS_tested':False,'live_model_modified':False,'new_global_NDU_scalar_defined':False,
            'global_infeasibility_or_optimal_NDU_proof_claimed':False,
            'history':{'prior_recorded_scientific_wall_seconds':436.3099013179999,
                       'prior_SLSQP_calls_not_erased':1,'prior_Dykstra_calls_not_erased':2,
                       'prior_R3_Actor_calls_not_erased':13452,'prior_R3_DAG_passes_not_erased':66,
                       'shared_screen_run_again':False,'preparation_restart_had_solver_and_Actor_zero':True}}

def main():
    ap=argparse.ArgumentParser()
    for name in ('r3-root','diagnostic-root','screen-root','preparation-receipt','preparation-archive'):ap.add_argument('--'+name,type=Path,required=True)
    ap.add_argument('--protocol-sha',required=True);ap.add_argument('--source-freeze-sha',required=True);args=ap.parse_args()
    public=Path(__file__).resolve().parent;event=public.parent;private=event/'private'
    need(identity(public/'PROTOCOL.json')['sha256']==args.protocol_sha,'Frozen protocol identity');protocol=read_json(public/'PROTOCOL.json')
    prep=verify_preparation(args.preparation_receipt,args.preparation_archive,args.protocol_sha,args.source_freeze_sha)
    start=time.perf_counter();cpu=time.process_time()
    write_json(private/'RUN_STARTED.private.json',{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pid':os.getpid(),'protocol_sha256':args.protocol_sha,'source_freeze_sha256':args.source_freeze_sha,'preparation_verified':prep})
    roots={'r3':args.r3_root,'diagnostic':args.diagnostic_root,'screen':args.screen_root}
    cost={k:0 for k in ('HiGHS_LP_calls','new_parameter_candidates','independent_exact_checks','Actor_calls','fresh_value_passes','fresh_value_updates','network_backward_calls','SLSQP_calls','Dykstra_calls','training_steps','new_worlds','new_seeds','cloud_GPU_seconds')}
    result=initial_record(args,protocol,prep,cost);budget=Budget(360);result['active_stage']='preflight'
    try:
        budget.begin('preflight_and_bound_runtime',30)
        context=prepare_context(args,public,event,roots,protocol,result);budget.end()
        from event_flow import execute
        execute(context,public,private,budget,result,cost)
        result['active_stage']='post_execution_binding';budget.begin(result['active_stage'],10)
        result['final_binding']=bind_inputs(public,roots,protocol,args.source_freeze_sha)
        result['final_solver_runtime_binding']=bind_solver_runtime(public,event)
        need(numeric_profile(context['np'],context['scipy'])==read_json(public/'NUMERIC_PROFILE_FROZEN.json'),'Final runtime identity')
        result['input_source_runtime_unchanged']=True;budget.end()
    except BaseException as error:
        budget.close('failed_or_timed_out');result['accepted']=False;result['status']='LP_EVENT_ERROR_OR_STAGE_TIMEOUT_NO_ACCEPTANCE'
        result['failed_stage']=result['active_stage'];result['error']={'type':type(error).__name__,'message':str(error)}
        write_json(private/'FAILURE.private.json',{'stage':result['active_stage'],'error':result['error'],'traceback':traceback.format_exc(),'cost':cost})
        try:result['final_binding']=bind_inputs(public,roots,protocol,args.source_freeze_sha);result['input_source_unchanged']=True
        except BaseException as second:result['input_source_unchanged']=False;result['post_binding_error_type']=type(second).__name__
    finally:
        budget.close();wall=time.perf_counter()-start
        result['runtime']={'wall_seconds':wall,'cpu_seconds':time.process_time()-cpu,'max_rss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'stages':budget.rows,'total_scientific_wall_limit_seconds':360,'LP_internal_time_limit_seconds':60,'LP_iteration_limit':5000,'CPU_affinity':sorted(os.sched_getaffinity(0))}
        result['history']['prior_plus_this_scientific_wall_seconds']=436.3099013179999+wall
        runtime_prep=read_json(public/'RUNTIME_BINDINGS.json');result['preparation_costs']={k:v for k,v in runtime_prep.items() if 'seconds' in k}
        result['scope']='Same exposed Joint19633 design. New LP, same target/R3 Belief/path. Parent box is a conservative subset of original radius4. Original safe witnesses and guard unchanged. No fresh OOS/current Trader/frozen2288/global NDU optimality claim.'
        write_json(public/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'accepted':result['accepted'],'cost':cost,'wall_seconds':wall,'result_sha256':identity(public/'RESULT.json')['sha256']},sort_keys=True),flush=True)
    return 0 if result['accepted'] else 2

if __name__=='__main__':raise SystemExit(main())

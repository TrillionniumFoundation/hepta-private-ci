#!/usr/bin/env python3
"""Single prepared quantization-robust Q147 event; never run during preparation."""
import argparse,datetime,json,os,resource,signal,time,traceback
from decimal import Decimal
from pathlib import Path
from event_io import need,read_json,write_json,Budget,BudgetExpired
from validation_support import identity,bind_inputs,numeric_profile
import run_linf_lp as inherited

def bind_extra(public,event,protocol):
    manifest_path=public/'QUANTIZATION_INPUTS.json'
    need(identity(manifest_path)['sha256']==protocol['quantization_input_manifest_sha256'],'Frozen additional inputs manifest')
    manifest=read_json(manifest_path)
    need(len(manifest['files'])==protocol['additional_input_count'],'Frozen additional input count')
    seen=set();total=0
    for row in manifest['files']:
        rel=row['path'];need(rel not in seen,'No repeated additional input');seen.add(rel)
        path=(event/rel).resolve();need(path.is_relative_to(event.resolve()),'Additional input containment')
        need(identity(path)=={k:row[k] for k in ('bytes','sha256')},'Additional input bytes changed: '+rel)
        total+=row['bytes']
    return {'files':len(seen),'bytes':total,'all_verified':True}

def main():
    ap=argparse.ArgumentParser()
    for name in ('r3-root','diagnostic-root','screen-root','preparation-receipt','preparation-archive'):
        ap.add_argument('--'+name,type=Path,required=True)
    for name in ('protocol-sha','source-freeze-sha','execution-key'):ap.add_argument('--'+name,required=True)
    args=ap.parse_args()
    public=Path(__file__).resolve().parent;event=public.parent;private=event/'private'
    need(identity(public/'PROTOCOL.json')['sha256']==args.protocol_sha,'Frozen new quantization protocol')
    protocol=read_json(public/'PROTOCOL.json')
    need(args.execution_key==protocol['unique_execution_key'],'Unique prepared execution key')
    prep=inherited.verify_preparation(args.preparation_receipt,args.preparation_archive,args.protocol_sha,args.source_freeze_sha)
    start=time.perf_counter();cpu=time.process_time()
    write_json(private/'RUN_STARTED.private.json',{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
      'pid':os.getpid(),'protocol_sha256':args.protocol_sha,'source_freeze_sha256':args.source_freeze_sha,
      'execution_key':args.execution_key,'preparation_verified':prep,'new_quantization_robust_algorithm':True})
    cost={k:0 for k in ('HiGHS_LP_calls','SLSQP_calls','Dykstra_calls','new_parameter_candidates',
      'raw_LP_return_vectors','model_Q_word_roundings','model_Q_word_neighbour_checks','model_Q_word_exact_lifts',
      'independent_exact_checks','exact_checks_completed','exact_robust_continuous_comparison_checks',
      'Actor_calls','fresh_value_passes','fresh_value_updates','network_backward_calls','training_steps',
      'new_worlds','new_seeds','cloud_GPU_seconds')}
    roots={'r3':args.r3_root,'diagnostic':args.diagnostic_root,'screen':args.screen_root}
    result={'schema':'hepta.q147-quantization-robust-lp.result.v1','status':'STARTED','accepted':False,
      'cost':cost,'preparation':prep,'protocol_sha256':args.protocol_sha,'source_freeze_sha256':args.source_freeze_sha,
      'unique_execution_key':args.execution_key,'post_exposure_quantization_robust_construction':True,
      'same_target_and_16_path_comparisons':True,'fixed_Belief_is_R3_not_reference':True,
      'original_parent_radius4_retained_extra_reference_cap_not_reintroduced':True,
      'continuous_point_all_robust_slacks_exactly_verified':False,
      'prior_F64_validation_accepted_remains_true':True,'prior_F32_rounding_accepted_remains_false':True,
      'prior_LP_accepted_remains_false':True,
      'prior_recorded_scientific_wall_seconds_decimal':'799.511273658998109',
      'preceding_design_audit_wall_seconds_decimal':'0.47864991900132736',
      'preceding_design_audit_CPU_seconds':0.46800592100000005,
      'prior_SLSQP_Dykstra_LP_and_validation_costs_preserved':True,
      'no_warm_start_no_target_switch_no_solver_retry':True,
      'fresh_results_read':False,'admitted_to_current_fresh_four_arms':False,'native_F32_forward_claimed':False,
      'fresh_OOS_tested':False,'live_applied':False,'new_global_NDU_scalar_defined':False,
      'global_infeasibility_or_optimal_NDU_proof_claimed':False}
    budget=Budget(540);result['active_stage']='preflight'
    try:
        def cpu_expired(_sig,_frame):raise BudgetExpired('Quantization LP CPU soft479/hard480seconds')
        signal.signal(signal.SIGXCPU,cpu_expired);resource.setrlimit(resource.RLIMIT_CPU,(479,480))
        result['active_stage']='preflight_and_original_input_runtime_binding'
        budget.begin(result['active_stage'],30)
        context=inherited.prepare_context(args,public,event,roots,protocol,result)
        result['extra_inputs']=bind_extra(public,event,protocol)
        prior_f64=read_json(private/'inputs/PRIOR_F64_VALIDATION_RESULT.private.json')
        prior_f32=read_json(private/'inputs/PRIOR_F32_ROUNDING_RESULT.private.json')
        need(prior_f64['accepted'] is True and prior_f32['accepted'] is False,'Previous immutable outcomes retained')
        inherited_qualification=read_json(private/'inputs/INHERITED_RN_BOUNDARY_QUALIFICATION.private.json')
        need(inherited_qualification['passed'] and inherited_qualification['counts']['artificial_quantizer_calls']==18
          and inherited_qualification['counts']['model_Q_word_conversions']==0,'Inherited18 artificial RN cases')
        for name,digest in inherited_qualification['source'].items():
            need(identity(public/name)['sha256']==digest,'Qualified RN converter source unchanged')
        domain_qualification=read_json(private/'preparation/DOMAIN_BOUND_QUALIFICATION.private.json')
        need(domain_qualification['passed'] and domain_qualification['artificial_cases']==4
          and domain_qualification['model_data_reads']==0 and domain_qualification['optimizer_calls']==0,'Four artificial domain-bound checks')
        for name,digest in domain_qualification['source'].items():
            need(identity(public/name)['sha256']==digest,'Qualified domain helper source unchanged')
        result['preparation_arithmetic_cost']={
          'inherited_RN_qualification_rerun':False,'inherited_RN_qualification_original_counts':inherited_qualification['counts'],
          'new_artificial_domain_bound_calls':domain_qualification['artificial_cases'],
          'new_artificial_domain_wall_seconds':domain_qualification['wall_seconds'],
          'new_artificial_domain_CPU_seconds':domain_qualification['CPU_seconds']}
        budget.end()
        from quantization_event_flow import execute
        execute(context,public,private,budget,result,cost)
        result['active_stage']='post_execution_binding';budget.begin(result['active_stage'],10)
        result['final_binding']=bind_inputs(public,roots,protocol,args.source_freeze_sha)
        result['final_extra_inputs']=bind_extra(public,event,protocol)
        result['final_runtime_binding']=inherited.bind_solver_runtime(public,event)
        need(numeric_profile(context['np'],context['scipy'])==read_json(public/'NUMERIC_PROFILE_FROZEN.json'),'Original numerical runtime unchanged')
        result['input_source_runtime_unchanged']=True;budget.end()
    except BaseException as error:
        budget.close('failed_or_timed_out');result['accepted']=False
        result['status']='QUANTIZATION_ROBUST_LP_ERROR_OR_TIMEOUT_NO_ACCEPTANCE'
        result['failed_stage']=result['active_stage'];result['error']={'type':type(error).__name__,'message':str(error)}
        write_json(private/'FAILURE.private.json',{'stage':result['active_stage'],'error':result['error'],
          'traceback':traceback.format_exc(),'cost':cost})
    finally:
        budget.close();wall=time.perf_counter()-start
        result['runtime']={'wall_seconds':wall,'cpu_seconds':time.process_time()-cpu,
          'max_rss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'stages':budget.rows,
          'total_wall_limit_seconds':540,'total_process_CPU_hard_limit_seconds':480,'CPU_soft_guard_seconds':479,
          'LP_internal_time_limit_seconds':60,'LP_iteration_limit':5000,'exact_stage_wall_limit_seconds':240,
          'Actor_DAG_stage_wall_limit_seconds':120,'CPU_affinity':sorted(os.sched_getaffinity(0))}
        result['cumulative_recorded_scientific_wall_seconds_decimal']=str(
          Decimal(result['prior_recorded_scientific_wall_seconds_decimal'])+Decimal(str(wall)))
        result['cumulative_including_preceding_design_audit_wall_seconds_decimal']=str(
          Decimal(result['cumulative_recorded_scientific_wall_seconds_decimal'])+
          Decimal(result['preceding_design_audit_wall_seconds_decimal']))
        result['scope']='One post-exposure robust inner-approximation LP, same exposed33worlds/target/R3Belief/upstream. Domain-wide RN32 bounds and shrunken parent box are construction constraints. Only the single F32-representable lifted model is checked by original36364exact constraints and, conditionally, originalF64Actor/66lawDAG. No fresh-arm, nativeF32, global-infeasibility or optimal-NDU claim; previous outcomes remain unchanged.'
        write_json(public/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'accepted':result['accepted'],'cost':cost,
          'wall_seconds':wall,'result_sha256':identity(public/'RESULT.json')['sha256']},sort_keys=True),flush=True)
    return 0 if result['accepted'] else 2

if __name__=='__main__':raise SystemExit(main())

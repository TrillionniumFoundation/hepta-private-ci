#!/usr/bin/env python3
"""One fixed F32-weight rounding ablation; retain the original F64 Actor/gates."""
import argparse,copy,datetime,json,os,resource,signal,time,traceback
from pathlib import Path
from event_io import need,read_json,write_json,canonical,Budget,BudgetExpired
from validation_support import identity,bind_inputs,numeric_profile,norm_report
import run_linf_lp as inherited

def bind_extra(public,event,protocol):
    manifest=read_json(public/'ROUNDING_INPUTS.json')
    need(identity(public/'ROUNDING_INPUTS.json')['sha256']==protocol['rounding_input_manifest_sha256'],'Frozen additional inputs')
    need(len(manifest['files'])==6,'Six original/qualification inputs')
    total=0
    for row in manifest['files']:
        path=(event/row['path']).resolve();need(path.is_relative_to(event.resolve()),'Additional input containment')
        need(identity(path)=={k:row[k] for k in ('bytes','sha256')},'Additional input bytes changed: '+row['path']);total+=row['bytes']
    return {'files':6,'bytes':total,'all_verified':True}

def main():
    ap=argparse.ArgumentParser()
    for name in ('r3-root','diagnostic-root','screen-root','preparation-receipt','preparation-archive'):ap.add_argument('--'+name,type=Path,required=True)
    ap.add_argument('--protocol-sha',required=True);ap.add_argument('--source-freeze-sha',required=True);args=ap.parse_args()
    public=Path(__file__).resolve().parent;event=public.parent;private=event/'private'
    need(identity(public/'PROTOCOL.json')['sha256']==args.protocol_sha,'Frozen new rounding protocol')
    protocol=read_json(public/'PROTOCOL.json')
    prep=inherited.verify_preparation(args.preparation_receipt,args.preparation_archive,args.protocol_sha,args.source_freeze_sha)
    start=time.perf_counter();cpu=time.process_time()
    write_json(private/'RUN_STARTED.private.json',{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pid':os.getpid(),'protocol_sha256':args.protocol_sha,'source_freeze_sha256':args.source_freeze_sha,'preparation_verified':prep,'new_optimizer_calls':0,'representation_ablation_only':True})
    cost={k:0 for k in ('HiGHS_LP_calls','SLSQP_calls','Dykstra_calls','new_parameter_candidates','model_Q_word_roundings','model_Q_word_neighbour_checks','model_Q_word_exact_lifts','independent_exact_checks','exact_checks_completed','Actor_calls','fresh_value_passes','fresh_value_updates','network_backward_calls','training_steps','new_worlds','new_seeds','cloud_GPU_seconds')}
    roots={'r3':args.r3_root,'diagnostic':args.diagnostic_root,'screen':args.screen_root}
    result={'schema':'hepta.q147-f32-round-ablation.result.v1','status':'STARTED','accepted':False,'cost':cost,'preparation':prep,'protocol_sha256':args.protocol_sha,'source_freeze_sha256':args.source_freeze_sha,
      'source_F64_candidate_identity':protocol['source_F64_candidate_identity'],'prior_F64_validation_accepted_remains_true':True,'prior_LP_accepted_remains_false':True,'prior_recorded_scientific_wall_seconds_decimal':'756.851031524998689',
      'post_exposure_representation_ablation':True,'fresh_results_read':False,'admitted_to_current_fresh_four_arms':False,'native_F32_forward_claimed':False,'fresh_OOS_tested':False,'live_applied':False}
    budget=Budget(420);result['active_stage']='preflight'
    try:
        def cpu_expired(_sig,_frame):raise BudgetExpired('Rounding ablation CPU soft359/hard360seconds')
        signal.signal(signal.SIGXCPU,cpu_expired);resource.setrlimit(resource.RLIMIT_CPU,(359,360))
        budget.begin('preflight_and_original_fixed_point_binding',30)
        context=inherited.prepare_context(args,public,event,roots,protocol,result)
        result['extra_inputs']=bind_extra(public,event,protocol)
        np=context['np'];jc=context['jc'];base=context['base'];p=context['problem'];selected=context['selected']
        source_path=private/'inputs/lp/CANDIDATE_FROZEN.private.json.gz'
        need(identity(source_path)==protocol['source_F64_candidate_identity'],'Exactly the prior successfulF64 point')
        prior=read_json(private/'inputs/F64_VALIDATION_RESULT.private.json')
        need(prior['accepted'] is True and prior['candidate_input_identity']==protocol['source_F64_candidate_identity'],'Original successful validation bound to same point')
        need(read_json(private/'inputs/ORIGINAL_LP_RESULT.private.json')['accepted'] is False,'OriginalLP rejected event retained')
        source=read_json(source_path);restored=copy.deepcopy(source)
        for j in range(3):restored['network']['w2'][j]=copy.deepcopy(base['network']['w2'][j]);restored['network']['b2'][j]=base['network']['b2'][j]
        need(canonical(restored)==canonical(base),'Source non-Q fields are exactlyR3')
        qualification=read_json(private/'preparation/ROUNDING_PREPARATION_QUALIFICATION.private.json')
        need(qualification['passed'] and qualification['counts']['artificial_quantizer_calls']==18 and qualification['counts']['model_Q_word_conversions']==0,'Frozen artificial-only boundary checks')
        for name,digest in qualification['source'].items():need(identity(public/name)['sha256']==digest,'Qualified converter source unchanged')
        result['preparation_arithmetic_cost']=qualification['counts']
        augmented=dict(p);augmented['rows']=list(p['rows'])+selected['selected']['extra_comparisons']
        need(len(p['rows'])==19943 and len(augmented['rows'])==19959,'Same original constraints and16path comparisons')
        budget.end()
        result['active_stage']='unique_RN_even_rounding_and_candidate_freeze';budget.begin(result['active_stage'],10)
        from freeze_rounded_Q import freeze_rounded_Q
        candidate,theta,freeze=freeze_rounded_Q(np,jc,source,base,private,cost)
        result['candidate_freeze']=freeze;result['norms']=norm_report(jc,theta,p,base,context['r3_result']);budget.end()
        result['active_stage']='one_original_exact_check';budget.begin(result['active_stage'],240)
        cost['independent_exact_checks']+=1
        exact=jc.exact_check(augmented,theta,multipliers=None);cost['exact_checks_completed']+=1
        need(exact['comparison_count']==19959 and exact['trust_count']==16404 and exact['constraint_count']==36364,'Complete original exact extent')
        write_json(private/'EXACT_CHECK.private.json',exact)
        result['exact_check']={k:v for k,v in exact.items() if k!='negative_constraint_indices'};result['exact_check']['negative_constraint_count']=len(exact['negative_constraint_indices'])
        budget.end('passed' if exact['primal_pass'] else 'rejected')
        print(json.dumps({'stage':'original_exact_complete','primal_pass':exact['primal_pass'],'constraints':36364}),flush=True)
        if exact['primal_pass']:
            from replay_value_candidate import replay_once
            result['active_stage']='one_original_F64_Actor_and_66_law_validation';budget.begin(result['active_stage'],120)
            replay=replay_once(np,args.r3_root,candidate,selected,p['centers'],private,cost)
            write_json(private/'COMPLETE_REPLAY_RESULT.private.json',replay)
            result['validation']={k:v for k,v in replay.items() if k!='world_summaries'}
            result['accepted']=replay['all_gates_pass'];result['status']='F32_REPRESENTABLE_Q_ORIGINAL_F64_ACTOR_VALUE_GATES_PASSED' if result['accepted'] else 'ROUNDED_POINT_ORIGINAL_ACTOR_VALUE_GATES_REJECTED'
            budget.end('accepted' if result['accepted'] else 'rejected')
        else:
            result['status']='DETERMINISTIC_F32_ROUNDING_ORIGINAL_EXACT_GATE_REJECTED'
            need(cost['Actor_calls']==cost['fresh_value_passes']==cost['fresh_value_updates']==0,'Exact rejection forbidsActor/DAG')
        result['active_stage']='post_execution_binding';budget.begin(result['active_stage'],10)
        result['final_binding']=bind_inputs(public,roots,protocol,args.source_freeze_sha);result['final_extra_inputs']=bind_extra(public,event,protocol)
        result['final_runtime_binding']=inherited.bind_solver_runtime(public,event)
        need(numeric_profile(np,context['scipy'])==read_json(public/'NUMERIC_PROFILE_FROZEN.json'),'Original numerical runtime unchanged')
        result['input_source_runtime_unchanged']=True;budget.end()
    except BaseException as error:
        budget.close('failed_or_timed_out');result['accepted']=False;result['status']='F32_ROUND_ABLATION_ERROR_OR_TIMEOUT_NO_ACCEPTANCE'
        result['failed_stage']=result['active_stage'];result['error']={'type':type(error).__name__,'message':str(error)}
        write_json(private/'FAILURE.private.json',{'stage':result['active_stage'],'error':result['error'],'traceback':traceback.format_exc(),'cost':cost})
    finally:
        budget.close();wall=time.perf_counter()-start
        result['runtime']={'wall_seconds':wall,'cpu_seconds':time.process_time()-cpu,'max_rss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'stages':budget.rows,'total_wall_limit_seconds':420,'total_process_CPU_hard_limit_seconds':360,'CPU_soft_guard_seconds':359,'exact_stage_wall_limit_seconds':240,'Actor_DAG_stage_wall_limit_seconds':120,'CPU_affinity':sorted(os.sched_getaffinity(0))}
        from decimal import Decimal
        result['cumulative_recorded_scientific_wall_seconds_decimal']=str(Decimal(result['prior_recorded_scientific_wall_seconds_decimal'])+Decimal(str(wall)))
        result['scope']='One deterministic RN-even rounding of147absoluteQwords, then exact lift toF64; R3Belief/upstream and original36364gates fixed. No optimization, fresh-data selection, current-fresh-arm admission, native-F32forward or global-infeasibility/optimality claim. OriginalF64success unchanged.'
        write_json(public/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'accepted':result['accepted'],'cost':cost,'wall_seconds':wall,'result_sha256':identity(public/'RESULT.json')['sha256']},sort_keys=True),flush=True)
    return 0 if result['accepted'] else 2

if __name__=='__main__':raise SystemExit(main())

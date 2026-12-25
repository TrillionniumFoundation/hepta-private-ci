#!/usr/bin/env python3
"""One new validation event of an existing byte-frozen point; no optimizer."""
import argparse,copy,datetime,json,os,resource,signal,time,traceback
from pathlib import Path
from event_io import need,read_json,write_json,canonical,Budget,BudgetExpired
from validation_support import identity,bind_inputs,numeric_profile,norm_report
import run_linf_lp as inherited

def supplemental(public,lp_root,protocol):
    need(identity(public/'SUPPLEMENTAL_INPUTS.json')['sha256']==protocol['supplemental_input_manifest_sha256'],'Supplemental identity')
    spec=read_json(public/'SUPPLEMENTAL_INPUTS.json');need(len(spec['files'])==7,'Seven existing LP evidence inputs')
    total=0
    for row in spec['files']:
        path=(lp_root/row['path']).resolve();need(path.is_relative_to(lp_root.resolve()),'Supplemental containment')
        need(identity(path)=={k:row[k] for k in ('bytes','sha256')},'Supplemental bytes changed: '+row['path']);total+=row['bytes']
    return {'files':7,'bytes':total,'all_verified':True}

def main():
    ap=argparse.ArgumentParser()
    for name in ('r3-root','diagnostic-root','screen-root','lp-root','preparation-receipt','preparation-archive'):ap.add_argument('--'+name,type=Path,required=True)
    ap.add_argument('--protocol-sha',required=True);ap.add_argument('--source-freeze-sha',required=True);args=ap.parse_args()
    public=Path(__file__).resolve().parent;event=public.parent;private=event/'private'
    need(identity(public/'PROTOCOL.json')['sha256']==args.protocol_sha,'Frozen validation protocol')
    protocol=read_json(public/'PROTOCOL.json')
    prep=inherited.verify_preparation(args.preparation_receipt,args.preparation_archive,args.protocol_sha,args.source_freeze_sha)
    start=time.perf_counter();cpu=time.process_time()
    write_json(private/'RUN_STARTED.private.json',{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pid':os.getpid(),'protocol_sha256':args.protocol_sha,'source_freeze_sha256':args.source_freeze_sha,'preparation_verified':prep,'new_optimizer_calls':0,'new_parameter_candidates':0})
    cost={k:0 for k in ('HiGHS_LP_calls','SLSQP_calls','Dykstra_calls','new_parameter_candidates','independent_exact_checks','exact_checks_completed','Actor_calls','fresh_value_passes','fresh_value_updates','network_backward_calls','training_steps','new_worlds','new_seeds','cloud_GPU_seconds')}
    roots={'r3':args.r3_root,'diagnostic':args.diagnostic_root,'screen':args.screen_root}
    result={'schema':'hepta.q147-fixed-point-validation.result.v1','status':'STARTED','accepted':False,'cost':cost,'preparation':prep,'protocol_sha256':args.protocol_sha,'source_freeze_sha256':args.source_freeze_sha,'candidate_input_identity':protocol['candidate_input_identity'],'independent_validation_not_LP_restart':True,'prior_LP_accepted_remains_false':True,'prior_LP_result_sha256':'d8d656ca0c48353a8671261b3faf1002f5994b538aecaf4892d432b6d731d199','prior_scientific_wall_seconds':573.582726640001,'fresh_OOS_tested':False,'live_applied':False}
    budget=Budget(420);result['active_stage']='preflight'
    try:
        def cpu_expired(_sig,_frame):raise BudgetExpired('Validation CPU soft guard359seconds; hard360seconds')
        signal.signal(signal.SIGXCPU,cpu_expired);resource.setrlimit(resource.RLIMIT_CPU,(359,360))
        budget.begin('preflight_and_fixed_candidate_binding',30)
        context=inherited.prepare_context(args,public,event,roots,protocol,result)
        result['supplemental_binding']=supplemental(public,args.lp_root,protocol)
        np=context['np'];jc=context['jc'];base=context['base'];p=context['problem'];selected=context['selected']
        candidate_path=args.lp_root/'private/CANDIDATE_FROZEN.private.json.gz'
        need(identity(candidate_path)==protocol['candidate_input_identity'],'Exactly the existing frozen candidate')
        prior=read_json(args.lp_root/'public/RESULT.json');need(prior['accepted'] is False and prior['cost']['HiGHS_LP_calls']==1 and prior['cost']['Actor_calls']==0,'Preserved terminated original LP event')
        candidate=read_json(candidate_path);theta=jc.head(candidate);theta0=jc.head(base)
        need(np.isfinite(theta).all() and np.array_equal(theta[147:].view(np.uint64),theta0[147:].view(np.uint64)),'Fixed R3 Belief words')
        restored=copy.deepcopy(candidate)
        for j in range(3):restored['network']['w2'][j]=copy.deepcopy(base['network']['w2'][j]);restored['network']['b2'][j]=base['network']['b2'][j]
        need(canonical(restored)==canonical(base),'Every non-Q literal is fixed R3')
        augmented=dict(p);augmented['rows']=list(p['rows'])+selected['selected']['extra_comparisons']
        need(len(p['rows'])==19943 and len(augmented['rows'])==19959,'Same exact constraints and target/path')
        result['norms']=norm_report(jc,theta,p,base,context['r3_result'])
        result['fixed_candidate_non_Q_and_Belief_verified']=True;budget.end()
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
            result['active_stage']='one_original_Actor_and_66_law_validation';budget.begin(result['active_stage'],120)
            replay=replay_once(np,args.r3_root,candidate,selected,p['centers'],private,cost)
            write_json(private/'COMPLETE_REPLAY_RESULT.private.json',replay)
            result['validation']={k:v for k,v in replay.items() if k!='world_summaries'}
            result['accepted']=replay['all_gates_pass'];result['status']='EXISTING_Q147_POINT_REFERENCE_VALUE_IMPROVEMENT_VERIFIED' if result['accepted'] else 'EXISTING_POINT_ORIGINAL_ACTOR_VALUE_GATE_REJECTED'
            budget.end('accepted' if result['accepted'] else 'rejected')
        else:result['status']='EXISTING_POINT_ORIGINAL_EXACT_GATE_REJECTED'
        result['active_stage']='post_execution_binding';budget.begin(result['active_stage'],10)
        result['final_binding']=bind_inputs(public,roots,protocol,args.source_freeze_sha)
        result['final_supplemental_binding']=supplemental(public,args.lp_root,protocol)
        result['final_runtime_binding']=inherited.bind_solver_runtime(public,event)
        need(numeric_profile(np,context['scipy'])==read_json(public/'NUMERIC_PROFILE_FROZEN.json'),'Final original numerical runtime')
        result['input_source_runtime_unchanged']=True;budget.end()
    except BaseException as error:
        budget.close('failed_or_timed_out');result['accepted']=False;result['status']='FIXED_POINT_VALIDATION_ERROR_OR_TIMEOUT_NO_ACCEPTANCE'
        result['failed_stage']=result['active_stage'];result['error']={'type':type(error).__name__,'message':str(error)}
        write_json(private/'FAILURE.private.json',{'stage':result['active_stage'],'error':result['error'],'traceback':traceback.format_exc(),'cost':cost})
        try:result['final_binding']=bind_inputs(public,roots,protocol,args.source_freeze_sha);result['final_supplemental_binding']=supplemental(public,args.lp_root,protocol);result['input_source_unchanged']=True
        except BaseException as second:result['post_binding_error_type']=type(second).__name__
    finally:
        budget.close();wall=time.perf_counter()-start
        result['runtime']={'wall_seconds':wall,'cpu_seconds':time.process_time()-cpu,'max_rss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'stages':budget.rows,'total_wall_limit_seconds':420,'total_process_CPU_hard_limit_seconds':360,'CPU_soft_guard_seconds':359,'exact_stage_wall_limit_seconds':240,'Actor_DAG_stage_wall_limit_seconds':120,'CPU_affinity':sorted(os.sched_getaffinity(0))}
        result['cumulative_recorded_scientific_wall_seconds']=573.582726640001+wall
        result['scope']='New verification only of the same already frozen Q147 point. No optimizer/restart/new candidate. Original LP remains accepted=false. Same exposed33worlds; no fresh OOS/live Trader/global NDU optimality claim.'
        write_json(public/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'accepted':result['accepted'],'cost':cost,'wall_seconds':wall,'result_sha256':identity(public/'RESULT.json')['sha256']},sort_keys=True),flush=True)
    return 0 if result['accepted'] else 2

if __name__=='__main__':raise SystemExit(main())

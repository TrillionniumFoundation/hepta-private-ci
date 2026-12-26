#!/usr/bin/env python3
"""One frozen Q147 geometric construction; exact gate before original execution."""
import argparse,copy,ctypes,datetime,json,math,os,resource,shutil,sys,time,traceback
from fractions import Fraction as F
from pathlib import Path
from event_io import need,sha,read_json,canonical,write_json,save_npz,Budget,BudgetExpired

def identity(path):
    raw=Path(path).read_bytes();return {'bytes':len(raw),'sha256':sha(raw)}

def bind_inputs(public,roots,protocol,freeze_sha):
    need(sha((public/'SOURCE_FREEZE.json').read_bytes())==freeze_sha,'Source freeze identity')
    freeze=read_json(public/'SOURCE_FREEZE.json')
    for name,expected in freeze['files'].items():
        path=(public/name).resolve();need(path.is_relative_to(public.resolve()),'Source path containment')
        need(identity(path)==expected,'Source bytes changed: '+name)
    need(sha((public/'INPUT_MANIFEST.json').read_bytes())==protocol['input_manifest_sha256'],'Input manifest identity')
    manifest=read_json(public/'INPUT_MANIFEST.json');need(len(manifest['files'])==137,'Input extent')
    seen=set();total=0
    for row in manifest['files']:
        key=(row['root'],row['path']);need(key not in seen,'Duplicate bound input');seen.add(key)
        base=roots[row['root']].resolve();path=(base/row['path']).resolve();need(path.is_relative_to(base),'Input path containment')
        expected={k:row[k] for k in ('bytes','sha256')};need(identity(path)==expected,'Input bytes changed: '+row['root']+'/'+row['path']);total+=row['bytes']
    need(total==14403511,'Input byte extent');return {'files':len(seen),'bytes':total,'all_verified':True}

def numeric_profile(np,scipy):
    from original import numeric_profile as old_profile
    p=old_profile(np);f=ctypes.CDLL(None).fegetround;f.restype=ctypes.c_int
    p.update(scipy=scipy.__version__,float_radix=sys.float_info.radix,float_mant_dig=sys.float_info.mant_dig,
             float_max_exp=sys.float_info.max_exp,active_fegetround=int(f()),fe_tonearest_linux_abi=0)
    return p

def freeze_candidate(np,jc,base,parent,x,private,cost):
    candidate=copy.deepcopy(base);theta0=jc.head(base);q=np.asarray(parent[:147]+x,dtype=np.float64)
    need(q.shape==(147,) and np.isfinite(q).all(),'Finite Q147 proposal')
    rows=q.reshape(3,49)
    for j in range(3):
        candidate['network']['w2'][j]=rows[j,:48].tolist();candidate['network']['b2'][j]=float(rows[j,48])
    restored=copy.deepcopy(candidate)
    for j in range(3):
        restored['network']['w2'][j]=copy.deepcopy(base['network']['w2'][j]);restored['network']['b2'][j]=base['network']['b2'][j]
    need(canonical(restored)==canonical(base),'A non-Q literal field changed')
    theta=jc.head(candidate);need(np.array_equal(theta[147:].view(np.uint64),theta0[147:].view(np.uint64)),'Frozen R3 Belief words changed')
    cost['new_parameter_candidates']+=1;need(cost['new_parameter_candidates']==1,'Unique candidate cap')
    model_id=write_json(private/'CANDIDATE_FROZEN.private.json.gz',candidate,True)
    reloaded=read_json(private/'CANDIDATE_FROZEN.private.json.gz');roundtrip=jc.head(reloaded)
    need(np.array_equal(roundtrip.view(np.uint64),theta.view(np.uint64)),'Saved/reloaded F64 head words changed')
    theta_id=save_npz(np,private/'CANDIDATE_HEAD.private.npz',theta=roundtrip)
    record={'model':model_id,'head':theta_id,'fixed_Belief_is_R3_not_reference':True,
            'all_non_Q_literal_fields_identical_R3':True,'all_49_Belief_words_identical_R3':True,
            'Q_words_changed_from_R3':int(np.count_nonzero(roundtrip[:147].view(np.uint64)!=theta0[:147].view(np.uint64))),
            'candidate_frozen_before_exact_check_and_original_Actor':True,'live_model_applied':False}
    write_json(private/'CANDIDATE_FREEZE.private.json',record)
    return reloaded,roundtrip,record

def norm_report(jc,theta,p,base,r3_result):
    t=list(map(jc.frac,theta));b=list(map(jc.frac,jc.head(base)));parent=list(map(jc.frac,p['parent']))
    q2=sum(((a-c)**2 for a,c in zip(t[:147],parent[:147])),F(0));belief2=sum(((a-c)**2 for a,c in zip(t[147:],parent[147:])),F(0))
    step2=sum(((a-c)**2 for a,c in zip(t,b)),F(0));w12=F(r3_result['fixed_W1_deletion_norm_squared_exact'])
    return {'candidate_head_norm_squared_from_parent_exact':str(q2+belief2),'candidate_head_norm_from_parent_display':math.sqrt(float(q2+belief2)),
            'candidate_Q147_norm_from_parent_display':math.sqrt(float(q2)),'fixed_R3_Belief49_norm_from_parent_display':math.sqrt(float(belief2)),
            'candidate_head_step_squared_from_R3_exact':str(step2),'candidate_head_step_from_R3_display':math.sqrt(float(step2)),
            'fixed_existing_W1_deletion_norm_squared_from_parent_exact':str(w12),
            'candidate_whole_network_norm_squared_from_parent_exact':str(q2+belief2+w12),
            'candidate_whole_network_norm_from_parent_display':math.sqrt(float(q2+belief2+w12)),
            'reference_head_norm_from_parent_display':r3_result['reference_head_norm'],
            'R3_head_norm_from_parent_display':r3_result['candidate_head_norm'],
            'reference_whole_network_norm_from_parent_display':r3_result['reference_whole_network_norm_from_parent'],
            'R3_whole_network_norm_from_parent_display':r3_result['candidate_whole_network_norm_from_parent'],
            'display_square_roots_are_not_exact_bounds':True}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--r3-root',type=Path,required=True);parser.add_argument('--diagnostic-root',type=Path,required=True)
    parser.add_argument('--screen-root',type=Path,required=True);parser.add_argument('--protocol-sha',required=True);parser.add_argument('--source-freeze-sha',required=True);args=parser.parse_args()
    start=time.perf_counter();cpu=time.process_time();public=Path(__file__).resolve().parent;private=public.parent/'private';private.mkdir(exist_ok=True)
    need(sha((public/'PROTOCOL.json').read_bytes())==args.protocol_sha,'Frozen protocol identity');protocol=read_json(public/'PROTOCOL.json')
    write_json(private/'RUN_STARTED.private.json',{'pid':os.getpid(),'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'protocol_sha256':args.protocol_sha,'source_freeze_sha256':args.source_freeze_sha})
    roots={'r3':args.r3_root,'diagnostic':args.diagnostic_root,'screen':args.screen_root}
    cost={k:0 for k in ('geometric_projection_solver_calls','halfspace_projection_visits','nonzero_halfspace_corrections','ball_projections','completed_projection_sweeps',
                        'new_parameter_candidates','independent_exact_checks','Actor_calls','fresh_value_passes','fresh_value_updates','network_backward_calls','SLSQP_calls',
                        'new_worlds','new_seeds','training_steps','cloud_GPU_seconds')}
    result={'schema':'hepta.q147-value-construction.result.v1','status':'STARTED','accepted':False,'protocol_sha256':args.protocol_sha,'source_freeze_sha256':args.source_freeze_sha,
            'input_manifest_sha256':protocol['input_manifest_sha256'],'fixed_Belief_is_R3_not_reference':True,'editable_parameters':147,
            'single_target_no_fallback':True,'fresh_OOS_tested':False,'current_Trader_quality_claimed':False,'live_model_modified':False,
            'global_optimality_or_infeasibility_claimed':False,'new_global_NDU_mean_defined':False,'cost':cost,
            'history':{'R1_R2_R3_wall_seconds_not_erased':317.3430458769999,'prior_SLSQP_calls_not_erased':1,
                       'prior_R3_Actor_calls_not_erased':13452,'prior_R3_DAG_passes_not_erased':66,
                       'reference_advantage_diagnostic_wall_seconds':7.24831290200018,
                       'screen_wall_seconds':protocol['screen_wall_seconds_charged'],
                       'numeric_profile_preparation_tool_wall_seconds':3.890955385}}
    result['ablation']={'factor':'remove only additional reference total-head norm cap; retain original parent radius4','baseline_result_sha256':'302e2ad963fa8481a033c841ddd1af92b453c2196b9a3b1ff448f3b52c6df4da','same_target_same_path_same_R3_start':True,'previous_iterate_or_corrections_reused':False,'post_exposure_not_blind':True,'reference_norm_indicator_is_report_only':True}
    result['history'].update(prior_Dykstra_constructor_calls_not_erased=1,prior_rejected_constructor_wall_seconds=56.7273213339995,prior_saved_weight_bound_wall_seconds=2.123200285001076,shared_screen_executed_again=False)
    budget=Budget(360.0-protocol['screen_wall_seconds_charged']);phase='preflight';replay=None;exact=None;proposal=None
    try:
        budget.begin('preflight_and_runtime_binding',20)
        result['initial_input_binding']=bind_inputs(public,roots,protocol,args.source_freeze_sha)
        need(shutil.disk_usage(private).free>=128*1024*1024,'At least 128MiB evidence output space required')
        for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[key]='1'
        need(0 in os.sched_getaffinity(0),'Frozen CPU 0 not permitted');os.sched_setaffinity(0,{0})
        import numpy as np
        import scipy
        import scipy.optimize  # Runtime image/profile binding only; no optimizer is called.
        import compiler as jc
        from q147_projection import compile_fixed,project_once
        from replay_value_candidate import replay_once
        profile=numeric_profile(np,scipy);need(profile==read_json(public/'NUMERIC_PROFILE_FROZEN.json'),'Actual frozen runtime mismatch')
        old_profile=read_json(args.r3_root/'NUMERIC_PROFILE_FROZEN.json');differ=[k for k in set(profile)|set(old_profile) if profile.get(k)!=old_profile.get(k)]
        need(differ==['affinity'],'Unexpected runtime difference from R3 beyond frozen single-CPU affinity')
        result['runtime_profile']={'sha256':identity(public/'NUMERIC_PROFILE_FROZEN.json')['sha256'],'actual_matches_frozen':True,
                                   'differences_from_R3':['affinity'],'R3_affinity':old_profile['affinity'],'event_affinity':profile['affinity']}
        screen=read_json(args.screen_root/'public/RESULT.json');need(screen['status']=='UNIQUE_TARGET_SELECTED_NECESSARY_BOUNDS_ONLY','Frozen screen status')
        need(screen['runtime']['wall_seconds']==protocol['screen_wall_seconds_charged'],'Screen cost binding')
        selected_path=args.screen_root/'private/UNIQUE_SELECTED_TARGET.private.json';need(identity(selected_path)==protocol['selected_target_identity'],'Unique target identity')
        selected=read_json(selected_path);p=jc.load_problem(args.r3_root/'precheck_recompiled')
        base=read_json(args.r3_root/'candidate/CANDIDATE_FROZEN_PRIVATE.json.gz');theta0=jc.head(base);r3_result=read_json(args.r3_root/'RESULT.json')
        need(len(p['rows'])==19943 and len(p['centers'])==8202 and len(selected['selected']['extra_comparisons'])==16,'Fixed problem dimensions')
        budget.end()

        phase='fixed_Belief_linear_system';budget.begin(phase,60)
        A,rhs,norm2,radius,x0,augmented,linear_info=compile_fixed(np,jc,p,theta0,selected)
        write_json(private/'FIXED_LINEARIZATION.private.json',linear_info);result['linearization']=linear_info;budget.end()
        phase='unique_Dykstra_projection';budget.begin(phase,90)
        x,projection=project_once(np,A,rhs,norm2,radius,x0,private,cost);budget.end(projection['status'])
        result['projection']={k:v for k,v in projection.items() if k!='trace'}
        result['projection']['last_completed_sweep_metrics']=projection['trace'][-1] if projection['trace'] else None
        if projection['status']!='FIRST_NUMERICALLY_FEASIBLE_ITERATE':
            result['status']='SINGLE_TARGET_PROJECTION_BUDGET_REJECTED'
            result['blocker']='This fixed target and conservative system did not produce a numerical feasible iterate within the single frozen projection budget; not an infeasibility proof.'
        else:
            phase='candidate_freeze_and_exact_gate';budget.begin(phase,90)
            candidate,theta,proposal=freeze_candidate(np,jc,base,p['parent'],x,private,cost);result['candidate_freeze']=proposal
            result['norms']=norm_report(jc,theta,p,base,r3_result)
            cost['independent_exact_checks']+=1;exact=jc.exact_check(augmented,theta,multipliers=None)
            need(exact['comparison_count']==19959 and exact['trust_count']==16404 and exact['constraint_count']==36364,'Augmented exact constraint count')
            write_json(private/'EXACT_CHECK.private.json',exact)
            result['exact_check']={k:v for k,v in exact.items() if k not in ('negative_constraint_indices',)}
            result['exact_check']['negative_constraint_count']=len(exact['negative_constraint_indices'])
            budget.end('passed' if exact['primal_pass'] else 'rejected')
            if not (exact['primal_pass']):
                result['status']='FROZEN_CANDIDATE_EXACT_GATE_REJECTED'
                result['blocker']='The unique saved F64 candidate failed the original exact comparisons, trust or parent radius4 constraints; original Actor was not executed.'
            else:
                phase='one_original_Actor_and_66_law_validation';budget.begin(phase,90)
                replay=replay_once(np,args.r3_root,candidate,selected,p['centers'],private,cost)
                write_json(private/'COMPLETE_REPLAY_RESULT.private.json',replay)
                result['validation']={k:v for k,v in replay.items() if k!='world_summaries'}
                result['accepted']=replay['all_gates_pass'];result['status']='Q147_ONLY_REFERENCE_VALUE_IMPROVEMENT_VERIFIED_ON_FIXED_DESIGN' if result['accepted'] else 'FROZEN_CANDIDATE_ORIGINAL_ACTOR_VALUE_REJECTED'
                if not result['accepted']:result['blocker']='The unique exact-feasible candidate failed at least one original Actor/path/all-state value gate. Full rejection evidence is retained.'
                budget.end('accepted' if result['accepted'] else 'rejected')
        phase='post_execution_binding';budget.begin(phase,10)
        result['final_input_binding']=bind_inputs(public,roots,protocol,args.source_freeze_sha);result['input_source_unchanged']=True;budget.end()
    except BaseException as error:
        budget.close('failed_or_timed_out')
        result['accepted']=False;result['status']='EVENT_ERROR_OR_STAGE_TIMEOUT_NO_ACCEPTANCE';result['failed_stage']=phase
        result['error']={'type':type(error).__name__,'message':str(error)}
        write_json(private/'FAILURE.private.json',{'stage':phase,'error':type(error).__name__,'message':str(error),'traceback':traceback.format_exc(),'cost':cost})
        try:
            result['final_input_binding']=bind_inputs(public,roots,protocol,args.source_freeze_sha);result['input_source_unchanged']=True
        except BaseException as binding_error:result['input_source_unchanged']=False;result['post_binding_error_type']=type(binding_error).__name__
    finally:
        budget.close();wall=time.perf_counter()-start
        result['runtime']={'wall_seconds':wall,'cpu_seconds':time.process_time()-cpu,'max_rss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                           'screen_plus_constructor_wall_seconds':protocol['screen_wall_seconds_charged']+wall,'frozen_total_scientific_wall_budget_seconds':360,
                           'stages':budget.rows,'whole_solve_closed_form_claimed':False,'new_solver_is_iterative_geometric_projection':True}
        result['history']['all_recorded_scientific_event_wall_seconds']=317.3430458769999+7.24831290200018+protocol['screen_wall_seconds_charged']+56.7273213339995+2.123200285001076+wall
        result['scope']='Exposed frozen Joint196 design only: 33 worlds, 13452 states, two fixed laws each. Q-only attribution is R3 to this candidate, with R3 Belief49 fixed. Post-exposure single-factor removal of the additional reference norm cap retains original parent radius4. No fresh OOS, live Trader, frozen2288 repair, or newly defined global NDU claim.'
        result['failure_scope']='Any rejection concerns this one selected target, fixed Belief, conservative inequalities, path choice, head cap and budget; it is not global nonexistence.'
        write_json(public/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'accepted':result['accepted'],'cost':cost,'wall_seconds':wall,'result_sha256':identity(public/'RESULT.json')['sha256']},sort_keys=True),flush=True)
    return 0 if result['accepted'] else 2

if __name__=='__main__':raise SystemExit(main())

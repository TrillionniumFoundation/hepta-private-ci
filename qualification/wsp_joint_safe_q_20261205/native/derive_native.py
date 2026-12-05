"""Produce an auditable successor from the frozen linear qualification harness."""
from pathlib import Path
import ast,difflib,hashlib

HERE=Path(__file__).resolve().parent
old=(HERE/'prior_linear_native_once.py').read_text();s=old


def replace(before,after):
    global s
    assert s.count(before)==1,(before[:90],s.count(before))
    s=s.replace(before,after)


replace('import subprocess\n','import subprocess\nimport sys\nimport shutil\n')
replace('import independent_graph as algebra\n','import independent_graph as algebra\nimport independent_ndu as ndu\nimport joint_ndu\n')
replace("COMPILED = Path('/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1')", "COMPILED = Path('/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v2')\nPRIMARY = Path('/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1')")
replace("CANDIDATE_SHA = '325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747'", "CANDIDATE_SHA = '1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead'")
replace("DELTA = Q(1,2**20)", "NDU_BINARY = Path('/home/qian-qi/work/wsp-fit53-reference-ndu-20261205-v3/target/release/fit53-fixed-reference-ndu-reader')\nNDU_BINARY_SHA = '30f2a4bc91f68b8d819489cd92bbb3014f84fd864849e5e9dbdb7cf81028729b'\nNDU_IMPLEMENTATION = '6fcf62b29e6d1e45a95af1aa83b261af86c12f76e78d83b472de6e06e14d6a6d'\nOUTPUT_CAP = 256*1024**2\nDELTA = Q(1,2**20)")
replace("    if compressed: raw=gzip.compress(raw,compresslevel=4,mtime=0)\n    with path.open('xb') as stream:", "    if compressed: raw=gzip.compress(raw,compresslevel=4,mtime=0)\n    used=sum(p.stat().st_size for p in (HERE/'output').iterdir() if p.is_file())\n    maximum=OUTPUT_CAP if path.name=='RESULT.json' else OUTPUT_CAP-16*1024**2\n    check(used+len(raw)<=maximum,'complete_evidence_cap')\n    with path.open('xb') as stream:")
replace('def main():\n', '''def invoke(out,label,kind,request,binary,binary_sha,report):
    raw=(json.dumps(request,sort_keys=True,separators=(',',':'),allow_nan=False)+'\\n').encode()
    check(len(raw)<=4*1024**2,'request_size')
    used=sum(p.stat().st_size for p in out.iterdir() if p.is_file())
    reserve=len(raw)+2*8*1024**2+64*1024**2
    check(used+reserve<=OUTPUT_CAP,'artifact_budget_before_call')
    check(shutil.disk_usage(HERE).free>=reserve+64*1024**2,'filesystem_budget_before_call')
    request_path=out/(label+'.request.json');response_path=out/(label+'.response.json');error_path=out/(label+'.stderr')
    with request_path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    check(sha(read(binary))==binary_sha,'binary_before_each_call')
    started=time.monotonic();owned=None;cleanup=None;first_error=None
    with response_path.open('xb') as output_stream,error_path.open('xb') as error_stream:
        try:
            process=subprocess.Popen([str(binary)],stdin=subprocess.PIPE,stdout=output_stream,stderr=error_stream,preexec_fn=child_limits)
            owned=SimpleNamespace(process=process)
            report['native_model_calls']+=1;report[kind+'_model_calls']+=1
            process.communicate(raw,timeout=40)
            if process.returncode!=0:raise RuntimeError(kind+' native exit '+str(process.returncode))
        except BaseException as error:first_error=error
        finally:
            if owned is not None:cleanup=cleanup_owned(owned)
            output_stream.flush();os.fsync(output_stream.fileno());error_stream.flush();os.fsync(error_stream.fileno())
    call={'kind':kind,'request':pin(request_path),'response':pin(response_path),'stderr':pin(error_path),
          'cleanup':cleanup,'wall_seconds':time.monotonic()-started,'first_error':repr(first_error) if first_error else None}
    report['calls'].append(call)
    if first_error is not None:raise first_error
    check(cleanup is not None and cleanup['reaped'] and not cleanup['errors'],'owned_child_reaped')
    response_raw=response_path.read_bytes();check(len(response_raw)<=8*1024**2,'native_output_cap')
    return raw,json.loads(response_raw),call


def main():
''')
replace('resource.setrlimit(resource.RLIMIT_AS,(1024**3,)*2)\n    resource.setrlimit(resource.RLIMIT_CPU,(120,122))', 'resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)\n    resource.setrlimit(resource.RLIMIT_CPU,(360,390))')
replace('signal.setitimer(signal.ITIMER_REAL,180)', 'signal.setitimer(signal.ITIMER_REAL,450)')
replace("    plan_raw=(HERE/'PLAN.json').read_bytes();plan=json.loads(plan_raw)", "    plan_raw=(HERE/'PLAN.json').read_bytes();plan=json.loads(plan_raw)\n    check(len(sys.argv)==2 and sha(plan_raw)==sys.argv[1],'explicit_final_plan')\n    check(shutil.disk_usage(HERE).free>=512*1024**2,'initial_free_headroom')\n    deadline=time.monotonic()+420")
replace("'schema':'hepta.train64.safe-action-native-qualification.v1'", "'schema':'hepta.train64.joint-safe-native-qualification.v1'")
replace("'native_model_calls':0,'optimizer_calls':0,'new_draws':0,'fresh64_accessed':False,", "'native_model_calls':0,'linear_model_calls':0,'ndu_model_calls':0,'optimizer_calls':0,'new_draws':0,'fresh64_accessed':False,'blind256_accessed':False,")
replace("        check(compilation['status']=='EXACT_PROPOSAL_REQUIRES_NATIVE' and compilation['eligible_for_native'] is True and\n              compilation['inputs_unchanged'] is True and compilation['final_exact_gate']['pass'] is True,'eligible_exact_proposal')\n        source_raw=read(FEATURE/'artifacts/TRAINED_MODEL.json');candidate_raw=read(COMPILED/'output/PROPOSAL_MODEL.json')", """        check(compilation['status']=='COMPLETE_EXACT_PROPOSAL_REQUIRES_NATIVE' and compilation['native_eligible'] is True and
              compilation['inputs_unchanged'] is True and len(compilation['targets'])==25 and compilation['new_optimizer_calls']==24,'complete_exact_target_map')
        selection=json.loads(read(compilation['selection']['path']))
        selected=compilation['targets'][compilation['selected_target_index']]
        passing=[t for t in compilation['targets'] if t['status']=='EXACT_PROPOSAL_REQUIRES_NATIVE']
        check(passing and selected==passing[0]==selection['selected'] and selected['exact_gate']['pass'] and
              selected['candidate']==compilation['selected_candidate'],'preselected_after_complete_map')
        source_raw=read(FEATURE/'artifacts/TRAINED_MODEL.json');candidate_raw=read(selected['candidate']['path'])""")
replace("        check(sha(read(BINARY))==BINARY_SHA,'fixed_native_binary')", "        check(sha(read(BINARY))==BINARY_SHA and sha(read(NDU_BINARY))==NDU_BINARY_SHA,'fixed_native_binaries')")
replace("==compilation['proposal']['changed_indices']", "==selected['exact_gate']['changed_indices']")
replace("        target_seal=json.loads(read(COMPILED/'output/SAFE_SET_AND_TARGET_SEAL.json'))\n        check(len(target_seal['safe_actions'])==64 and target_seal['target']==compilation['selected_root_target'],'one_frozen_target')\n        target=target_seal['target'];target_hit=False;target_gain=None", """        target_seal=json.loads(read(PRIMARY/'output/SAFE_SET_AND_TARGET_SEAL.json'))
        check(len(target_seal['safe_actions'])==64,'all_original_joint_masks')
        target=selected['target'];target_hit=False;target_gain=None;target_ndu_gain=None
        target_constraints=json.loads(read(selected['target_constraints']['path']))
        check(target_constraints['target']==target,'selected_target_constraints')
        expected_variable=31795+len(target_constraints['action_comparisons'])
        expected_fixed=38210+len(target_constraints['constant_comparisons'])""")
begin=s.index('            request_raw=(json.dumps(request,sort_keys=True')
end=s.index("            old_raw=gzip.decompress",begin)
s=s[:begin]+'''            request_raw,response,call=invoke(out,f'{batch:02d}.linear','linear',request,BINARY,BINARY_SHA,report)
            call['ordinals']=[2*batch,2*batch+1]
            check(response['request_sha256']==sha(request_raw) and response['original_sha256']==MODEL_SHA and response['candidate_sha256']==CANDIDATE_SHA,'actual_native_model_request_binding')
            check(response['source_identity']['implementation_sha256']==IMPLEMENTATION and response['environment_reference_sha256']==REFERENCE_SHA,'actual_native_source_reference')
            check(response['quality']['complete_requested_cohort_evaluated'] and len(response['worlds'])==len(response['quality']['worlds'])==2,'complete_native_pair')
            ndu_request=dict(request)
            ndu_request['profile']='hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1'
            ndu_request['expected_implementation_sha256']=NDU_IMPLEMENTATION
            ndu_request_raw,ndu_response,ndu_call=invoke(out,f'{batch:02d}.ndu','ndu',ndu_request,NDU_BINARY,NDU_BINARY_SHA,report)
            ndu_call['ordinals']=call['ordinals']
            check(ndu_response['request_sha256']==sha(ndu_request_raw) and ndu_response['original_sha256']==MODEL_SHA
                  and ndu_response['candidate_sha256']==CANDIDATE_SHA and ndu_response['environment_reference_sha256']==REFERENCE_SHA,
                  'actual_ndu_model_request_binding')
            check(ndu_response['profile']==ndu_request['profile'] and ndu_response['source_identity']['implementation_sha256']==NDU_IMPLEMENTATION,
                  'actual_ndu_source')
            check(not any(ndu_response[k] for k in ('production_eligible','effect_authorized','incumbent_adoption','actual_priced_net_claimed')),
                  'ndu_research_scope')
            check(ndu_response['quality']['worlds_checked']==ndu_response['quality']['worlds_requested']==2 and
                  ndu_response['quality']['complete_requested_cohort_evaluated'] and len(ndu_response['quality']['worlds'])==2,'complete_ndu_pair')
''' +s[end:]
replace("                nodes=algebra.graph(old_rows);before=baseline_dp(nodes);actions=[];failures=[]", """                ndu_quality=ndu_response['quality']['worlds'][pos]
                ndu_rebuilt=joint_ndu.extract(world,ndu_quality,old_world,deadline)
                for key in ('native_states','augmented_states','original_ndu_root_value','advantage_table_sha256','counts'):
                    check(ndu_rebuilt[key]==saved['ndu_coverage'][key],'independently_rebuilt_original_ndu_'+key)
                ndu_independent=ndu_rebuilt['prior_exact_native_readback']
                check(ndu_independent['native_states']==len(rows),'complete_ndu_native_states')
                nodes=algebra.graph(old_rows);before=baseline_dp(nodes);actions=[];failures=[]""")
replace("                    check(record['safe_actions']==safe_actions and node['baseline'] in safe_actions,'independently_rebuilt_safe_actions')", """                    check(record['linear_safe_actions']==safe_actions,'independently_rebuilt_linear_safe_actions')
                    actual_ndu_record=ndu_rebuilt['records'][index]
                    check(record['ndu_actions']==actual_ndu_record['actions'] and record['ndu_costs']==actual_ndu_record['costs'],
                          'independently_rebuilt_all_cost_action_mask')
                    safe_actions=[a for a in safe_actions if actual_ndu_record['actions'][str(a)]['all_closed_costs_safe']]
                    check(record['safe_actions']==safe_actions and node['baseline'] in safe_actions,'independently_rebuilt_joint_safe_actions')""")
replace("'kind':'unsafe_actual_action'", "'kind':'outside_certified_joint_safe_set'")
replace("                if ordinal==target['ordinal']: target_gain=difference[0]", "                if ordinal==target['ordinal']:\n                    target_gain=difference[0];target_ndu_gain=tuple(Q(x) for x in ndu_independent['root_gain_exact'])")
replace("                    'native_quality':quality,'independent_root_gain':list(map(str,difference[0])),", "                    'native_quality':quality,'ndu_native_quality':ndu_quality,'ndu_independent':ndu_independent,\n                    'independent_root_gain':list(map(str,difference[0])),")
replace("            print(json.dumps({'completed_worlds':len(report['worlds']),'native_calls':report['native_model_calls']}),flush=True)", """            ndu_pair=report['worlds'][-2:]
            pair_mean=tuple(sum(Q(w['ndu_independent']['root_gain_exact'][j]) for w in ndu_pair)/2 for j in (0,1))
            pair_all=all(w['ndu_independent']['all_augmented_states']['all_nonnegative'] for w in ndu_pair)
            check(ndu.exact_band(ndu_response['quality']['uniform_cohort_mean_cost_only_ndu_gain'])==pair_mean and
                  ndu.exact_band(ndu_response['quality']['uniform_cohort_mean_net_gain'])==pair_mean,'independent_ndu_pair_means')
            check(ndu_response['quality']['all_augmented_state_cost_only_ndu_noninferiority']==pair_all and
                  ndu_response['quality']['accepted']==ndu_response['quality']['full_requested_cohort_qualified']==(pair_all and pair_mean[0]>0),
                  'ndu_pair_acceptance_not_used_for_selection')
            print(json.dumps({'completed_worlds':len(report['worlds']),'native_calls':report['native_model_calls']}),flush=True)""")
replace("        check(report['native_model_calls']==32 and len(report['worlds'])==64 and sum(w['states'] for w in report['worlds'])==29215,'complete_single_candidate_cohort')", "        check(report['native_model_calls']==64 and report['linear_model_calls']==report['ndu_model_calls']==32 and len(report['worlds'])==64 and sum(w['states'] for w in report['worlds'])==29215,'complete_single_candidate_cohort')")
replace("        check(variable_comparisons==compilation['action_rows'] and fixed_comparisons==compilation['fixed_comparison_count'],'all_compiler_comparisons_replayed')", "        check(variable_comparisons==expected_variable==selected['exact_gate']['constraints'] and fixed_comparisons==expected_fixed,'all_compiler_comparisons_replayed')")
replace("        guarantee=Q(target['advantage_lower'])", "        guarantee=Q(target['linear_lower'])")
before="    except BaseException as error:\n        report.update(status='FAILED',error=repr(error),traceback=traceback.format_exc())"
after="""        ndu_mean=tuple(sum(Q(w['ndu_independent']['root_gain_exact'][j]) for w in report['worlds'])/64 for j in (0,1))
        ndu_augmented=sum(w['ndu_independent']['augmented_states'] for w in report['worlds'])
        check(ndu_augmented==199931,'complete_199931_cost_closure')
        ndu_negative=sum(w['ndu_independent']['all_augmented_states']['strict_negative'] for w in report['worlds'])
        ndu_unresolved=sum(w['ndu_independent']['all_augmented_states']['unresolved'] for w in report['worlds'])
        ndu_zero_negative=sum(w['ndu_independent']['zero_cost_states']['strict_negative'] for w in report['worlds'])
        ndu_zero_unresolved=sum(w['ndu_independent']['zero_cost_states']['unresolved'] for w in report['worlds'])
        ndu_all=all(w['ndu_native_quality']['all_augmented_states']['all_nonnegative'] for w in report['worlds'])
        ndu_guarantee=Q(target['ndu_c0_lower'])
        ndu_lower_claim=bool(external and target_ndu_gain is not None and target_ndu_gain[0]>=ndu_guarantee and ndu_mean[0]>=ndu_guarantee/64)
        linear_qualified=report['native_quality_qualified']
        ndu_qualified=bool(ndu_all and ndu_mean[0]>0 and external and ndu_lower_claim and not ndu_negative and not ndu_unresolved)
        report.update(linear_native_quality_qualified=linear_qualified,ndu_native_quality_qualified=ndu_qualified,
            native_quality_qualified=linear_qualified and ndu_qualified,
            joint_finite_TRAIN_reference_qualified=linear_qualified and ndu_qualified,
            ndu_augmented_states=ndu_augmented,ndu_negative_states=ndu_negative,ndu_unresolved_states=ndu_unresolved,
            ndu_zero_cost_negative_states=ndu_zero_negative,ndu_zero_cost_unresolved_states=ndu_zero_unresolved,
            ndu_mean_gain=list(map(str,ndu_mean)),ndu_mean_display=list(map(float,ndu_mean)),
            selected_root_ndu_gain=list(map(str,target_ndu_gain)),ndu_improvement_lower_bound_verified=ndu_lower_claim,
            full_runtime_owner_qualified=False,candidate_selection_changed=False)
    except BaseException as error:
        report.update(status='FAILED',error=repr(error),traceback=traceback.format_exc())"""
replace(before,after)
replace("            for path in PINS:read(path)\n            report['inputs_unchanged']=True", "            for path in PINS:read(path)\n            check((HERE/'PLAN.json').read_bytes()==plan_raw,'native_plan_unchanged')\n            report['inputs_unchanged']=True")
replace("        report.update(status='FAILED',error=repr(error),traceback=traceback.format_exc())", "        report.update(status='FAILED',error=repr(error),traceback=traceback.format_exc(),native_quality_qualified=False,joint_finite_TRAIN_reference_qualified=False)")
replace("report.update(status='FAILED_INPUT_RECHECK',inputs_unchanged=False,input_recheck_error=repr(error),native_quality_qualified=False)", "report.update(status='FAILED_INPUT_RECHECK',inputs_unchanged=False,input_recheck_error=repr(error),native_quality_qualified=False,joint_finite_TRAIN_reference_qualified=False)")
ast.parse(s)
(HERE/'native_once.py').write_text(s)
(HERE/'NATIVE_DERIVATION.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),fromfile='prior_linear_native_once.py',tofile='native_once.py')))
print(len(s.encode()),hashlib.sha256(s.encode()).hexdigest())

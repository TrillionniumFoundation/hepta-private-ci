# Reading copy only; never executed. Reconstruct the frozen original using PACKAGING.json.
"""Build an explicitly reviewable successor from the frozen linear compiler."""
from pathlib import Path
import difflib
import hashlib

HERE = Path(__file__).resolve().parent
raw = (HERE/'prior_compile_once.py').read_bytes()
assert hashlib.sha256(raw).hexdigest() == 'c1e849af7dd297fbcd435ae049eac7b144dff2720bb547aabd986812e4e38658'
old = raw.decode()
text = old


def replace(before, after):
    global text
    assert text.count(before) == 1, before[:120]
    text = text.replace(before, after)


replace('import signal\n', 'import signal\nimport shutil\nimport io\n')
replace('import safe_algebra as safe\n', 'import safe_algebra as safe\nimport joint_ndu as joint\n')
replace("PINS = {}\n", "NDU_ROOT = Path('/home/qian-qi/work/wsp-safe79-train64-ndu-20261205-v1')\nNDU_RESULT_SHA = 'a08557127b4fac0558bf01df70d2c4232f2c848cbe2bc0a22be98ee4b5ebd935'\nNDU_PLAN_SHA = '87f6cbcd548195c86bcd6c8ab62ee7736ee9e3ae57b83aefdc96c54110e3a7a0'\nNDU_IMPLEMENTATION = '6fcf62b29e6d1e45a95af1aa83b261af86c12f76e78d83b472de6e06e14d6a6d'\nPRIOR_CANDIDATE_SHA = '325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747'\nOUTPUT_CAP = 128*1024**2\nFINAL_RESERVE = 16*1024**2\nPINS = {}\n")
a = text.index('def save(path, value, compressed=False):')
b = text.index('\n\ndef network_words', a)
text = text[:a] + '''def output_bytes():
    return sum(p.stat().st_size for p in (HERE/'output').iterdir() if p.is_file())


def save_bytes(path, raw, final=False):
    maximum = OUTPUT_CAP if final else OUTPUT_CAP-FINAL_RESERVE
    check(output_bytes()+len(raw) <= maximum,'reserved_evidence_cap')
    check(shutil.disk_usage(HERE).free >= len(raw)+64*1024**2,'filesystem_final_headroom')
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(path)


def save(path, value, compressed=False, final=False):
    raw = (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\\n').encode()
    if compressed:
        raw = gzip.compress(raw,compresslevel=4,mtime=0)
    return save_bytes(path,raw,final)
''' + text[b:]
replace('resource.setrlimit(resource.RLIMIT_CPU,(180,182))', 'resource.setrlimit(resource.RLIMIT_CPU,(360,380))')
replace("TimeoutError('fixed safe-action compiler budget')", "TimeoutError('fixed joint-safe compiler budget')")
replace('signal.setitimer(signal.ITIMER_REAL,240)', 'signal.setitimer(signal.ITIMER_REAL,420)')
replace("    plan = json.loads(plan_raw)\n", "    check(len(sys.argv)==2 and sha(plan_raw)==sys.argv[1],'explicit_execution_plan_pin')\n    plan = json.loads(plan_raw)\n    deadline = time.monotonic()+400\n")
replace("    check(plan['prerequisite_charge_audit_status'] == 'PASS','prior_charge_audit_complete')\n", "    check(plan['prerequisite_ndu_readback_status'] == 'PASS','prior_ndu_readback_complete')\n    check(shutil.disk_usage(HERE).free>=256*1024**2,'initial_disk_headroom')\n")
replace("'schema':'hepta.train64.safe-action-q-compiler.v1'", "'schema':'hepta.train64.joint-linear-ndu-safe-action-q-compiler.v1'")
replace("'new_model_calls':0,'new_draws':0,'optimizer_calls':0,'fresh64_accessed':False,", "'new_model_calls':0,'new_draws':0,'optimizer_calls':0,'fresh64_accessed':False,'blind256_accessed':False,")
a = text.index("        predecessor_raw = read(plan['prerequisite_charge_audit']['path'])")
b = text.index('        model_raw = read(', a)
text = text[:a] + '''        ndu_result_raw = read(NDU_ROOT/'output/RESULT.json')
        ndu_plan_raw = read(NDU_ROOT/'PLAN.json')
        check(sha(ndu_result_raw)==NDU_RESULT_SHA and sha(ndu_plan_raw)==NDU_PLAN_SHA,'prior_ndu_pinned_evidence')
        ndu_result = json.loads(ndu_result_raw)
        ndu_plan = json.loads(ndu_plan_raw)
        check(ndu_result['status']=='PASS' and ndu_result['inputs_and_compiled_sources_unchanged'] and
              ndu_result['native_invocations']==32 and ndu_result['aggregate']['augmented_states']==199931,
              'complete_prior_ndu_qualification_not_candidate_acceptance')
        check(ndu_plan['candidate_sha256']==PRIOR_CANDIDATE_SHA and
              ndu_plan['implementation_sha256']==ndu_result['implementation_sha256']==NDU_IMPLEMENTATION,
              'prior_ndu_source_and_candidate_identity')
        check(len(ndu_plan['cases'])==32,'complete_prior_ndu_cases')
''' + text[b:]
replace('        root_targets = []\n', '        root_targets = []\n        root_menus = []\n        augmented_total = 0\n        ndu_action_contexts = 0\n')
replace("            for position, world in enumerate(response['worlds']):\n", '''            case = ndu_plan['cases'][call_index]
            prior = ndu_result['cases'][case['label']]
            check(case['ordinals']==prior['ordinals']==call['ordinals'],'prior_ndu_pair_ordinals')
            audit_raw = read(case['prior_response_path'])
            old_request_raw = read(case['prior_request_path'])
            check(sha(audit_raw)==prior['prior_response_sha256'] and
                  sha(old_request_raw)==prior['prior_request_sha256'],'prior_linear_messages')
            audit = json.loads(audit_raw)
            old_request = json.loads(old_request_raw)
            check(old_request['original_json'].encode()==model_raw and
                  sha(old_request['candidate_json'].encode())==PRIOR_CANDIDATE_SHA and
                  sha(old_request['environment_reference_json'].encode())==REFERENCE_SHA,
                  'prior_candidate_only_used_for_evidence_binding')
            check(audit['request_sha256']==sha(old_request_raw) and audit['original_sha256']==MODEL_SHA and
                  audit['candidate_sha256']==PRIOR_CANDIDATE_SHA and
                  audit['environment_reference_sha256']==REFERENCE_SHA,'prior_linear_audit_binding')
            ndu_response_raw = read(NDU_ROOT/'output'/f"{case['label']}.response.json")
            check(sha(ndu_response_raw)==prior['response_sha256'] and len(ndu_response_raw)==prior['response_bytes'],
                  'actual_prior_ndu_response_bytes')
            ndu_response = json.loads(ndu_response_raw)
            check(ndu_response['quality']==prior['quality'] and ndu_response['request_sha256']==prior['request_sha256'] and
                  ndu_response['original_sha256']==MODEL_SHA and ndu_response['candidate_sha256']==PRIOR_CANDIDATE_SHA and
                  ndu_response['environment_reference_sha256']==REFERENCE_SHA and
                  ndu_response['source_identity']['implementation_sha256']==NDU_IMPLEMENTATION,
                  'actual_prior_ndu_response_binding')
            check(len(audit['worlds'])==len(ndu_response['quality']['worlds'])==2 and
                  ndu_response['quality']['complete_requested_cohort_evaluated'],'complete_prior_ndu_pair')
            for position, world in enumerate(response['worlds']):
''')
replace('                values = baseline_values(nodes)\n', '''                values = baseline_values(nodes)
                ndu_mask = joint.extract(audit['worlds'][position],ndu_response['quality']['worlds'][position],world,deadline)
                check(ndu_mask['native_states']==len(nodes),'joint_original_state_count')
                augmented_total += ndu_mask['augmented_states']
                ndu_action_contexts += ndu_mask['counts']['action_contexts']
''')
replace('                    choices = safe.safe_actions(node,advantages)\n', '''                    linear_choices = safe.safe_actions(node,advantages)
                    ndu_actions = ndu_mask['records'][local_index]['actions']
                    check(set(ndu_actions)=={str(a) for a in q_values},'complete_ndu_action_menu')
                    choices = tuple(a for a in linear_choices if ndu_actions[str(a)]['all_closed_costs_safe'])
                    check(node['baseline'] in choices,'original_action_joint_safe_identity')
''')
replace("                        'baseline_value':list(map(str,values[local_index]))})", "                        'baseline_value':list(map(str,values[local_index])),\n                        'linear_safe_actions':list(linear_choices),\n                        'ndu_costs':ndu_mask['records'][local_index]['costs'],\n                        'ndu_actions':ndu_actions})")
a = text.index('                    if local_index == 0:\n')
b = text.index('                safe_world_files.append', a)
text = text[:a] + '''                    if local_index == 0:
                        menu = []
                        for action in sorted(q_values):
                            lin = advantages[action]
                            ndu_values = tuple(Q(v) for v in ndu_actions[str(action)]['at_zero'])
                            reasons = []
                            if action==node['baseline']:reasons.append('OLD_ACTION_NO_STRICT_PROGRESS')
                            if action not in linear_choices:reasons.append('LINEAR_NOT_CERTIFIED_NONNEGATIVE')
                            if not ndu_actions[str(action)]['all_closed_costs_safe']:reasons.append('NDU_NOT_CERTIFIED_AT_ALL_CLOSED_COSTS')
                            if action not in safe.Q_ACTIONS and action!=node['terminal']:reasons.append('IMMUTABLE_TERMINAL_NOT_NATIVE_WINNER')
                            if lin[0]<=0:reasons.append('LINEAR_ROOT_NOT_STRICT_POSITIVE')
                            if ndu_values[0]<=0:reasons.append('NDU_C0_ROOT_NOT_STRICT_POSITIVE')
                            menu.append({'action':action,'linear_advantage':list(map(str,lin)),
                                         'ndu_advantage_at_c0':list(map(str,ndu_values)),
                                         'ndu_all_costs':ndu_actions[str(action)],
                                         'joint_score':str(min(lin[0],ndu_values[0])),
                                         'eligible':not reasons,'exclusion_reasons':reasons})
                            if not reasons:
                                root_targets.append({'ordinal':ordinal,'state':sid,'action':action,
                                    'advantage_lower':str(min(lin[0],ndu_values[0])),
                                    'linear_advantage_lower':str(lin[0]),'ndu_c0_advantage_lower':str(ndu_values[0]),
                                    'legal':node['legal']})
                        root_menus.append({'ordinal':ordinal,'state':sid,'baseline':node['baseline'],'actions':menu})
''' + text[b:]
replace("'states':world_records},True))", "'states':world_records,'ndu_coverage':{k:v for k,v in ndu_mask.items() if k!='records'}},True))")
replace("                                         'baseline_root_value':list(map(str,values[0]))})", "                                         'baseline_root_value':list(map(str,values[0])),\n                                         'ndu_original_root_value':ndu_mask['original_ndu_root_value'],\n                                         'augmented_states':ndu_mask['augmented_states'],\n                                         'ndu_action_advantage_table_sha256':ndu_mask['advantage_table_sha256']})")
replace("check(len(state_locations)==29215 and len(report['worlds'])==64,'full_safe_enumeration')", "check(len(state_locations)==29215 and len(report['worlds'])==64 and augmented_total==199931,'full_joint_safe_enumeration')")
replace("        report.update(states=len(state_locations),safe_action_count=safe_count,unsafe_action_count=unsafe_count,", "        menus_pin = save(out/'ALL_ROOT_ACTION_MENUS.json',{'roots':root_menus,'target_selection':plan['target_selection'],'optimizer_calls_before':0})\n        report.update(root_menus=menus_pin,augmented_states=augmented_total,ndu_action_contexts=ndu_action_contexts,\n                      states=len(state_locations),safe_action_count=safe_count,uncertified_action_count=unsafe_count,")
replace("            report['status'] = 'NO_CERTIFIED_POSITIVE_ROOT_TARGET'", "            report['status'] = 'NO_CERTIFIED_STRICT_JOINT_ROOT_TARGET'")
replace("        report['guaranteed_mean_gain_if_qualified'] = str(Q(target['advantage_lower'])/64)", "        report['guaranteed_joint_minimum_mean_gain_if_qualified'] = str(Q(target['advantage_lower'])/64)\n        report['guaranteed_linear_mean_gain_if_qualified'] = str(Q(target['linear_advantage_lower'])/64)\n        report['guaranteed_ndu_c0_mean_gain_if_qualified'] = str(Q(target['ndu_c0_advantage_lower'])/64)")
a = text.index("        with (out/'HIDDEN.f64le').open('xb') as stream:")
b = text.index('        description_pin = ', a)
text = text[:a] + '''        payload = array('d',hidden_words)
        if sys.byteorder != 'little':
            payload.byteswap()
        save_bytes(out/'HIDDEN.f64le',payload.tobytes())
''' + text[b:]
replace("'safe_actions':safe_world_files,'descriptions':description_pin", "'safe_actions':safe_world_files,'all_root_menus':menus_pin,'descriptions':description_pin")
a = text.index("        with (out/'NUMERICAL_LP.npz').open('xb') as stream:")
b = text.index('        options = ', a)
text = text[:a] + '''        buffer = io.BytesIO()
        np.savez_compressed(buffer,data=matrix.data,indices=matrix.indices,indptr=matrix.indptr,
                            shape=np.asarray(matrix.shape),b=rhs,c=objective,lower=lower,upper=upper)
        save_bytes(out/'NUMERICAL_LP.npz',buffer.getvalue())
''' + text[b:]
replace("            for path in PINS:\n                read(path)\n            report['inputs_unchanged']", "            for path in PINS:\n                read(path)\n            check((HERE/'PLAN.json').read_bytes()==plan_raw,'execution_plan_unchanged')\n            report['inputs_unchanged']")
replace("        receipt = save(out/'RESULT.json',report)", "        report['retained_evidence_bytes_before_result'] = output_bytes()\n        report['evidence_cap_bytes'] = OUTPUT_CAP\n        receipt = save(out/'RESULT.json',report,final=True)")
compile(text, 'compile_once.py', 'exec')
(HERE/'compile_once.py').write_text(text)
(HERE/'COMPILER_DERIVATION.patch').write_text(''.join(difflib.unified_diff(
    old.splitlines(True), text.splitlines(True), fromfile='prior_compile_once.py', tofile='compile_once.py')))
print(hashlib.sha256(text.encode()).hexdigest(), len(text.encode()))

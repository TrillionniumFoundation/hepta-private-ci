"""Derive a separately sealed experiment; preserve the original experiment source."""
from pathlib import Path
import difflib
import json

root = Path(__file__).resolve().parent
original = Path('/tmp/wsp-safe-q79-blind256-download-20261205/evidence/runner.py').read_text()
s = original


def replace(old, new):
    global s
    assert s.count(old) == 1, (old[:80], s.count(old))
    s = s.replace(old, new)


replace('import statistics as stats', 'import statistics as stats\nimport independent_ndu as ndu\nimport model_guard')
a = s.index('MODELS={\n')
b = s.index('\nNAMESPACE=', a)
s = s[:a] + """NDU_READER=Path('/home/qian-qi/work/wsp-fit53-reference-ndu-20261205-v3')
NDU_BINARY=NDU_READER/'target/release/fit53-fixed-reference-ndu-reader'
NDU_IMPL='6fcf62b29e6d1e45a95af1aa83b261af86c12f76e78d83b472de6e06e14d6a6d'
MODEL_DEFINITION=json.loads((HERE/'inputs/FROZEN_MODELS.json').read_bytes())
MODELS={label:(MODEL_DEFINITION['candidates'][label]['path'],MODEL_DEFINITION['candidates'][label]['sha256']) for label in stats.LABELS}""" + s[b:]
replace("NAMESPACE='hepta-safe-q79-blind256-20261204/v1'", "NAMESPACE='hepta-joint-q91-blind256-20261205/v1'")
replace('CAP=512*1024**2', 'CAP=2*1024**3')
replace("    os.umask(0o077)\n    built_path=", "    os.umask(0o077)\n    assert MODEL_DEFINITION['status']=='FROZEN_BEFORE_NEW_ENTROPY'\n    assert MODELS['joint_q91'][1]=='1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead'\n    assert MODELS['linear_q79'][1]=='325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747'\n    built_path=")
replace("    for label,(path,digest) in MODELS.items():", """    ndu_manifest_path=NDU_READER/'COMPILED_SOURCE_MANIFEST_V3.json'
    assert pin(ndu_manifest_path)['sha256']=='aafc6ced73ca7f188530164a51dbde70d9ef5f6af61f8f38128546358053312b'
    assert pin(NDU_BINARY)['sha256']=='30f2a4bc91f68b8d819489cd92bbb3014f84fd864849e5e9dbdb7cf81028729b'
    inputs.extend((pin(ndu_manifest_path),pin(NDU_BINARY),pin(HERE/'inputs/FROZEN_MODELS.json')))
    for rel,expected in sorted(json.loads(ndu_manifest_path.read_bytes()).items()):
        observed=pin(NDU_READER/rel)
        assert observed['bytes']==expected['bytes'] and observed['sha256']==expected['sha256']
        inputs.append(observed)
    for e in MODEL_DEFINITION['qualification_pins']:
        observed=pin(Path(e['path']));assert observed==e;inputs.append(observed)
    parameter_admission={}
    for label,(path,digest) in MODELS.items():""")
replace("        p=Path(path);a=pin(p);assert a['sha256']==digest and protected(p.read_bytes())==protected(original)",
        "        p=Path(path);a=pin(p);assert a['sha256']==digest\n        parameter_admission[label]=model_guard.admit(original,p.read_bytes())\n        assert protected(p.read_bytes())==protected(original)")
replace("    for i in range(64):\n", """    old256_path=HERE/'inputs/previous_exposed256.json'
    assert pin(old256_path)['sha256']=='bf3dbaa6baa3a323d7542f3acdbbdead139dfabbefaa0b720b6151fbad3cd604'
    old256=json.loads(old256_path.read_bytes());assert len(old256['worlds'])==256
    inputs.append(pin(old256_path))
    for w in old256['worlds']:
        h=sampler.schedule_hash(w['public']);assert h==w['schedule13_sha256'] and h not in known;known.add(h)
    for i in range(64):
""")
replace("'CONTROL_RESULT.json','controls.py')", "'CONTROL_RESULT.json','controls.py','independent_ndu.py','model_guard.py')")
replace("'inputs':inputs,'sources':sources,'models':MODELS,'model_order':list(stats.LABELS),", "'inputs':inputs,'sources':sources,'models':MODELS,'model_order':list(stats.LABELS),'parameter_admission':parameter_admission,")
replace("'hepta.safe-q79.blind256.execution-plan.v1'", "'hepta.joint-q91.blind256.execution-plan.v1'")
replace("'worlds_per_domain':COUNT,'feature_calls':128,'policy_calls':384,'namespace':NAMESPACE,", "'worlds_per_domain':COUNT,'feature_calls':128,'policy_calls':512,'ndu_calls':512,'namespace':NAMESPACE,")
replace("'new_fits':0,'candidate_selection':False,'minimum_free_bytes':1024**3,'evidence_cap_bytes':CAP,\n          'parent_cpu_seconds':420,'wall_seconds':480,'parent_memory_bytes':2*1024**3}", "'new_fits':0,'candidate_selection':False,'minimum_free_bytes':4*1024**3,'evidence_cap_bytes':CAP,\n          'parent_cpu_seconds':1200,'wall_seconds':1500,'parent_memory_bytes':2*1024**3}")
replace("    assert len({e['path'] for e in inputs+sources})==len(inputs)+len(sources)", "    assert len(known)==17396\n    assert len({e['path'] for e in inputs+sources})==len(inputs)+len(sources)")
replace("'hepta.safe-q79.blind256.schedules.v1'", "'hepta.joint-q91.blind256.schedules.v1'")
replace("    assert used+64*1024**2<CAP and shutil.disk_usage(HERE).free>64*1024**2", "    assert used+128*1024**2<CAP and shutil.disk_usage(HERE).free>128*1024**2")
replace("        result['feature_calls' if binary==FBINARY else 'policy_calls']+=1", "        result['feature_calls' if binary==FBINARY else 'ndu_calls' if binary==NDU_BINARY else 'policy_calls']+=1")
replace("    record={'request':qr,", "    record={'kind':'feature' if binary==FBINARY else 'ndu' if binary==NDU_BINARY else 'linear','request':qr,")
replace("    assert response['request_sha256']==sha(raw)", "    assert response['request_sha256']==sha(raw) and response['profile']==request['profile']")
replace("    assert len(response['worlds'])==len(response['quality']['worlds'])==2\n    for flag in ('artifacts_published','production_eligible','effect_authorized','incumbent_adoption','actual_priced_net_claimed'):assert not response[flag]", "    assert len(response['quality']['worlds'])==2\n    if binary!=NDU_BINARY:\n        assert len(response['worlds'])==2 and not response['artifacts_published']\n    for flag in ('production_eligible','effect_authorized','incumbent_adoption','actual_priced_net_claimed'):assert not response[flag]")
replace("    if binary!=NDU_BINARY:\n        assert len(response['worlds'])==2 and not response['artifacts_published']", "    if binary!=NDU_BINARY:\n        assert len(response['worlds'])==2 and not response['artifacts_published']\n    else:\n        q=response['quality']\n        assert q['worlds_requested']==q['worlds_checked']==2\n        assert q['full_requested_cohort_qualified']==q['accepted']")
replace("    return {'native':quality,'independent_gain':stats.band(*delta[0]),", "    return {'states':len(world['rows']),'native':quality,'independent_gain':stats.band(*delta[0]),")
replace("'entropy':entropy_pin,'schedules':pin(HERE/'draw/SCHEDULES.json'),'feature_calls':0,'policy_calls':0}", "'entropy':entropy_pin,'schedules':pin(HERE/'draw/SCHEDULES.json'),'feature_calls':0,'policy_calls':0,'ndu_calls':0}")
replace('resource.setrlimit(resource.RLIMIT_CPU,(420,424))', 'resource.setrlimit(resource.RLIMIT_CPU,(1200,1230))')
replace('signal.setitimer(signal.ITIMER_REAL,480)', 'signal.setitimer(signal.ITIMER_REAL,1500)')
replace('deadline=start+480', 'deadline=start+1500;ndu_deadline=time.monotonic()+1500')
replace("'hepta.safe-q79.blind256.native-result.v1'", "'hepta.joint-q91.blind256.native-result.v1'")
replace("'draw_binding':binding,'feature_calls':0,'policy_calls':0,'optimizer_calls':0", "'draw_binding':binding,'feature_calls':0,'policy_calls':0,'ndu_calls':0,'optimizer_calls':0")
replace("                for pos,w in enumerate(public):\n                    records[pos]['models'][label]=check_world(response['worlds'][pos],response['quality']['worlds'][pos],features['worlds'][pos],w,networks[label],nodes[pos],baselines[pos])", """                nrequest={**request,'profile':'hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1',
                          'expected_implementation_sha256':NDU_IMPL}
                nresponse=do_call(NDU_BINARY,nrequest,out/f'{first:03d}_{label}_ndu',result,deadline)
                pair_bands=[];pair_all=True
                for pos,w in enumerate(public):
                    linear=check_world(response['worlds'][pos],response['quality']['worlds'][pos],features['worlds'][pos],w,networks[label],nodes[pos],baselines[pos])
                    nquality=nresponse['quality']['worlds'][pos]
                    nverified,ngain=ndu.evaluate(response['worlds'][pos],nquality,ndu_deadline)
                    assert nquality['public_sha256']==w['public_sha256']
                    signs=nverified['all_augmented_states']
                    nrecord={'states':nverified['augmented_states'],'native':nquality,'independent':nverified,
                             'independent_gain':stats.band(*ngain),'changed_actions':linear['changed_actions'],
                             'negative_states':signs['strict_negative'],'unresolved_states':signs['unresolved'],
                             'all_state_retention':signs['all_nonnegative']}
                    records[pos]['models'][label]={'linear':linear,'ndu':nrecord}
                    pair_bands.append(ngain);pair_all=pair_all and signs['all_nonnegative']
                pair_mean=tuple(sum(v[j] for v in pair_bands)/2 for j in (0,1))
                assert ndu.exact_band(nresponse['quality']['uniform_cohort_mean_cost_only_ndu_gain'])==pair_mean
                assert nresponse['quality']['all_augmented_state_cost_only_ndu_noninferiority']==pair_all
                assert nresponse['quality']['accepted']==(pair_all and pair_mean[0]>0)""")
replace("        assert result['feature_calls']==128 and result['policy_calls']==384 and len(result['worlds'])==256", "        assert result['feature_calls']==128 and result['policy_calls']==512 and result['ndu_calls']==512 and len(result['worlds'])==256")
replace("            for p in PINS:read(Path(p))", "            assert (HERE/'EXECUTION_PLAN.json').read_bytes()==raw\n            for p in PINS:read(Path(p))")
replace("'wall_seconds':result['wall_seconds'],'statistics':result.get('statistics'),'error':result.get('error')", "'ndu_calls':result['ndu_calls'],'wall_seconds':result['wall_seconds'],'statistics':result.get('statistics'),'error':result.get('error')")
(root/'runner.py').write_text(s)
(root/'RUNNER_DERIVATION.patch').write_text(''.join(difflib.unified_diff(original.splitlines(True),s.splitlines(True),fromfile='frozen_blind256_runner.py',tofile='joint_blind256_runner.py')))
print(json.dumps({'status':'DERIVED_NOT_EXECUTED','lines':len(s.splitlines()),'model_calls':0,'optimizer_calls':0,'entropy_calls':0}))

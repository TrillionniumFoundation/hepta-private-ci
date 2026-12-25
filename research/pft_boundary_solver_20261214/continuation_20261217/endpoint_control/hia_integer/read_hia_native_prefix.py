import hashlib,json,pathlib
ROOT=pathlib.Path('/tmp/pft_shared_control_20261217')
raw=(ROOT/'hia_measurements_partial.txt').read_bytes()
text=raw.decode('utf-8')
workload_bytes=(ROOT/'hia_integer_workload.json').read_bytes()
workload=json.loads(workload_bytes)
cases=workload['cases']
assert len(cases)==304 and workload['warmup_iterations']==0 and workload['repetitions']==1
pos=text.index('"native_runs":')+len('"native_runs":')
runs,end=json.JSONDecoder().raw_decode(text,pos)
assert set(runs)=={'baseline','candidate'}
native='1e3edacc4bcf972818c3a02abe3314cf97396cdd2e73f16f91f157286c221b7c'
q=1<<24
normal=[(i,c) for i,c in enumerate(cases) if c['expected']['status']=='returned']
traps=[(i,c) for i,c in enumerate(cases) if c['expected']['status']=='trapped']
assert len(normal)==301 and len(traps)==3
for i,c in normal:
    x,=c['arguments']
    assert type(x) is int and 0<=x<=3*q
    assert c['function']=='endpoint_integer'
    assert c['expected']['values']==[2*x+q//4]
for i,c in traps:
    x,=c['arguments']
    assert type(x) is int and x>3*q
    assert c['function']=='endpoint_integer'
arms={}
for name,arm in runs.items():
    n=arm['normal']; r=n['report']; observations=r['observations']
    assert n['started'] and n['termination_confirmed'] and n['returncode']==0
    assert r['artifact_sha256']==native and r['complete']
    assert r['completed_cases']==r['planned_cases']==r['measured_calls']==301
    assert r['warmup']==0 and r['repetitions']==1 and len(observations)==301
    for (_,case),observed in zip(normal,observations):
        assert observed['status']=='returned'
        assert observed['mismatch'] is False
        assert observed['values']==case['expected']['values']
    total=sum(int(o['elapsed_ns']) for o in observations)
    assert total==int(r['total_native_ns'])==int(arm['total_native_ns'])
    assert [t['index'] for t in arm['traps']]==[i for i,c in traps]
    for t in arm['traps']:
        assert t['started'] and t['termination_confirmed']
        assert t['returncode']==-6 and t['status']=='trapped'
        assert t['report'] is None
    arms[name]={'native_sha256':native,'normal_cases':301,'normal_value_mismatches':0,
                'expected_abort_traps':3,'trap_returncode':-6,
                'normal_ffi_sum_ns':total,'warmup_iterations':0,'repetitions':1,
                'normal_process_wall_ns':int(n['wall_ns']),
                'trap_process_wall_ns':[int(t['wall_ns']) for t in arm['traps']]}
extract=text[pos:end].encode('utf-8')
(ROOT/'hia_native_runs_extract.json').write_bytes(extract)
receipt={'schema':'pft.hia-integer.root-prefix-readback.v1',
 'kind':'independent readback of already executed native observations; no rerun',
 'original_evaluation_job':'1a287a7f5a0-774e-45ce',
 'original_request_sha256':'a917a5e7df4a33719b7523d900232f2ef30221a761e93ff12e191ad9b59429bc',
 'workload_git_blob':'18c596856178db20c382d714eb8c160fea3d552d',
 'workload_bytes':len(workload_bytes),'workload_sha256':hashlib.sha256(workload_bytes).hexdigest(),
 'measurement_prefix_bytes':len(raw),'measurement_prefix_sha256':hashlib.sha256(raw).hexdigest(),
 'native_runs_source_character_span':[pos,end],
 'native_runs_extract_bytes':len(extract),'native_runs_extract_sha256':hashlib.sha256(extract).hexdigest(),
 'both_arms_same_native_bytes':True,'artifact_bytes_each':13720,
 'selected_metric':'artifact_bytes','outcome':'unchanged','adopted':False,
 'arms':arms,'frozen_integer_formula':'Q24 raw output=2*X+2^22 for 0<=X<=3*2^24; otherwise abort',
 'complete_measurement_artifact_sha256_verified':False,
 'fractional_multiplication_or_rounding_exercised':False,
 'complete_training_cost_or_speedup_established':False,
 'limitation':'The complete native_runs JSON is contained in a recovered prefix. The full original measurement/cost artifacts are not yet completely recovered or hash verified.'}
(ROOT/'hia_root_native_readback.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt))


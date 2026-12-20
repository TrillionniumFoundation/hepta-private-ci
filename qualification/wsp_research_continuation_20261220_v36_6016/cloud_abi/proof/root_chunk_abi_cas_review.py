"""Verify retained normal preparation/readbacks. No target imports or remote writes."""
from pathlib import Path
import base64, hashlib, json, time
R = Path('/workspace/scratch/601614ff46a5/research_resume21/colab_control')
P = R / 'private_chunk_stage_abi_control_release_preparation_v1'
E = R / 'private_chunk_stage_abi_control_release_execution_v1'
Q = R / 'private_chunk_stage_abi_compat_preparation_v2'
t = time.process_time()
def sha(b): return hashlib.sha256(b).hexdigest()
def read(p): return json.loads(p.read_bytes())
def original(p):
    result = read(p)
    assert result['status'] == 'fulfilled'
    value = result['value']
    assert not value.get('isError')
    payload = json.loads(value['content'][0]['text'])
    assert not payload.get('truncated')
    for f in payload['files']:
        b = f['text'].encode('utf-8')
        assert f['eof'] and len(b) == f['size'] and sha(b) == f['sha256']
    return payload['files']
request_bytes = (P/'NATIVE_PUBLICATION_REQUEST_FOR_REVIEW.json').read_bytes()
assert len(request_bytes) == 26147 and sha(request_bytes) == '9c0b1011f28e369808912b25018d3ec4a4d42d03df389b1b1cc3ab0eb041f2f0'
request = json.loads(request_bytes)
candidate = (P/'CANDIDATE_RELEASE_MAP.json').read_bytes()
base = (P/'BASE_RELEASE_MAP.json').read_bytes()
assert len(candidate) == 19465 and sha(candidate) == 'f21a77fe04f205897b59ae18de266b5b238c51f8d33f80b89990f7673801dce2'
assert len(base) == 19457 and sha(base) == 'e677b2f18d1cb9a95f8cafd802b69324d00bc1d97278cc890371734863dcca71'
assert base64.b64decode(request['data_base64'], validate=True) == candidate
assert request['host'] == 'rog' and request['path'] == '/home/qian-qi/.config/hepta-colab/release-map.json'
old, new = json.loads(base), json.loads(candidate)
assert {k:v for k,v in old.items() if k != 'control'} == {k:v for k,v in new.items() if k != 'control'}
assert len(old['job_registry']['releases']) == 10
assert {k for k in old['control'] if old['control'][k] != new['control'][k]} == {'directory','label','files','sha256'}
assert {k for k in old['control']['files'] if old['control']['files'][k] != new['control']['files'][k]} == {'stage_registered_runner.py'}
fresh = original(E/'FRESH_PREPARED_AND_NATIVE_CONFIGURATION_ORIGINAL.json')
by_path = {f['path']:f for f in fresh}
registry = by_path[request['path']]
assert registry['text'].encode() == base and registry['version'] == request['expected_version']
prepared_raw = (E/'PREPARED_RESULT.json').read_bytes()
assert len(prepared_raw) == 5493 and sha(prepared_raw) == '90fdae1d217c8fee75597e0eefd4522d50db77c0d5a7af81b2db0a0f527602b3'
assert sum(f['text'].encode() == prepared_raw for f in fresh) == 1
prepared = json.loads(prepared_raw)
assert prepared['status'] == 'PREPARED_NOT_REGISTERED'
assert prepared['registry_writes'] == prepared['scientific_executions'] == prepared['SDK_imports'] == 0
assert prepared['full_original_release_validator_passed']
assert prepared['candidate_registry_sha256'] == sha(candidate)
assert prepared['control_closure_sha256'] == new['control']['sha256']
assert prepared['registry_before_sha256'] == prepared['registry_after_sha256'] == sha(base)
sources = {}
total = 0
for path in sorted(E.glob('RELEASE_NATIVE_FULL_READBACK_*.json')):
    for f in original(path):
        name = Path(f['path']).name
        assert name not in sources and f['path'] == new['control']['directory'] + '/' + name
        b = f['text'].encode()
        assert b == (E/'actual_release_readback'/name).read_bytes() == (Q/'source'/name).read_bytes()
        assert sha(b) == new['control']['files'][name]
        sources[name] = {'bytes':len(b), 'sha256':sha(b)}
        total += len(b)
assert len(sources) == 17 and total == 354076
assert sources == {f['name']:{'bytes':f['bytes'],'sha256':f['sha256']} for f in prepared['copied']}
qualification = read(R/'private_chunk_stage_abi_functional_execution_v2/SAVED_RESULT_ACCEPTANCE.json')
assert prepared['qualification']['case_count'] == 5
out = {
    'schema':'hepta.root.chunk-abi-native-cas-admission.v1',
    'request_bytes':len(request_bytes), 'request_sha256':sha(request_bytes),
    'candidate_bytes':len(candidate), 'candidate_sha256':sha(candidate),
    'prepared_sha256':sha(prepared_raw), 'normal_prepared_status':prepared['status'],
    'normal_source_full_readback_count':17, 'normal_source_full_readback_bytes':total,
    'all_sources_equal_qualified_v2':True, 'only_control_changed':True,
    'unchanged_job_descriptors':10, 'fresh_native_expected_version_equal':True,
    'admitted_action':'one original normal h.binary_write request with unchanged expected_version',
    'unknown_scientific_execute_replay_allowed':False,
    'after_action':'retain actual CAS result; full native registry readback; freeze and use normal verify-registered before stage inspection',
    'remote_writes_by_this_review':0, 'target_imports':0, 'cpu_seconds':time.process_time()-t
}
with (R/'ROOT_CHUNK_ABI_NATIVE_CAS_ADMISSION.json').open('x') as f:
    json.dump(out,f,indent=2,sort_keys=True); f.write('\n')
print(json.dumps(out,ensure_ascii=False))

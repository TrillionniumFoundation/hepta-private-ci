"""Static source/byte review only. Never import or execute the scientific compiler."""
from pathlib import Path
import ast, hashlib, json, time, zipfile
R=Path('/workspace/scratch/601614ff46a5/research_resume21')
P=R/'q147_common_compile_preparation_v1'
t=time.process_time()
def sha(b): return hashlib.sha256(b).hexdigest()
def read(p): return json.loads(p.read_bytes())
def check(path,pin):
    b=path.read_bytes()
    assert len(b)==pin['bytes'] and sha(b)==pin['sha256']
    return b
ready=read(P/'READY_FOR_REVIEW.json')
protocol_raw=check(P/'PROTOCOL_FROZEN.json',ready['protocol'])
assert sha(protocol_raw)=='aec32c81a007527c84c1f239de873da597aa5032d743207ecadbbfca3aaa0cab'
protocol=json.loads(protocol_raw)
assert protocol['all_venues_combined_scientific_executions']==protocol['maximum_common_compilations']==1
for key in ('maximum_training_updates','maximum_candidates','solver_calls','Actor_calls','DP_calls'):
    assert protocol[key]==0
assert protocol['automatic_retry'] is False and protocol['read_Fresh6_or_new_worlds'] is False
assert protocol['matrix_shape']==[13165,147]
assert protocol['constant_comparisons_old_new']==[11094,6022] and protocol['fixed_B_trust_rows']==16404
assert ready['source_files']==protocol['source_files']
for pin in ready['source_files']:
    b=check(P/'source'/pin['name'],pin)
    if pin['name'].endswith('.py'): ast.parse(b)
entry=check(P/'colab_entry.py',ready['entry']);ast.parse(entry)
assert sha(entry)=='cf5e062ef5ca94032fe3733446bed3984c9d9789846bc93150eaa8f0a0c62dc9'
inputs=Path(ready['input_directory'])
assert {p.name for p in inputs.iterdir()}=={row['name'] for row in ready['all_private_inputs']}
total=0
for pin in ready['all_private_inputs']:
    b=check(inputs/pin['name'],pin);total+=len(b)
    assert len(b)<=4194304
assert len(ready['all_private_inputs'])==13 and total==8011250<=8388608
assert (inputs/'PROTOCOL_FROZEN.json').read_bytes()==protocol_raw
bundle=check(inputs/'SOURCE_BUNDLE.zip',ready['source_bundle'])
assert (P/'SOURCE_BUNDLE.zip').exists() is False or (P/'SOURCE_BUNDLE.zip').read_bytes()==bundle
with zipfile.ZipFile(inputs/'SOURCE_BUNDLE.zip') as z:
    expected={row['name'] for row in ready['source_files']}|{'SOURCE_MANIFEST.json'}
    assert len(z.namelist())==len(expected) and set(z.namelist())==expected
    for pin in ready['source_files']:
        assert z.read(pin['name'])==(P/'source'/pin['name']).read_bytes()
    assert json.loads(z.read('SOURCE_MANIFEST.json'))['files']==ready['source_files']
original=(R/'q147_matched_adam_preparation_v1/source/compile_same_q147_rows.py').read_text()
assert sha(original.encode())=='ebfa4bf30d6b238fc978633387558f19f6844d24de9b768d4bee17a1690a524f'
expected=original.replace('old_cache, trust_min = [], F(1)','old_cache, old_trust_d, trust_min = [], [], F(1)')
expected=expected.replace('old_cache.append((mid, err))','old_cache.append((mid, err))\n        old_trust_d.append(d)')
expected=expected.replace('"old_fixed_cache": old_cache, "new_rows": new_rows, "groups": groups,',
    '"old_fixed_cache": old_cache, "old_trust_d_exact": old_trust_d,\n            "old_centers": centers, "parent_words": parent_a,\n            "new_rows": new_rows, "groups": groups,')
assert expected==(P/'source/compile_same_q147_rows.py').read_text()
assert len(protocol['artifact_names'])==16 and protocol['collect_max_bytes']==33554432
result={
    'schema':'hepta.root.q147-common-compile-source-admission.v1',
    'protocol_sha256':sha(protocol_raw),'entry_sha256':sha(entry),
    'source_files_verified':len(ready['source_files']),'private_inputs_verified':13,
    'private_input_bytes':total,'input_cap_bytes':8388608,
    'previous_reviewed_compiler_logic_unchanged_except_retained_intermediates':True,
    'all_constraints_retained':{'Q_active':13165,'old_constant':11094,'new_constant':6022,'fixed_B_trust':16404},
    'bounded_execution_admitted':'one same scientific key across all venues; normal admitted resource/transfer wrapper required',
    'preferred_venue':'HeptaRuntime Colab; existing cloud unknown jobs are not replayed',
    'resource_contract':protocol['resource'],
    'new_training_native_candidate_Actor_DP_calls_admitted':0,
    'downstream_actual_package_bytes_still_required':True,
    'new_scientific_calls_by_this_review':0,'cpu_seconds':time.process_time()-t,
}
with (R/'ROOT_Q147_COMMON_COMPILE_ADMISSION.json').open('x') as f:
    json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(result,sort_keys=True))

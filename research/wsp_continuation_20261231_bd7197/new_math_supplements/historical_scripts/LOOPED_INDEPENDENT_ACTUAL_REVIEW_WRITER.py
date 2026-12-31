from pathlib import Path
from datetime import datetime,timezone
import ast,hashlib,json
from collections import deque
p=Path('/tmp/wsp-bd7197-root-recovery/looped_wsp_reproduction')
def sha(b):return hashlib.sha256(b).hexdigest()
def rd(name):return json.loads((p/name).read_text())
def bind(name):
 b=(p/name).read_bytes();return dict(path=name,bytes=len(b),sha256=sha(b))
protocol=rd('PROTOCOL.json');result=rd('RESULT.json');cases=rd('INPUTS.json')['cases']
manifest=rd('OFFICIAL_SOURCE_MANIFEST.json');dispatch=rd('EXTERNAL_DISPATCH_INTENT.json');external=rd('EXTERNAL_TERMINAL_OBSERVATION.json')
prior=rd('INDEPENDENT_SOURCE_REVIEW.json')
assert protocol['source_sha256']==sha((p/'reproduce.py').read_bytes())
assert protocol['inputs']['sha256']==sha((p/'INPUTS.json').read_bytes())
assert protocol['source_manifest_sha256']==sha((p/'OFFICIAL_SOURCE_MANIFEST.json').read_bytes())
for name,digest in dispatch['fixed_files'].items():assert sha((p/name).read_bytes())==digest
for item in manifest['files']:
 b=(p/'official'/item['path']).read_bytes()
 assert len(b)==item['bytes'] and sha(b)==item['sha256']
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==item['git_blob']
assert external['exit_code']==external['actual_result']['exit_code']==0
assert external['session_closed'] and external['source_was_dispatched_once']
assert json.loads(external['actual_result']['output'])=={k:v for k,v in result.items() if k!='rows'}
assert result['status']=='COMPLETE' and result['schema']==protocol['schema']
assert result['official_commit']==manifest['commit']==protocol['commit']
assert result['forwards_started']==result['forwards_returned']==protocol['forward_budget']==49
assert len(result['rows'])==len(cases)==16 and result['edited_stored_values']==1
for name in ['restored_output_equal','restored_logits_equal','official_files_unchanged','resident_bytes_restored']:
 assert result[name] is True
for name in ['gradient_steps','fitting','seed_draws','new_HCSN_states']:assert result[name]==0
assert result['elapsed_seconds']<protocol['wall_seconds']==30
assert result['peak_rss_bytes']<protocol['address_space_bytes']==536870912
ledger=[json.loads(line) for line in (p/'CALLS.jsonl').read_text().splitlines()]
expected=[]
for i in range(16):
 for arm in protocol['arms']:expected.append((i,arm))
expected.append((0,'restored'));assert len(ledger)==2*len(expected)==98
for ordinal,(case,arm) in enumerate(expected,1):
 for offset,event in enumerate(('started','returned')):
  assert ledger[2*(ordinal-1)+offset]==dict(event=event,ordinal=ordinal,case=case,arm=arm)
namespace=dict(deque=deque)
for file,function in [('reproduce.py','bfs'),('official/weights/run.py','maze_check')]:
 node=next(n for n in ast.parse((p/file).read_text()).body if isinstance(n,ast.FunctionDef) and n.name==function)
 exec(compile(ast.Module(body=[node],type_ignores=[]),str(p/file),'exec'),namespace)
recomputed={a:dict(exact=0,valid=0,shortest=0,canonical=0,input_unchanged=0) for a in protocol['arms']}
for i,(row,c) in enumerate(zip(result['rows'],cases)):
 assert (row['index'],row['mask'],row['distance'])==(i,c['mask'],c['distance'])
 assert namespace['bfs'](c['input'].splitlines())==dict(expected=c['expected'],distance=c['distance'])
 assert set(row['arms'])==set(protocol['arms'])
 for arm,entry in row['arms'].items():
  output=entry['output'];exact=output==c['expected'].replace('\n','')
  assert entry['exact_shortest_match']==exact
  assert len(entry['logits_sha256'])==64 and all(ch in '0123456789abcdef' for ch in entry['logits_sha256'])
  valid,shortest,canonical=namespace['maze_check'](c['input'].replace('\n',''),output,5)
  for name,value in [('exact',exact),('valid',valid),('shortest',shortest),('canonical',canonical),('input_unchanged',output==c['input'].replace('\n',''))]:
   recomputed[arm][name]+=int(value)
assert {a:v['exact'] for a,v in recomputed.items()}==result['counts']

review=dict(schema='hepta.wsp.looped-maze-independent-actual-review.v1',
utc=datetime.now(timezone.utc).isoformat(),reviewer='shadow_resume',review_pass=True,
source_review_sha256=sha((p/'INDEPENDENT_SOURCE_REVIEW.json').read_bytes()),
source_identity_pass=True,official_six_files_sha256_and_git_blob_identity_pass=True,
external_exit_code=0,external_summary_exactly_matches_result=True,
ledger_entries=98,ledger_returned_calls=49,ledger_order_and_arm_identity_pass=True,
recomputed_pure_output_metrics=recomputed,input_expected_bfs_verified_cases=16,
official_function_used='maze_check only; AST-extracted pure checker, no module import',
resident_restoration=dict(runtime_hard_checks_pass=True,edited_stored_scalar_count=1,
restored_output_equal=result['restored_output_equal'],restored_logits_hash_equal=result['restored_logits_equal'],
resident_bytes_restored=result['resident_bytes_restored'],official_files_current_bytes_unchanged=True,
coverage='post-edit restoration replay on frozen case0; all resident out.W stored bytes checked by runner',
raw_logits_saved=False,reviewer_recomputed_logits=False),
resources=dict(scientific_elapsed_seconds=result['elapsed_seconds'],
external_dispatch_wall_seconds=external['actual_result']['wall_time_seconds'],
peak_rss_bytes=result['peak_rss_bytes'],source_enforced_single_cpu_affinity=True,
source_enforced_rlimit_cpu_seconds=25,source_enforced_address_space_bytes=536870912,
separate_os_process_resource_attestation_present=False),
reviewer_execution=dict(model_forwards=0,native_calls=0,gradient_steps=0,numpy_imports=0,
pure_bfs_calls=16,pure_maze_output_checks=48),
claims_supported=['Official fixed maze weights solve every frozen small case at the configured full loop cap.',
'One-loop ablation and zeroing the single stored path-output coefficient destroy these case outputs.',
'Normal-path resident weight restoration returns case0 output and logits hash and preserves original files.'],
claims_not_established=['No capability-improving weight edit was tested.',
'Not the full Maze-Hard benchmark or a test of unseen large/long-path mazes.',
'Does not establish Hepta end-to-end gains or a native HeptaRuntime WSP execution.',
'Does not establish crash-safe recovery; raw logits were not independently replayed.'],
hcsn_shadow_counts_unchanged_zero=True,
bindings=[bind(name) for name in ['PROTOCOL.json','INPUTS.json','OFFICIAL_SOURCE_MANIFEST.json',
'reproduce.py','INDEPENDENT_SOURCE_REVIEW.json','EXTERNAL_DISPATCH_INTENT.json','RUN_INTENT.json',
'CALLS.jsonl','RESULT.json','EXTERNAL_TERMINAL_OBSERVATION.json']]+[
bind('official/'+f['path']) for f in manifest['files']])
dest=p/'INDEPENDENT_ACTUAL_REVIEW.json'
with dest.open('x') as stream:json.dump(review,stream,ensure_ascii=False,indent=2,sort_keys=True);stream.write('\n')
print(json.dumps(dict(path=str(dest),bytes=dest.stat().st_size,sha256=sha(dest.read_bytes()),
metrics=recomputed),ensure_ascii=False))

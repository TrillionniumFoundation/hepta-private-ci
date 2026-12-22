import collections,difflib,hashlib,json,pathlib
from fractions import Fraction as F
R=pathlib.Path('/private/tmp/hepta-d636-nonhcsn-research-audit-d01ae8c518bc-v1')
scope=json.loads((R/'BLOB_SCOPE.json').read_bytes());idx={x['path']:x for x in scope}
delta=json.loads((R/'research_delta.json').read_bytes())
for x in delta:
 if x['path'].endswith('/root_aware_edit/evaluate.py'):
  idx['prior/'+x['path']]={'blob':x['before']['sha'],'bytes':x['before']['size'],'path':'prior/'+x['path'],'kind':'changed_before'}
manifest=[];seen=set()
for n in range(1,6):
 bn='RETRIEVAL_BATCH_%02d.json'%n;b=json.loads((R/bn).read_bytes())
 for x in b['blobs']:
  raw=x['response']['structuredContent']['content'].encode()
  assert len(raw)==x['expected_bytes'] and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\x00'+raw).hexdigest()==x['blob']
  for name in x['paths']:
   assert name in idx and idx[name]['blob']==x['blob'] and idx[name]['bytes']==len(raw),name
   p=R/'source'/name;p.parent.mkdir(parents=True,exist_ok=True)
   if p.exists():assert p.read_bytes()==raw,name
   else:p.write_bytes(raw)
   if name not in seen:manifest.append({'path':name,'blob':x['blob'],'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'retrieval':bn});seen.add(name)
out={'schema':'hepta.d636.verified-source-retrieval.v2','commit':'d636347fce6be76881ec890a65a1e9b12fea583e','files':sorted(manifest,key=lambda x:x['path']),'bytes':sum(x['bytes'] for x in manifest),'unique_blobs':len(set(x['blob'] for x in manifest)),'all_git_blob_identities_match':True,'reading_scope':'retrieved and byte verified; semantic reading coverage separate'}
(R/'VERIFIED_ALL_SOURCES.json').write_text(json.dumps(out,indent=2)+'\n')
S=R/'source';q=S/'research/wsp_fixed_c_terminal_305_controller_20261221_0b80/rog_audit_migration_v6/final_results'
def j(p):return json.loads(p.read_bytes())
def jl(p):return [json.loads(v) for v in p.read_text().splitlines()]
rows=jl(q/'data/ROOT_CLASSIFICATION_305.jsonl');bad=jl(q/'data/OWN_FAMILY_IMPOSSIBILITY_66.jsonl');tail=jl(q/'data/INDEPENDENT_TAIL_FAILURES_12.jsonl');costs=jl(q/'data/ACTUAL_BATCH_COSTS_20.jsonl');summary=j(q/'data/RESULT_SUMMARY.json')
assert [r['index'] for r in rows]==list(range(305)) and len(set(r['case_id'] for r in rows))==305
counts={'joint_root_gate':sum(r['root_gate'] for r in rows),'fixed_family_own_joint_gate_impossible':sum(r['fixed_family_joint_gate_impossible'] for r in rows)}
for law in ['learned','independent']:
 counts[law]={'root_gate':sum(r['laws'][law]['root_gate'] for r in rows),'mean_failure_union':sum(bool(r['laws'][law]['mean_bad']) for r in rows),'risk_failure_union':sum(bool(r['laws'][law]['risk_bad']) for r in rows),'both_mean_and_risk_failure':sum(bool(r['laws'][law]['mean_bad']) and bool(r['laws'][law]['risk_bad']) for r in rows),'zero_own_positive_audit_mass_worlds':sum(F(r['laws'][law]['own_zero_mass_here_positive'])>0 for r in rows)}
assert counts==summary['counts']
assert sum(r['eta_count'] for r in rows)==1044
assert len(bad)==66 and [r['index'] for r in bad]==[r['index'] for r in rows if r['fixed_family_joint_gate_impossible']]
for r in bad:assert F(r['exact_own_optimum'])-max(F(r['own_e6_mean']),F(r['own_r3_mean']))==F(r['margin_to_stronger_own_baseline'])<0
assert len(tail)==12 and [r['index'] for r in tail]==[r['index'] for r in rows if r['laws']['independent']['risk_bad']]
assert [r['batch_index'] for r in costs]==list(range(20))
for r in costs[1:]:assert r['audit_wrapper']['origin']=='local_supervised' and r['audit_wrapper']['returncode']==0 and r['audit_wrapper']['process_returned']
assert costs[0]['audit_wrapper']['origin']=='formal_colab'
sourcepins=[]
for directory,name,sub in [('wsp_alter_replication_20261221_0b80','SOURCE_PINS_COMPLETE.json','upstream'),('wsp_latest_control_source_audit_20261221_0b80/agentmimic','SOURCE_PINS.json','upstream')]:
 b=S/'research'/directory;pins=j(b/name)
 for item in pins['files']:
  raw=(b/sub/item['path']).read_bytes()
  assert len(raw)==item['bytes'] and hashlib.sha256(raw).hexdigest()==item['sha256']
  assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\x00'+raw).hexdigest()==item['git_blob']
 sourcepins.append({'source':directory,'fixed_commit':pins['commit'],'files_verified':len(pins['files']),'bytes':sum(x['bytes'] for x in pins['files'])})
def classification(x):
 p=x['path'];n=pathlib.PurePosixPath(p).name.lower();ext=pathlib.PurePosixPath(p).suffix.lower()
 if '/upstream/' in p:return 'upstream_source_mirror'
 if 'test_' in n:return 'new_test_source_without_execution_claim'
 if ext in ('.py','.sh'):return 'research_implementation_source'
 if ext=='.md':return 'report_theory_or_review'
 if 'protocol' in n or 'fixture' in n:return 'protocol_or_fixture'
 if '/data/' in p or '/run_once' in p or 'result' in n or 'summary' in n:return 'saved_result_or_projection'
 if any(s in n for s in ('manifest','binding','verification','pins','seed','identity')):return 'identity_or_integrity_metadata'
 if any(s in n for s in ('receipt','request','status','terminal','original_','approval','start','end','execution','ledger')):return 'execution_or_authorization_record'
 return 'other_supporting_artifact'
classified=[dict(x,role=classification(x),retrieved_and_verified=x['path'] in seen) for x in scope]
(R/'SCOPE_CLASSIFICATION.json').write_text(json.dumps({'classification_is_path_based_inventory_not_execution_proof':True,'entries':classified,'counts':dict(collections.Counter(x['role'] for x in classified))},indent=2)+'\n')
old=(S/'prior/research/wsp_root_aware_three_arm_20261221_0b80/root_aware_edit/evaluate.py').read_text().splitlines(True)
new=(S/'research/wsp_root_aware_three_arm_20261221_0b80/root_aware_edit/evaluate.py').read_text().splitlines(True)
diff=''.join(difflib.unified_diff(old,new,fromfile='dc6/evaluate.py',tofile='d636/evaluate.py'))
(R/'ROOT_AWARE_EVALUATOR_CHANGE.patch').write_text(diff)
checks={'schema':'hepta.d636.saved-evidence-consistency.v1','scope':'read-only source identities and saved scalar/table consistency; no imports or execution of audited research; no LP/DP/Actor/fit/new worlds','downloaded_paths_in_delta':len(seen-set(k for k in seen if k.startswith('prior/'))),'prior_source_paths':sum(k.startswith('prior/') for k in seen),'unique_blobs':out['unique_blobs'],'source_bytes':out['bytes'],'fixed_c':{'ordered_axis':305,'eta_sum':1044,'counts_equal_saved_summary':True,'counts':counts,'groups':dict(collections.Counter(r['group'] for r in rows)),'splits':dict(collections.Counter(r['split'] for r in rows)),'own_impossible_saved_margin_identity_checked':66,'tail_failure_axis_checked':12,'batch_cost_rows':20,'no_full_candidate_or_LP_witness_recomputed':True},'upstream_pins':sourcepins,'classification_counts':dict(collections.Counter(x['role'] for x in classified))}
(R/'CURRENT_AUDIT_CHECKS.json').write_text(json.dumps(checks,indent=2)+'\n')
print(json.dumps(checks,indent=2));print(diff)

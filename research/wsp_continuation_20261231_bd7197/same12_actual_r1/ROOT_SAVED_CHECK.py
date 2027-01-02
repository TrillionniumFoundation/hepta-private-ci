from pathlib import Path
import json,hashlib,zipfile
p=Path('/dev/shm/bd719729_wsp/same12_v5_typing_alias_r1_root')
def read(q):return (p/q).read_bytes()
def obj(q):return json.loads(read(q))
def check(b,d):
 assert len(b)==d['bytes'] and hashlib.sha256(b).hexdigest()==d['sha256']
e=obj('actual_once/EVIDENCE_MANIFEST.private.json')
for name,d in e['members'].items():check(read('actual_once/'+name),d)
assert len(e['members'])==e['files']
assert sum(d['bytes'] for d in e['members'].values())==e['bytes']
sb=obj('actual_once/control/SOURCE_BEFORE.private.json')
assert sb==obj('actual_once/control/SOURCE_AFTER.private.json')==obj('actual_once/control/OUTER_SOURCE_AFTER.private.json')
for name,d in sb.items():check(read(name),d)
rb=read('actual_once/control/RUNTIME_BEFORE.private.json')
assert rb==read('actual_once/control/RUNTIME_AFTER.private.json')
assert obj('actual_once/control/RUNTIME_DIFF.private.json')=={}
r=obj('actual_once/science/RESULT.private.json')
wt=obj('actual_once/control/WORKER_TERMINAL.private.json')
ot=obj('actual_once/control/OWNER_TERMINAL.private.json')
receipt=obj('root_science_external_once/RECEIPT.json')
assert receipt['status']=='PROCESS_EXITED' and receipt['exit_code']==0
for channel in ['stdout','stderr']:check(Path(receipt[channel]['path']).read_bytes(),receipt[channel])
assert r['primary_method_comparison_status']=='INCOMPLETE_NOT_COMPARABLE'
assert r['both_optimizer_paths_completed'] is False
assert r['arms']['DIRECT']['status']=='COMPLETED'
assert r['arms']['BP']['status']=='INCOMPLETE_IDENTITY'
assert r['arms']['BP']['incomplete_reason']=='ARM_ACCEPTANCE_DEADLINE'
assert r['arms']['BP']['count_delta']['BP_backwards_returned']==36
assert r['arms']['BP']['count_delta']['BP_projected_updates_completed']==35
assert read('actual_once/science/BP_FINAL.f32le')==read('actual_once/science/ORIGINAL_CURRENT.f32le')
assert r['arms']['DIRECT']['count_delta']['qp_iterations_completed']==28
assert r['arms']['DIRECT']['count_delta']['physical_independent_row_checks_completed']==379
assert r['arms']['DIRECT']['count_delta']['independent_KKT_completed']==1
assert r['counts']['AD_fixed_cases_passed']==9
assert r['counts']==wt['counts']
assert r['fresh_holdout_rows']==r['C_score_calls']==r['exposed64_semantic_reads']==0
delivery=obj('artifacts/SAME12_SUMMARY.private.json')
parts={}
for d in delivery['parts']:
 b=read('artifacts/'+d['name']);check(b,d)
 with zipfile.ZipFile(p/'artifacts'/d['name']) as z:
  assert z.testzip() is None
  assert len(z.infolist())==d['fragments']
  for i in z.infolist():
   key=(d['name'],i.filename);assert key not in parts
   parts[key]=z.read(i)
used=set();total=0
for name,d in delivery['originals'].items():
 buf=bytearray()
 for q in d['chunks']:
  key=(q['part'],q['member']);assert key not in used
  assert q['offset']==len(buf);check(parts[key],q);buf.extend(parts[key]);used.add(key)
 check(buf,d);total+=len(buf)
 if name.startswith('run/'):expected=read('actual_once/'+name[4:])
 elif name.startswith('private_inputs/'):expected=read('inputs/'+name[15:])
 elif name=='control/ENTRY_SOURCE.py':expected=read('source/entry.py')
 else:assert name.startswith('control/');expected=read(name[8:])
 assert bytes(buf)==expected,name
assert used==set(parts)
assert len(used)==delivery['fragment_count']
assert total==delivery['original_bytes']
assert len(delivery['originals'])==delivery['original_files']
out={'schema':'hepta.same12.root-saved-custody-check.v1','pass':True,'evidence_manifest_files':e['files'],'evidence_manifest_bytes':e['bytes'],'source_bindings_verified':len(sb),'runtime_before_after_bytes_equal':True,'runtime_snapshot_files':obj('actual_once/control/RUNTIME_BEFORE.private.json')['runtime_files'],'reassembled_original_files':len(delivery['originals']),'reassembled_original_bytes':total,'parts':len(delivery['parts']),'fragments':len(used),'external_exit_code':0,'comparison':'INCOMPLETE_NOT_COMPARABLE','direct_continuous_optimum':'Producer independent KKT passed; this custody check does not replay KKT','direct_F32_full379':'Producer independent payload checker passed; this custody check does not replay arithmetic','BP_steps_complete':35,'BP_graph_backwards_complete':36,'same12_solver_replays':0,'score_or_gradient_calls':0,'fresh_samples':0,'source_and_results_unchanged':True}
print(json.dumps(out))

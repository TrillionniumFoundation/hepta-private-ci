"""Independent immutable source review; no candidate import or numerical call."""
from pathlib import Path
import ast,hashlib,json
B=Path(__file__).resolve().parents[1]
R=Path(__file__).resolve().parent
S=B/'repo_audit_hard_ndu_executable_v1'
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def main():
 raw=(S/'SOURCE_PACKET.json').read_bytes()
 assert pin(raw)=={'bytes':942478,'sha256':'cb841287f569e4a8e0137b89e4aa103f0972c659f6ca86edbfde8bfe03aef611'}
 packet=json.loads(raw);assert packet['source_only'] and packet['science_executed']==0
 counts={};asts=[]
 for kind,sub,mf_name in [('source_files','source','SOURCE_MANIFEST.json'),('executor_files','execution','EXECUTOR_MANIFEST.json')]:
  rows=packet[kind];mf=json.loads(rows[mf_name]);assert set(rows)==set(mf['files'])|{mf_name}
  for name,text in rows.items():
   data=text.encode();assert data==(S/sub/name).read_bytes()
   if name in mf['files']:assert pin(data)==mf['files'][name]
   if name.endswith('.py'):ast.parse(text,filename=sub+'/'+name);asts.append(sub+'/'+name)
  counts[sub]=len(rows)
 for name,text in packet['metadata_files'].items():
  local=S/'metadata'/name
  if not local.exists():local=S/name
  assert text.encode()==local.read_bytes()
 assert counts=={'source':88,'execution':6}
 inherited=json.loads((S/'INHERITED_SOURCE_IDENTITIES.json').read_text())
 assert len(inherited)==71
 assert (S/'source/prior_c/SOURCE_MANIFEST.json').read_bytes()==(B/'ndu_actor72_composed_recovery_consumer_v1/source/SOURCE_MANIFEST.json').read_bytes()
 for name,ref in inherited.items():
  data=(S/'source'/name).read_bytes();assert pin(data)==ref
  if name.startswith('prior_c/'):old=B/'ndu_actor72_composed_recovery_consumer_v1/source'/name[len('prior_c/'):]
  elif name.startswith('prior_audit/'):old=B/'repo_audit_actor72_c_readonly_v1/source'/Path(name).name
  else:
   folder='legacy' if Path(name).name=='hcsn_weighted_adapter.py' else 'research'
   old=B/'root_isolated_readout_native_v1/source/prior427/vendor_c0'/folder/Path(name).name
  assert old.read_bytes()==data
 original=(B/'root_hard_ndu_actor_profile_v1/hard_ndu_actor.py').read_bytes()
 assert (S/'original_proposal/hard_ndu_actor.py').read_bytes()==original
 for name in ['hn_contract.py','hn_success.py']:
  assert (S/'source/research'/name).read_bytes()==(S/'execution'/name).read_bytes()
 protocol=json.loads((S/'source/PROTOCOL.json').read_text())
 plan=json.loads((S/'execution/PLAN.json').read_text())
 assert protocol['resources']==plan['resources']
 assert protocol['resources']['work_seconds']==120 and protocol['resources']['max_scientific_evaluations']==5
 assert protocol['FD']['step']==2**-12 and len(protocol['FD']['directions'])==2
 assert pin((S/'source/SOURCE_MANIFEST.json').read_bytes())==packet['source_manifest']
 assert pin((S/'execution/EXECUTOR_MANIFEST.json').read_bytes())==packet['executor_manifest']
 assert packet['source_manifest']['sha256']=='b810e02da3c7fa4e73d0ab21c0b6def2204a1da91b415d4835276e5b4b9c6381'
 assert packet['executor_manifest']['sha256']=='0e5472125866c4d3c30c0adc76f9151f547531d761aeb36e2dca9fdad90011fb'
 report={'schema':'ndu.hard-native-FD.root-source-review.v1','passed':True,'source_packet':pin(raw),
  'full_source_files':counts,'unchanged_previously_reviewed_sources_including_prior_manifest':len(inherited)+1,'python_AST_only':len(asts),
  'source_manifest':packet['source_manifest'],'executor_manifest':packet['executor_manifest'],
  'reviewed_new_entries':['hn_contract.py','hn_prior.py','hn_recording.py','hn_study.py','hard_ndu_actor.py','hn_readback.py','run_hard_ndu.py','hn_success.py','execute_hard_ndu.py'],
  'numerical_scope':{'fresh_native_linearize':100,'native_VJP':20,'primal_evaluations':5,'base_reverse':1,'central_FD_directions':2,'actor_parameter_words':72},
  'semantics':['Original hard cache and original failed-G status are preserved; actual C and its independent audit are admitted.',
   'Only three routing parameter blocks change for FD; all physical owners, inputs, hard scores and preference map remain fixed.',
   'Every endpoint recomputes recursive native values; no baseline native handle is used for an FD endpoint.',
   'Forced Emit is evaluated directly; no zero-probability derivative is introduced.',
   'Static comparator uses the saved same-owner hard output and exact once-only fee decomposition; no new static generation is claimed.',
   'The exact uniform dominance proof rules out useful routing-only quality improvement on these saved two rows.'],
  'remaining_before_first_science':['Complete remote source preparation readback and normal result.','Publish exact frozen source; bind one root input/publication and run original fixed-budget request.'],
  'root_candidate_imports_or_scientific_calls':0,'actual_FD_result_claimed':False}
 (R/'ROOT_SOURCE_REVIEW.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
 print(json.dumps({k:v for k,v in report.items() if k not in ('semantics','reviewed_new_entries','remaining_before_first_science')}))

if __name__=='__main__':main()

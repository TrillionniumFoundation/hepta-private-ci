"""Seal source/math review; never execute candidate modules."""
from pathlib import Path
import hashlib
import json
R=Path(__file__).resolve().parent
C=R.parent/'root_adaptive_actor_v1'
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(name,v):
 raw=(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
 with (R/name).open('xb') as f:f.write(raw)
 if (R/name).read_bytes()!=raw:raise IOError('Readback mismatch')
 return pin(R/name)
def main():
 manifest=json.loads((C/'MANIFEST.json').read_bytes());source={}
 for name,expected in manifest['files'].items():
  path=C/'source'/name;p=pin(path)
  if any(p[k]!=expected[k] for k in ('bytes','sha256')):raise ValueError('Candidate changed')
  source[name]=path.read_text()
 audit=json.loads((R/'SOURCE_AND_ALGEBRA_REVIEW.json').read_bytes())
 if not all(x['passed'] for x in audit['checks']):raise ValueError('Incomplete review')
 for p in audit['pins']:
  if any(pin(Path(p['path']))[k]!=p[k] for k in ('bytes','sha256')):raise ValueError('Reviewed source changed')
 cp=pin(R/'IMPLEMENTATION_CONTRACT.json')
 review={'schema':'ndu.adaptive-actor.independent-source-math-review.v1',
  'source_manifest':pin(C/'MANIFEST.json'),'source_diffs':pin(C/'SOURCE_DIFFS.patch'),
  'builder':pin(C/'build_overlay.py'),'parent_commit':manifest['parent_commit'],
  'reviewed_source':{n:pin(C/'source'/n) for n in manifest['files']},
  'conclusion':'No deterministic source/math blocker found in the six-file overlay under the stated research contract.',
  'required_candidate_source_edits':[],
  'material_theory_clarification':'The rational cubic coefficients are box-admissible, not actual bounded psi-map outputs. Keep the declared constant-profile example separate, or use actual common mapped coefficients and the1873/2000 bound.',
  'integration_conditions':['Canonical block order is NAMES; shapes() order differs.','Actor-only rebuild preserves initial mode.','ZeroR skips forward arithmetic but retains its parameter derivative.','Native externalCE gradient and hard entries remain rejected.','Cache consumer and hard-risk adoption are proposed interfaces, not implemented or qualified.'],
  'source_and_algebra':pin(R/'SOURCE_AND_ALGEBRA_REVIEW.json'),'readonly_execution':pin(R/'READONLY_EXECUTION.json'),
  'theory':pin(R/'THEORY_AND_IMPLEMENTATION_ZH.md'),'implementation_contract':cp,
  'candidate_import_forward_VJP_qualification_model_targets':0,'git_or_candidate_mutations':0,
  'all_source_readback_after_unchanged':True,'new_qualification_matrix':False}
 rp=put('REVIEW.json',review)
 files={p.name:p.read_text() for p in sorted(R.iterdir()) if p.is_file() and p.name not in {'REVIEW_PACKET.json','HANDOFF.json'}}
 for dst,src in [('ROOT_MANIFEST.original.json','MANIFEST.json'),('ROOT_SOURCE_DIFFS.original.patch','SOURCE_DIFFS.patch'),('ROOT_BUILD_OVERLAY.original.py','build_overlay.py')]:
  files[dst]=(C/src).read_text()
 pp=put('REVIEW_PACKET.json',{'schema':'ndu.adaptive-actor.complete-review-packet.v1','files':files,
  'reviewed_source':source,'candidate_manifest':manifest,'source_execution_authorized':False})
 hp=put('HANDOFF.json',{'schema':'ndu.adaptive-actor.independent-review-handoff.v1','review':rp,'packet':pp,
  'theory':pin(R/'THEORY_AND_IMPLEMENTATION_ZH.md'),'contract':cp,
  'source_algebra_report':pin(R/'SOURCE_AND_ALGEBRA_REVIEW.json'),
  'candidate_source_changed':False,'scientific_calls':0,'new_cache_consumer_implemented':False,
  'source_blockers':[],'proof_clarification_required':'Box coefficient example versus actual psi map; mapped alternative included.'})
 print(json.dumps({'handoff':hp,'packet':pp,'review':rp,'new_science':0},sort_keys=True))
if __name__=='__main__':main()

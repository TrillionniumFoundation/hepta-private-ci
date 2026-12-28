"""Saved-feature head algebra only; original Actor is never called."""
from pathlib import Path
from fractions import Fraction as F
import json,gzip,numpy as np
p=Path('/home/qian-qi/hepta-belief-joint-7b12-v1.verified/full_scientific_evidence')
fit=json.loads((p/'development/fit.json').read_bytes());rows=[]
for z in sorted((p/'development').glob('constraint_rows_*.json.gz')):rows+=json.loads(gzip.decompress(z.read_bytes()))
with np.load(p/'development/fit_numeric_system.npz',allow_pickle=False) as d:phi=d['phi']
reports={}
for name in ('lp49','adam49'):
 body=np.fromfile(p/f'candidates/{name}.f64le',dtype='<f8')
 old={(w['world_id'],w['state_index']):w for w in fit['arms'][name]['actual_producer_validation']['witnesses']}
 bad=[];errors=[];agreements=0
 for r,h in zip(rows,phi):
  o=body[:192].reshape(4,48)@h[:48].copy()+body[192:]
  prob=float(1/(1+np.exp(-np.clip(o[3],-700,700))))
  q=[0.,*o[:3],1-2*prob,2*prob-1];act=max((i for i in range(6) if r['mask'][i]),key=lambda i:q[i])
  key=(r['world_id'],r['state_index'])
  if key in old:errors.append(abs(prob-old[key]['probability']));agreements+=act==old[key]['actual_action']
  if act!=r['target']:
   pa=r['target'] if r['target']<4 else (5 if r['parent']>.5 else 4)
   stopping=act==pa if pa<4 else act>=4
   safe=act==pa or (pa>=4 and act==5 and r['q_lower']>=.5) or (pa>=4 and act==4 and r['q_upper']<=.5)
   bd=max((F(prob)-F(r['parent']))*(F(prob)+F(r['parent'])-2*F(v)) for v in (r['q_lower'],r['q_upper']))
   bad.append({'world_id':r['world_id'],'state_index':r['state_index'],'parent_action':pa,'teacher_target':r['target'],'replayed_action':act,'parent_probability':r['parent'],'replayed_probability':prob,'teacher_probability':r['requested_probability'],'q_lower':r['q_lower'],'q_upper':r['q_upper'],'stopping_preserved':bool(stopping),'safe_sign':bool(safe),'robust_brier_difference':str(bd)})
 reports[name]={'original_reported_action_mismatches':fit['arms'][name]['actual_producer_validation']['failures']['action'],'head_replay_action_mismatches':bad,'original_saved_witnesses_compared':len(errors),'original_witness_action_agreements':agreements,'maximum_probability_difference_to_original_saved_witness':max(errors)}
out={'scope':'posthoc algebraic replay of frozen phi and head; this is not an original-Actor replay','development_states':len(rows),'new_full_Actor_forwards':0,'head_matrix_evaluations':2*len(rows),'artifact_recovery':'original local scratch removed, reconstruction from same sealed inputs','arms':reports}
dest=Path('/home/qian-qi/hepta-belief-joint-7b12-analysis/results/DEVELOPMENT_BRANCH_REPLAY.json')
with dest.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps({'head_replay':reports}))

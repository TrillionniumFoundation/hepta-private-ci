"""Once-only arithmetic checks over all previously retained query records."""
import argparse
from datetime import datetime,timezone
from fractions import Fraction as F
import hashlib,json,struct
from pathlib import Path
import shutil
import numpy as np
from .reduce import build,config,Q24,Q30,BIAS
HEADS={'dense64.head.npz':'3eb67c63172957d69584c9463d8d7e45acadb221c9e48c539db46c4dbcfc2214',
 'costly.head.npz':'bd6e35374dab199b507f447d4d58225023fdfd18110c16605194d78fccc20ff3',
 'reversal.head.npz':'98ae12be1a75d17a8736234aad8ef7de544270f142db96b78378955c4f1cdf24',
 'long.head.npz':'848af2bfd937f07a8b76f4358b829d9cdf4dc140cd153441a8e80bdad5d5b30b'}
def sha(x):return hashlib.sha256(x).hexdigest()
def fraction_text(value):
 if type(value) is not str or len(value)>131073:raise ValueError('bounded rational text required')
 parts=value.split('/')
 if len(parts) not in (1,2):raise ValueError('one optional fraction slash required')
 def integer(text,signed):
  sign=-1 if signed and text.startswith('-') else 1
  if sign<0:text=text[1:]
  if not text or len(text)>65536 or any(c not in '0123456789' for c in text):raise ValueError('bounded decimal integer required')
  total=0
  for start in range(0,len(text),900):
   chunk=text[start:start+900];total=total*10**len(chunk)+int(chunk)
  return sign*total
 numerator=integer(parts[0],True);denominator=integer(parts[1],False) if len(parts)==2 else 1
 if denominator<=0:raise ValueError('positive denominator required')
 return F(numerator,denominator)
def save(path,x):
 with path.open('x') as f:json.dump(x,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
def run(inputs,out):
 out.mkdir(exist_ok=False)
 sources={p.name:sha(p.read_bytes()) for p in Path(__file__).parent.iterdir() if p.is_file()}
 names=list(HEADS)+['DECISIONS.json','COLD_RESULT.json','ALPHA_PAYLOADS.json','COLD_ALPHA_PAYLOADS.json']
 frozen={n:sha((inputs/n).read_bytes()) for n in names};assert all(frozen[n]==s for n,s in HEADS.items())
 save(out/'PROTOCOL.json',dict(schema='hepta.ndu-row-reduction-frozen.v1',frozen_utc=datetime.now(timezone.utc).isoformat(),inputs=frozen,sources=sources,
  selector='all four previously retained heads, all tables, all 18 retained decisions',new_scientific_samples=0,new_native_calls=0,
  changes='same-action universal coefficient dominance only; no parameter changes or fitting'))
 snapshots=out/'source';snapshots.mkdir()
 for n in sources:shutil.copy2(Path(__file__).with_name(n),snapshots/n)
 plans={};summaries=[];arrays={}
 for name,digest in HEADS.items():
  raw=(inputs/name).read_bytes();assert sha(raw)==digest;(out/name).write_bytes(raw)
  with np.load(inputs/name,allow_pickle=False) as w:
   meta=json.loads(w['metadata'].tobytes())
   for descriptor in meta['tables']:
    table=descriptor['name'];matrix=w[table];delta=w[table+'_rounding'];policy=w[table+'_policy']
    plan=build(matrix,delta,policy);phase=int(table.startswith('ordinary'));payload=config(plan,phase);stem=name.replace('.npz','')+'_'+table
    (out/(stem+'.nac')).write_bytes(payload);save(out/(stem+'.plan.json'),plan)
    plans[(digest,table)]=plan;arrays[(digest,table)]=(matrix.copy(),delta.copy(),policy.copy())
    summaries.append(dict(head=name,table=table,original_rows=len(matrix),kept_rows=len(plan['kept_original_rows']),kept_original_rows=plan['kept_original_rows'],dimension=matrix.shape[1],original_config_bytes=16+4*matrix.size,reduced_config_bytes=len(payload),reduced_config_sha256=sha(payload),original_policy_children_unchanged=True))
 decisions=[dict(name=r['name'],decision=r['decision']) for r in json.loads((inputs/'DECISIONS.json').read_text())]
 decisions.append(dict(name='cold-retained-query',decision=json.loads((inputs/'COLD_RESULT.json').read_text())['decision']))
 payloads={}
 for name in ['ALPHA_PAYLOADS.json','COLD_ALPHA_PAYLOADS.json']:
  for digest,hexdata in json.loads((inputs/name).read_text()).items():
   data=bytes.fromhex(hexdata);assert sha(data)==digest
   assert digest not in payloads or payloads[digest]==data;payloads[digest]=data
 checks=[]
 for case in decisions:
  decision=case['decision'];lookup=(decision['head_archive'],decision['table']);plan=plans[lookup];matrix,delta,policy=arrays[lookup]
  original_output=payloads[decision['alpha_output_sha256']];d,n,cursor=struct.unpack_from('<III',original_output,4)
  assert original_output[:4]==b'NAS1' and (n,d)==matrix.shape and cursor==decision['cursor']
  q=struct.unpack_from('<'+'I'*d,original_output,16);mass=sum(q);assert Q30-d<mass<=Q30
  native_scores=struct.unpack_from('<'+'Q'*n,original_output,16+4*d)
  score=[sum((v+BIAS)*p for v,p in zip(row,q)) for row in plan['coefficients_q24']];assert tuple(score)==native_scores
  keep=plan['kept_original_rows'];selected=max(range(n),key=lambda i:score[i]);compact=max(range(len(keep)),key=lambda j:score[keep[j]])
  assert keep[compact]==selected==decision['selected_row']
  epsilon=fraction_text(decision['projection_l1_error_fraction']);assert 0<=epsilon<=F(plan['max_projection_l1'])
  values=[F(v-BIAS*mass,Q24*mass) for v in score]
  radii=[F(float(delta[i]))+F(max(row)-min(row),2*Q24)*epsilon for i,row in enumerate(plan['coefficients_q24'])]
  lower=[v-r for v,r in zip(values,radii)];upper=[v+r for v,r in zip(values,radii)]
  actions=sorted(set(int(a) for a in policy[:,0]))
  for a in actions:
   full=[i for i in range(n) if policy[i,0]==a];retained=[i for i in keep if policy[i,0]==a]
   assert max(values[i] for i in full)==max(values[i] for i in retained)
   assert max(lower[i] for i in full)==max(lower[i] for i in retained) and max(upper[i] for i in full)==max(upper[i] for i in retained)
  assert [max(lower),max(upper)]==[fraction_text(s) for s in decision['optimal_value_interval_at_exact_belief']]
  assert max(F(0),max(upper)-lower[selected])==fraction_text(decision['selected_policy_regret_bound_fraction'])
  action=int(policy[selected,0]);stable=max(lower[i] for i in keep if policy[i,0]==action)>max(upper[i] for i in keep if policy[i,0]!=action)
  assert stable==decision['action_stable_at_exact_belief']
  checks.append(dict(name=case['name'],full_rows=n,reduced_rows=len(keep),selected_original_row=selected,selected_compact_row=compact,action=action,all_action_intervals_equal=True,original_native_output_sha256=sha(original_output),new_native_execution=False))
 assert len(decisions)==18 and len(plans)==20
 for name,digest in frozen.items():assert sha((inputs/name).read_bytes())==digest
 result=dict(schema='hepta.ndu-row-reduction-qualification.v1',status='passed',protocol_sha256=sha((out/'PROTOCOL.json').read_bytes()),tables=summaries,retained_decisions=checks,complete_head_archives_unchanged=True,new_native_calls=0,new_model_forwards=0,new_scientific_samples=0,coefficient_edits=0,parameter_searches=0,gradient_steps=0,scope='exact arithmetic and retained-output equivalence; compact native execution not yet performed')
 save(out/'DECISIONS_DERIVED.json',decisions);save(out/'ALPHA_PAYLOADS.json',{k:v.hex() for k,v in payloads.items()});save(out/'RESULT.json',result)
 print(json.dumps(dict(status=result['status'],tables=summaries,retained_decisions=len(checks),new_native_calls=0),indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.inputs,a.output)

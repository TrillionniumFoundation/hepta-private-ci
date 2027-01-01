import json,gzip,hashlib,time
from pathlib import Path
from fractions import Fraction as F
import sys
sys.set_int_max_str_digits(50000)
start,cpu=time.monotonic(),time.process_time()
root=Path('/tmp/wsp0b80-six-arm-rog-v1')
raw=(root/'evaluation/ALL_CASE_SUMMARIES.json').read_bytes()
rows=json.loads(raw)
def val(x):return F(x['exact'])
def scalar(x):return {'exact':str(x),'display':float(x)}
def sha(b):return hashlib.sha256(b).hexdigest()
selected=None
for row in rows:
 d=row['laws']['independent']
 if val(d['joint_C']['posterior_canonical']['root_value'])>val(d['e6']['posterior_canonical']['root_value']) and val(d['joint_C']['cvar95'])>val(d['e6']['cvar95']):
  selected=row;break
assert selected is not None
out=Path('/tmp/wsp0b80-root-risk-case-v1')
out.mkdir(exist_ok=False)
source_manifest={'evaluation/ALL_CASE_SUMMARIES.json':{'bytes':len(raw),'sha256':sha(raw)}}
result={'schema':'wsp-cvar-episode-mixture-readonly-v1','selection':'first saved protocol ordinal whose independent canonical root mean improves over E6 and CVaR95 loss worsens; descriptive, already-exposed data','case':{k:v for k,v in selected.items() if k!='laws'},'Actor_calls':0,'DP_calls':0,'new_policy_executions':0,'laws':{}}
def pmf_stats(p):
 assert sum(p.values(),F())==1
 tail=F(1,20);remaining=tail;acc=F();used=[]
 for payoff,mass in sorted(p.items()):
  take=min(remaining,mass)
  if take:
   acc+=(-payoff)*take
   used.append({'loss':scalar(-payoff),'source_mass':scalar(mass),'tail_mass':scalar(take)})
   remaining-=take
  if not remaining:break
 assert remaining==0
 return sum((r*m for r,m in p.items()),F()),acc/tail,used
for law in ('learned','independent'):
 distributions={};details={}
 for arm in ('e6','joint_C'):
  rel='evaluation/'+selected['output_name']+'/'+arm+'_'+law+'_COMPLETE_PMF.json.gz'
  b=(root/rel).read_bytes();source_manifest[rel]={'bytes':len(b),'sha256':sha(b)}
  p=json.loads(gzip.decompress(b));dist={F(x['payoff']):F(x['mass']) for x in p['payoff']}
  mean,risk,used=pmf_stats(dist)
  assert mean==val(p['mean']) and risk==val(p['cvar95'])
  distributions[arm]=dist
  details[arm]={'mean':scalar(mean),'cvar95_loss':scalar(risk),'tail':used,'pmf_support':len(dist),'calls':selected['laws'][law][arm]['calls'],'task_fees':selected['laws'][law][arm]['task_fees']}
 mix=[]
 for t in (F(0),F(1,100),F(1,10),F(1,2),F(1)):
  d={r:(1-t)*distributions['e6'].get(r,F())+t*distributions['joint_C'].get(r,F()) for r in set(distributions['e6'])|set(distributions['joint_C'])}
  d={r:m for r,m in d.items() if m}
  mean,risk,_=pmf_stats(d)
  lower=(1-t)*val(details['e6']['cvar95_loss'])+t*val(details['joint_C']['cvar95_loss'])
  assert risk>=lower
  mix.append({'candidate_probability':str(t),'mean':scalar(mean),'cvar95_loss':scalar(risk),'concavity_lower_bound':scalar(lower),'concavity_gap':scalar(risk-lower)})
 result['laws'][law]={'endpoints':details,'whole_episode_mixtures':mix}
result.update(inputs=source_manifest,cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start)
b=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
(out/'RESULT.json').write_bytes(b)
def displays(x):
 if isinstance(x,dict):
  if set(x)=={'exact','display'}:return x['display']
  return {k:displays(v) for k,v in x.items()}
 if isinstance(x,list):return [displays(v) for v in x]
 return x
display=displays(result)
(out/'DISPLAY.json').write_text(json.dumps(display,sort_keys=True,indent=2)+'\n')
print(json.dumps({'result':{'path':str(out/'RESULT.json'),'bytes':len(b),'sha256':sha(b)},'display':display},sort_keys=True))

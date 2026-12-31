from pathlib import Path
from fractions import Fraction as F
from itertools import product
import hashlib,json,time,resource,os
R=Path(__file__).resolve().parent
def save(name,obj):
 with (R/name).open('x') as f:json.dump(obj,f,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
def run():
 t=time.monotonic();os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});resource.setrlimit(resource.RLIMIT_CPU,(5,5));resource.setrlimit(resource.RLIMIT_AS,(67108864,67108864))
 frozen=json.loads((R/'FREEZE.json').read_text())
 for name,h in frozen['files'].items():assert hashlib.sha256((R/name).read_bytes()).hexdigest()==h
 save('RUN_INTENT.json',{'freeze_sha256':hashlib.sha256((R/'FREEZE.json').read_bytes()).hexdigest(),'repeat':False})
 sequences=list(product((-1,1),repeat=3));tables={};terms=0
 for name,h in [('S',F(0)),('H',F(1,4))]:
  table={}
  for x in sequences:
   mass={-1:F(0),1:F(0)}
   for z in sequences:
    w=F(1,2)
    for j in range(3):
     if j:w*=1-h if z[j]==z[j-1] else h
     w*=F(4,5) if z[j]==x[j] else F(1,5)
    mass[z[-1]]+=w;terms+=1
   table[x]=mass
  assert sum(sum(v.values()) for v in table.values())==1;tables[name]=table
 riskstar={k:sum(min(v.values()) for v in table.values()) for k,table in tables.items()}
 def action(k,x):return 1 if tables[k][x][1]>tables[k][x][-1] else -1
 conflict=[x for x in sequences if action('S',x)!=action('H',x)]
 assert set(conflict)=={(1,1,-1),(-1,-1,1)}
 def risk(name,probs):return sum(tables[name][x][1]*(1-pr)+tables[name][x][-1]*pr for x,pr in zip(sequences,probs))
 deterministic=[]
 for bits in product((F(0),F(1)),repeat=8):
  deterministic.append(max(risk(k,bits)-riskstar[k] for k in tables))
 probs=[]
 for x in sequences:
  if x in conflict:probs.append(F(43,107) if x[-1]==1 else 1-F(43,107))
  else:probs.append(F(action('S',x)==1))
 regret={k:risk(k,probs)-riskstar[k] for k in tables}
 assert riskstar=={'S':F(13,125),'H':F(1,5)}
 assert min(deterministic)==F(6,125)
 assert set(regret.values())=={F(516,13375)}
 witness=[]
 for x in conflict:
  row={'observations':list(x)}
  for k in tables:
   m=tables[k][x];row[k]={'event_probability':str(sum(m.values())),'positive_posterior':str(m[1]/sum(m.values())),'weighted_action_gap':str(abs(m[1]-m[-1]))}
  witness.append(row)
 result={'status':'COMPLETE','risk_star':{k:str(v) for k,v in riskstar.items()},'witness':witness,'minimax_randomized_regret':str(F(516,13375)),'randomized_policy_regrets':{k:str(v) for k,v in regret.items()},'deterministic_minimax_regret':str(min(deterministic)),'probability_terms':terms,'deterministic_policies':256,'policy_risk_evaluations':514,'neural_forward':0,'sampled_histories':0,'RNG_calls':0,'training':0,'elapsed_seconds':time.monotonic()-t}
 save('RESULT.json',result);print(json.dumps(result))
if __name__=='__main__':run()


"""Independently replay the issued operator mutations and their held learning curves."""
import collections,json,statistics
from pathlib import Path
r=Path(__file__).resolve().parent/'git-meta-operator'
def get(p):return json.loads(p.read_bytes())
fit=r/'fit';held=r/'terminal-a'
data=get(r/'public'/'transfer.json');log=get(fit/'OBJECTIVE-CALLS.json');genes=get(fit/'GENERATIONS.json')
paid=get(held/'PAID-RECEIPTS.json');census=get(held/'CENSUS.json');start=data['train']+data['fit']
assert len(log)==448 and len(census)==479
def search(rows,g,initial):
 current=tuple(initial);best=rows[0]['brier'];assert tuple(rows[0]['candidate'])==current;history=[current]
 for rd in (0,1):
  parent=current
  for j in range(3):
   e=rows[1+3*rd+j];v=list(parent);axis=(g[0]+rd+j)%3;v[axis]=(v[axis]+1+(g[1]+j*g[2]+rd)%3)%4
   assert e['candidate']==v
   if e['brier']<best:current=tuple(v);best=e['brier']
  history.append(current)
 return history
i=0;inner=0;outer=0
for stage,tr in enumerate(genes['traces']):
 parent_records=[]
 for row in tr['queries']:
  terminal=[]
  for task in (2*stage,2*stage+1):
   batch=log[i:i+7];last=log[i+7];i+=8;inner+=1
   assert list(search(batch,row['operator'],(1,1,1))[-1])==last['candidate'] and last['tag']=='dev-%d-%d-terminal'%(stage,task)
   terminal.append(last['brier'])
  assert abs(sum(terminal)/2-row['mean'])<1e-15
  parent_records.append(dict(candidate=row['operator'],brier=row['mean']))
 assert list(search(parent_records,tr['parent'],tr['parent'])[-1])==tr['child'];outer+=1
assert i==224
curves={};checked=0
for ai,arm in enumerate(['G0','G1','G2','ordinary']):
 taskcurves=[];lookup={v['i']:v['y'] for v in paid if v['arm']==arm};assert len(lookup)==60
 assert all(a['y']==lookup[a['i']] for a in paid)
 originals=get(held/arm/'FROZEN-PREDICTIONS.json')
 for task in range(8):
  runs=log[i:i+7];i+=7;assert all(row['tag']=='fit-transfer-%s-%d'%(arm,task) for row in runs)
  if ai<3:states=search(runs,genes['operators'][ai],(1,1,1))
  else:states=[tuple(min(runs[:n],key=lambda t:t['brier'])['candidate']) for n in (1,4,7)]
  assert list(states[-1])==get(fit/(arm+'.json'))['heads'][task]['theta']
  beta=(sum(row[task] for row in data['labels'])+1)/(start+2);cn=collections.Counter(data['crates'][:start]);cy=collections.Counter()
  for name,yy in zip(data['crates'][:start],data['labels']):cy[name]+=yy[task]
  vals=[]
  for step,theta in enumerate(states):
   a=(1,4,16,64)[theta[0]];mix=(0.,.25,.5,1.)[theta[1]];m=(0,1,4,16)[theta[2]];nobs=collections.Counter();sobs=collections.Counter();loss=[]
   for x,(name,row) in enumerate(zip(data['crates'][start:],census)):
    k=start+x;assert row['i']==k
    prior=(1-mix)*((cy[name]+a*beta)/(cn[name]+a))+mix*beta;pred=(m*prior+sobs[name])/(m+nobs[name]) if m else prior
    if step==2:assert abs(pred-originals[x][task])<1e-14;checked+=1
    loss.append((pred-row['y'][task])**2)
    if k in lookup:nobs[name]+=1;sobs[name]+=lookup[k][task]
   vals.append(statistics.mean(loss))
  taskcurves.append(vals)
 curves[arm]=[statistics.mean(row[k] for row in taskcurves) for k in range(3)]
assert i==448 and checked==4*8*479
result=dict(held_commits=479,new_git_calls=0,terminal_probability_words_checked=checked,operator_selections=outer,inner_dev_searches=inner,cumulative_queries=[1,4,7],mean_held_brier=curves,gain_per_additional_query={k:(v[0]-v[-1])/6 for k,v in curves.items()})
with (r/'OPTIMIZER-REPLAY.json').open('x') as f:json.dump(result,f,sort_keys=True);f.write('\n')
print(json.dumps(result,sort_keys=True))

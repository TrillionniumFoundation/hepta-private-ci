"""Post-disclosure finite-class analysis. Reuse one common set of original paid receipts."""
from collections import Counter,defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path
import hashlib,json,math,statistics,time
p=Path(__file__).resolve().parent/'git-meta-operator';get=lambda f:json.loads(f.read_bytes())
d=get(p/'public'/'transfer.json');root=p/'terminal-a';records=get(root/'CENSUS.json');receipts=get(root/'PAID-RECEIPTS.json');fitp=p/'fit'
cut=d['train'];start=cut+d['fit'];ys=d['labels'];names=d['crates'];options=list(product(range(4),repeat=3));clock=time.process_time_ns()
assert 0<len(ys)==start and len(records)==479
paid={r['i']:r['y'] for r in receipts if r['arm']=='G0'}
def prepare(task,which):
 if which=='validation':
  lo=cut;hi=start;truth=[r[task] for r in ys[lo:hi]];probe={j for j in range(hi-lo) if j%8==int.from_bytes(hashlib.sha256(b'hepta-real-meta-operator-v1'+str(j//8).encode()).digest(),'big')%8}
 else:
  lo=start;hi=len(names);truth=[r['y'][task] for r in records];probe={i-lo for i in paid}
 n=Counter(names[:lo]);ones=Counter();seen=Counter();success=Counter();g=(1+sum(r[task] for r in ys[:lo]))/(lo+2)
 for nm,y in zip(names[:lo],ys[:lo]):ones[nm]+=y[task]
 seq=[]
 for j,(nm,y) in enumerate(zip(names[lo:hi],truth)):
  seq.append((n[nm],ones[nm],seen[nm],success[nm],y))
  if j in probe:
   z=y if which=='validation' else paid[j+lo][task];assert z==y
   seen[nm]+=1;success[nm]+=z
 return seq,g
def errors(theta,window):
 seq,g=window;a=(1,4,16,64)[theta[0]];w=(0.,.25,.5,1.)[theta[1]];m=(0,1,4,16)[theta[2]];err=[]
 for cn,cy,n,s,y in seq:
  base=(1-w)*((cy+a*g)/(cn+a))+w*g;prob=(base*m+s)/(n+m) if m else base;err.append((prob-y)**2)
 return err
val=[];held=[];all_heads=[]
for t in range(8):
 v=prepare(t,'validation');h=prepare(t,'held');val.append({q:sum(errors(q,v))/len(v[0]) for q in options});held.append({q:errors(q,h) for q in options});all_heads.append(min(options,key=val[-1].__getitem__))
def selected(g,t):
 cur=(1,1,1);best=val[t][cur];trans=[]
 for r in (0,1):
  parent=cur
  for j in range(3):
   axis=(g[0]+r+j)%3;q=list(parent);q[axis]=(q[axis]+1+(g[1]+j*g[2]+r)%3)%4;q=tuple(q);trans.append(q)
   if val[t][q]<best:best=val[t][q];cur=q
 return cur,trans
def average(heads):
 return [statistics.mean(held[t][heads[t]][i] for t in range(8)) for i in range(len(records))]
def compare(cur,baseline):
 gain=[a-b for a,b in zip(baseline,cur)];blocks=[statistics.mean(gain[i:i+8]) for i in range(0,len(gain),8)]
 w=sum(v>0 for v in blocks);l=sum(v<0 for v in blocks)
 return dict(w=w,l=l,ties=len(blocks)-w-l,p=str(Fraction(sum(math.comb(w+l,k) for k in range(w,w+l+1)),2**(w+l))))
original=get(root/'RESULT.json');gen=original['train']['generations'];base_heads=[selected((0,0,0),t)[0] for t in range(8)];baseline=average(base_heads)
stats=[];seqs=set();pref=set();terminal_policies=set()
for g in options:
 acts=[selected(g,t) for t in range(8)];heads=tuple(x[0] for x in acts);pred=average(heads);pair=compare(pred,baseline);mean=statistics.mean(pred)
 prefix=tuple(tuple(x[1]) for x in acts);pref.add(prefix);seqs.add(tuple((g[0]+r+j)%3 for r in range(2) for j in range(3))+tuple((g[1]+j*g[2]+r)%3 for r in range(2) for j in range(3)));terminal_policies.add(heads)
 stats.append(dict(g=g,heads=heads,brier=mean,paired=pair,beats_original_three_means_and_sign=mean<min(original['arms'][a]['mean_brier'] for a in ('G0','G1','ordinary')) and Fraction(pair['p'])<=Fraction(1,20)))
for name,g in zip(('G0','G1','G2'),gen):
 found=next(z for z in stats if z['g']==tuple(g));assert abs(found['brier']-original['arms'][name]['mean_brier'])<1e-14
best=min(stats,key=lambda s:s['brier']);oracle_by_target=[min(options,key=lambda q:statistics.mean(held[t][q])) for t in range(8)]
exhaustive=average(all_heads)
audit=dict(same_original_commits=len(records),new_git_calls=0,retrospective=True,ordinary_grid_original=original['arms']['ordinary']['mean_brier'],literal_operators=len(options),distinct_operator_programs=len(seqs),distinct_actual_proposal_traces=len(pref),distinct_eight_policy_tuples=len(terminal_policies),
           eligible_by_original_means_and_sign=sum(o['beats_original_three_means_and_sign'] for o in stats),min_brier_operator=best,min_p_vs_g0=str(min(Fraction(o['paired']['p']) for o in stats)),better_mean_vs_g0=sum(o['brier']<statistics.mean(baseline) for o in stats),
           complete_64_point_validation_search=statistics.mean(exhaustive),full_grid_selected=all_heads,omniscient_per_target_bound=statistics.mean(average(oracle_by_target)),retrospective_scored_rows=64*8*(len(records)+d['fit']),cpu_ns=time.process_time_ns()-clock)
with (p/'FINITE-OPERATOR-CLASS.json').open('x') as f:json.dump(dict(summary=audit,rows=stats),f,sort_keys=True);f.write('\n')
print(json.dumps(audit,sort_keys=True))

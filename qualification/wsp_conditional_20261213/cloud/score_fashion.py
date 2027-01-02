"""Select on 5980 validation observations and report selected test counts on 10000 held out."""
from pathlib import Path
import numpy as np,json,sys
a=json.load(open(sys.argv[1]));assert a['complete'] and len(a['runs'])==12
rows=[r for r in a['runs'] if r['target']]
controls=[r for r in a['runs']if not r['target']]
counts=np.array([598,1000])[:,None]
out={'seeds':sorted(set(r['seed'] for r in rows)), 'partial_or_better':sum(bool(set(r['target'])&set(r['located'])) for r in rows),'exact':sum(r['target']==r['located'] for r in rows),'hits':sum(len(set(r['target'])&set(r['located']))for r in rows),'spurious':sum(len(set(r['located'])-set(r['target']))for r in a['runs']),'controls':len(controls),'false_edits':sum(bool(r['located'])for r in controls),'methods':{}}
def stats(m):
 v=[]
 for r in rows:
  experiments=np.asarray([r['base']]+r['arms'][m],float)/counts
  base=experiments[0]
  delta=experiments-base
  valid=(delta[:,0].min(1)>=-.020000001)
  chosen=int(np.argmax(np.where(valid,delta[:,0].mean(1),-np.inf)))
  e=delta[chosen];gain=e[1].mean()*100
  v.append(dict(seed=r['seed'],target=r['target'],located=r['located'],selected=chosen,base=base[1].mean()*100,test=experiments[chosen,1].mean()*100,gain=gain,worst=e[1].min()*100,strict=bool(e[1].min()>=-.020000001 and gain>1e-10)))
 return dict(rows=v,average_pp=np.mean([q['gain']for q in v]),accepted=sum(q['selected']>0 for q in v),retained=sum(q['strict']for q in v))
for k in rows[0]['arms']:
 m=stats(k);out['methods'][k]=m
 print(k,m['average_pp'],m['accepted'],m['retained'])
print({k:v for k,v in out.items()if k!='methods'})
Path(sys.argv[2]).write_text(json.dumps(out,indent=2)+'\n')

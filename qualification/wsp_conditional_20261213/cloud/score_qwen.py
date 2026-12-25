"""Score teacher-forced final sequences with paired question-level uncertainty."""
import json,sys,numpy as np
from pathlib import Path
a=json.load(open(sys.argv[1]))
assert a['stage']=='complete' and len(a['arms'])==7 and a['n']==500
assert a['arms']['base']['rows']==a['arms']['restore']['rows']
assert all(v['source']==v['restored'] for v in a['matrices'])
out={k:a[k] for k in ['torch','lib','ref','matrices','data','device']}
out['results']={}
b=np.random.default_rng(1300017).integers(0,500,(10000,500))
for k,v in a['arms'].items():
 n,s,first,c,one,full=np.asarray(v['rows']).T
 assert np.all(n>0) and np.all(c<=n) and np.all(full==(c==n))
 if k=='base':base=s/n;f=full;counts=n
 assert np.array_equal(n,counts)
 delta=s/n-base
 r=dict(answer_nll=float((s/n).mean()),tokens=int(n.sum()),micro_nll=float(s.sum()/n.sum()),first_nll=float(first.mean()),correct_tokens=int(c.sum()),first_hits=int(one.sum()),all_argmax=int(full.sum()),gained=int(sum(full>f)),lost=int(sum(full<f)),paired=float(delta.mean()),ci95=np.quantile(delta[b].mean(1),[.025,.975]).tolist(),seconds=v['seconds'])
 out['results'][k]=r
 print(k,r['first_hits'],r['all_argmax'],r['answer_nll'],r['paired'],r['ci95'])
Path(sys.argv[2]).write_text(json.dumps(out,indent=2)+'\n')

"""Pair by original problem. No speaker, timing or logit selection from held-out problems."""
import json,gzip,csv,hashlib
from pathlib import Path as P
import numpy as np
D=P(__file__).resolve().parent
def read(n):
 src={'kaggle':'matched.py','colab':'matched_colab2.py','strong_kaggle':'strong.py'}[n]
 m=json.load(open(D/(n+'.json')))
 b=(D/(n+'.json.gz')).read_bytes()
 assert m['output_sha256']==hashlib.sha256(b).hexdigest()
 hashed=(D/src).read_bytes()
 assert m['intent_hash']==m['source_sha256'] and m['source_sha256'] in (hashlib.sha256(hashed).hexdigest(),hashlib.sha256(hashed+b'\n').hexdigest())
 q=json.loads(gzip.decompress(b));assert q['stage']=='complete' and q['restored'] and q['cuda']
 assert q['arms']['base']['margin']==q['arms']['restore']['margin']
 assert [int(x['changed']) for x in q['matrices']]==[65260,64928]
 return q
def run():
 out=[];record={}
 for provider in ('colab','kaggle'):
  m=read(provider);tr,va,te=m['split']
  assert len(tr)==len(va)==32 and len(te)==247 and sorted(tr+va+te)==list(range(311))
  z={k:np.asarray(v['margin'],dtype=float).reshape(-1,2)for k,v in m['arms'].items()}
  if provider=='kaggle' and (D/'strong_kaggle.json.gz').exists():
   q=read('strong_kaggle');assert q['split']==m['split']
   for k,v in q['arms'].items():
    a=np.asarray(v['margin'],dtype=float).reshape(-1,2)
    if k in z:
     assert np.allclose(a,z[k],equal_nan=True,rtol=0,atol=1.e-6)
    else:z[k]=a
   for k in ('base','edit'):z[k+'_debias']=z[k]-q[k+'_bias']
  def metrics(a,ids):
   u=a[ids]*[1,-1]
   return {'nll':np.logaddexp(0.,-u).mean(1),'both':(u>0).all(1).astype(float),
      'ordered':(u.sum(1)>0).astype(float)+.5*(u.sum(1)==0),'choice':(u>0).mean(1)+.5*(u==0).mean(1)}
  fam={'direct':['base','half','edit','only15','only19'],'bp':['base']+[k for k in z if k.startswith(('PGD','small','adam'))]}
  choices={k:min(v,key=lambda i:metrics(z[i],va)['nll'].mean())for k,v in fam.items()}
  record[provider]=dict(selected=choices,device=m['device'],n=len(te))
  boot=np.random.default_rng(14027).integers(len(te),size=(12000,len(te)))
  baseline=metrics(z['base'],te)
  for n,x in z.items():
   v=metrics(x,va);t=metrics(x,te)
   row=dict(provider=provider,arm=n,val_nll=float(v['nll'].mean()))
   for key,vec in t.items():
    d=vec-baseline[key]
    lo,hi=np.percentile(d[boot].mean(1),[2.5,97.5])
    row[key]=vec.mean();row[key+'_delta']=d.mean();row[key+'_lo']=lo;row[key+'_hi']=hi
   row['wins_both']=int((t['both']>baseline['both']).sum());row['losses_both']=int((t['both']<baseline['both']).sum())
   row['num_both']=int(t['both'].sum())
   out.append(row)
 print(record)
 with (D/'metrics.csv').open('w',newline='')as f:
  w=csv.DictWriter(f,list(out[0]));w.writeheader();w.writerows(out)
 (D/'selection.json').write_text(json.dumps(record,indent=2)+'\n')
if __name__=='__main__':run()

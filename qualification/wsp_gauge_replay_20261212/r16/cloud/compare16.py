"""Check cloud receipts. Resample intact questions, preserving paired output orders."""
from pathlib import Path
import json, gzip, hashlib, csv
import numpy as np
from scipy.stats import binomtest
P=Path(__file__).resolve().parent
S={"qindep":"independent","qdecode":"decode","qlong":"long","qmatched":"matched16","qdigits":"digits"}
def h(b):return hashlib.sha256(b).hexdigest()
def read(k):
 m=json.loads((P/(k+".json")).read_bytes())
 assert m['state']=='COLLECTED' and m['intent_hash']==m['source_sha256']==h((P/(S[k]+'.py')).read_bytes())
 b=(P/(k+'.json.gz')).read_bytes()
 assert m['output_sha256']==h(b)
 d=json.loads(gzip.decompress(b))
 if k in ('qindep','qdecode','qlong'):
  assert d['stage']=='complete'and d['cuda']and d['restored'] and d['device']=='Tesla T4'
  assert d['ref']=='2fc06364715b967f1860aea9cf38778875588b17'
  assert all(a['source']==a['restored'] for a in d['matrices'])
  assert [a['changed'] for a in d['matrices']]==[65260,64928]
 return d
def ci(x):
 a=np.random.default_rng(31891).integers(0,len(x),(25000,len(x)))
 return np.percentile(x[a].mean(1),[2.5,97.5])
def compare(group,values):
 rows=[]
 for key,m in values.items():
  for metric,X in m.items():
   diff=X.astype(float)-values['base'][metric].astype(float);a,b=ci(diff)
   pos=int((diff>0).sum());neg=int((diff<0).sum())
   rows.append(dict(group=group,arm=key,metric=metric,n=len(diff),mean=float(X.mean()),change=float(diff.mean()),lo=a,hi=b,up=pos,down=neg,p_sign=binomtest(pos,pos+neg).pvalue if pos+neg else 1))
 return rows
def generate(k):
 d=read(k)
 out={}
 for j,z in d['arms'].items():
  x=z['rows']
  assert all((248069 in r['ids'])==r['closed'] for r in x)
  a={q:np.array([r[q]for r in x])for q in ['tokens','closed','eos','correct','repeat']}
  # The entire thought is scored only as a diagnostic. Require a post-thought box for the endpoint.
  ok=[];single_brace=[]
  for (l,r),w in zip(d['pairs'],x):
   u=w['ids'];u=u[u.index(248069)+1:] if w['closed']else []
   want=[76367,90]+[15+int(d)for d in str(l+r)]+[92]
   box=any(u[t:t+len(want)]==want for t in range(len(u)))
   single_brace.append(w['eos'] and w['correct'] and box)
   # The decoder checks the final complete boxed answer. The BPE closing token can
   # merge with math delimiters. Check the digit sequence after the actual end of thought.
   last=max([i for i,tok in enumerate(u)if tok==76367], default=-1)
   box=last>=0 and u[last:last+len(want)-1]==want[:-1] and last+len(want)-1<len(u) and u[last+len(want)-1] not in range(15,25)
   ok.append(w['eos'] and w['correct'] and box)
  a['isolated_closing_brace']=np.array(single_brace)
  a['after_think_exact']=np.array(ok)
  out[j]=a
 return compare(k,out)
def choice():
 d=read('qindep');tr,va,te=d['split']
 assert (len(tr),len(va),len(te))==(32,32,96)and len(set(tr+va+te))==160
 assert d['arms']['restore']['margin']==d['arms']['base']['margin']
 val={};res={}
 for name,a in d['arms'].items():
  z=np.array(a['margin'],float).reshape(-1,2)*[1,-1]
  assert np.isfinite(z[va+te]).all()
  val[name]=np.logaddexp(0,-z[va]).mean()
  x=z[te];e=x.sum(1)
  res[name]=dict(nll=np.logaddexp(0,-x).mean(1),both=(x>0).all(1),
                  order=(e>0)+.5*(e==0),choice=((x>0)+.5*(x==0)).mean(1))
 menu={'edit':['base','edit','recover'],'analytic':['base']+[k for k in val if k.startswith('analytic')],
       'bp':['base','small1','small3','adam1','adam3']}
 picks={g:min(keys,key=val.get)for g,keys in menu.items()}
 r={g:res[k]for g,k in picks.items()}
 primary={}
 for k in res['base']:
  e=r['analytic'][k].astype(float)-r['bp'][k].astype(float)
  primary[k]=[float(e.mean()),*ci(e)]
 summary=dict(validation=val,menu=menu,picks=picks,analytic_minus_bp=primary,seconds=d['fit_seconds'],bp_steps=d['bp'],independent=d['recovery'],pooled=read('qdecode')['recovery'])
 return compare('math',res),summary
if __name__=='__main__':
 rows,s=choice()
 for k in ['qdecode','qlong']:rows.extend(generate(k))
 s['failed_compute']=read("qmatched")['failure'][0]
 if (P/'qdigits.json').exists():
  d=read('qdigits')
  if d.get('stage')=='complete':
   z=d['rows'];assert len(z)==126
   sub=[]
   for r in [1,.05,.2]:
    w=[a for a in z if a['ratio']==r];e=np.array([a['pred']for a in w])
    b=np.array([a['base']for a in w])
    g=dict(ratio=r,n=len(w),calls=int(sum(e>=0)),hits=int(sum((e>=0)&(e==[a['k']for a in w]))))
    for k in ['edit','bp']:
     y=np.array([a[k]for a in w]);delta=y-b
     g[k+"_gain"]=delta.mean();g[k+"_harms"]=int(sum(delta.min(1)<-.02))
    sub.append(g)
   s['digits']=sub
  else:s['digits']=d.get('failure')
 with (P/'cloud_metrics.csv').open('w',newline='')as f:
  writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
 (P/'cloud_summary.json').write_text(json.dumps(s,indent=2)+'\n')
 print(s["picks"],s['analytic_minus_bp'],s.get('digits'))

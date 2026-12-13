"""Exploratory, after seeing the original probes. Order-paired readout, two forwards."""
import numpy as np, csv
from analyze import read,D
rows=[]
for provider in ('colab','kaggle'):
 q=read(provider);_,v,t=q['split']
 # Flipping the options should reverse A-B. Remove the invariant preference by averaging both orders.
 gaps={k:np.array(x['margin'],dtype=float).reshape(-1,2) for k,x in q['arms'].items()}
 odd={k:(a[:,0]-a[:,1])*.5 for k,a in gaps.items()}
 even={k:(a[:,0]+a[:,1])*.5 for k,a in gaps.items()}
 def loss(n,ids):return np.logaddexp(0.,-odd[n][ids])
 def acc(n,ids):return np.sign(odd[n][ids])*.5+.5
 menus={'direct':['base','only15','only19','half','edit'],'bp':['base']+[n for n in gaps if n.startswith('PGD')]}
 choose={m:min(seq,key=lambda j:loss(j,v).mean()) for m,seq in menus.items()}
 print(provider,choose)
 B=np.random.default_rng(7584).integers(len(t),size=(20000,len(t)))
 for key in odd:
  d=loss(key,t)-loss('base',t);a=acc(key,t)-acc('base',t)
  lo,hi=np.percentile(d[B].mean(1),[2.5,97.5]);l,h=np.percentile(a[B].mean(1),[2.5,97.5])
  rows.append(dict(provider=provider,arm=key,picked=','.join(k for k,x in choose.items() if x==key),val_nll=loss(key,v).mean(),nll=loss(key,t).mean(),nll_delta=d.mean(),lo=lo,hi=hi,acc=acc(key,t).mean(),acc_delta=a.mean(),acc_lo=l,acc_hi=h,abs_even=np.abs(even[key][t]).mean(),abs_odd=np.abs(odd[key][t]).mean()))
with open(D/'symmetry.csv','w',newline='')as f:
 w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)

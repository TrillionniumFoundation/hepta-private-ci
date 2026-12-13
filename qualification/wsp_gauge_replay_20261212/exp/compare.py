"""Aggregate offline analysis. Private precomputed inputs are not in the public repository."""
from pathlib import Path
import os,sys,json,csv,itertools
for k in ['MKL_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS']: os.environ[k]='1'
import numpy as np
from scipy.special import softmax,log_softmax,logsumexp
from scipy.optimize import minimize
base=Path(__file__).resolve().parents[1]
D=base/'evidence';R=base/'results';R.mkdir(exist_ok=True)
def dump(name,rows):
 with (R/(name+'.csv')).open('w',newline='') as f:
  w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def meta(a):return json.loads(str(a['meta']))
f=np.load(D/'family.npz');m=meta(f);e=np.load(D/'edits.npz');em=meta(e)
s=np.load(D/'score.npz');fm=np.load(D/'sample.npz');idx=f['ix'];good=s['y'][idx]>=0
y=s['y'][idx];day=s['day'][idx]
a0=f['score'][:114,:177].astype(float);yy=f['y']
a=f['score'][:114,177:].astype(float);ref=a[-1];assert np.array_equal(ref,s['z'][32:]) and np.array_equal(ref,e['score'][0]) and np.array_equal(idx,e['ix'])
assert np.array_equal(ref,fm['A_z'])
assert f['t'].max()+316000<s['ts'][idx].min()
delta=np.unique(day);assert len(delta)==10 and good.sum()==378
def nll(a,y):return -log_softmax(a,axis=-1)[:,np.arange(len(y)),y]
def simplex(z,labels,mode):
 # Frank-Wolfe dual gap controls the entire convex hull at the returned point.
 from scipy.optimize import minimize_scalar
 if not len(labels):return np.ones(len(z))/len(z),0.
 n=len(labels);I=np.arange(n);idx=(I,labels);p=softmax(z,axis=-1)[:,I,labels]
 z=z-z[-1:].mean(-1,keepdims=True)
 def fg(w):
  if mode=='prob':
   x=w@p;return -np.log(x).mean(),-(p@(1/x))/n
  u=np.einsum('a,aik->ik',w,z);q=softmax(u,axis=-1)
  val=-log_softmax(u,axis=1)[idx].mean();q[idx]-=1
  return val,np.einsum('ik,aik->a',q,z)/n
 # Use exact line search, selecting a donor/recipient pair by the KKT residual.
 w=np.eye(len(z))[nll(z,labels).mean(1).argmin()]
 for it in range(150):
  val,g=fg(w);j=g.argmin();k=np.where(w>1.e-11,g,-np.inf).argmax()
  if g@w-g[j]<1.e-11 or j==k:break
  d=np.eye(len(z))[j]-np.eye(len(z))[k]
  if fg(w+w[k]*d)[1]@d<=0:alpha=w[k]
  else:alpha=minimize_scalar(lambda b:fg(w+b*d)[0],bounds=(0,w[k]),method='bounded',options={'xatol':1.e-12}).x
  w+=alpha*d
 val,g=fg(w); assert w.min()>=-1.e-8 and abs(w.sum()-1)<1.e-8
 return w,max(float(g@w-g.min()),0.)
def mix(z,w,mode):
 return np.einsum('a,aik->ik',w,z) if mode=='logit' else np.log(np.einsum('a,aik->ik',w,softmax(z,axis=-1)))
def uniform(sel,mode='prob'):return mix(a[sel],np.ones(len(sel))/len(sel),mode)
arms={'source':ref,'first':a[0],'averageP':uniform(np.arange(114)),'averageZ':a.mean(0)}
arms.update(zip(m['cases'],f['score'][114:,177:].astype(float)))
arms.update(zip(em['names'][1:],e['score'][1:].astype(float)))
if (D/'second.npz').exists():
 e2=np.load(D/'second.npz');arms.update(zip(meta(e2)['names'],e2['score'].astype(float)))
prior=lambda labels: (np.bincount(labels,minlength=7)+.5)/(len(labels)+3.5)
arms['uniform']=ref*0;arms['constant177']=ref*0+np.log(prior(yy))
arms['constant12']=ref*0+np.log(prior(yy[np.linspace(0,176,12,dtype=int)]))
arms['biasOnly']=ref+(np.log(prior(yy))-a0[-1].mean(0))
rank=nll(a0,yy).mean(1).argsort()
for j in (1,2,4,8,16,32,64):
 arms['top%d'%j]=uniform(rank[:j])
 arms['trailing%d'%j]=uniform(np.arange(114-j,114))
audit={}
for mode in ('prob','logit'):
 for label,fit,target in [('early',a0,yy),('oracle',a[:,good],y[good])]:
  w,gap=simplex(fit,target,mode);n=label+mode;arms[n]=mix(a,w,mode)
  audit[n]=dict(gap=gap,support=np.where(w>1.e-9)[0].tolist(),value=float(nll(arms[n][None,good],y[good]).mean()))
for label in ('best','top8','hedge','prob','logit'):
 z=np.empty_like(ref)
 for d in delta:
  tr=good&(day<=d-2);te=day==d
  cost=nll(a[:,tr],y[tr]).sum(1)
  if not tr.any():w=np.ones(114)/114
  elif label=='best':w=np.eye(114)[cost.argmin()]
  elif label=='top8':w=np.eye(114)[cost.argsort()[:8]].mean(0)
  elif label=='hedge':w=softmax(-cost)
  else:w=simplex(a[:,tr],y[tr],label)[0]
  z[te]=mix(a[:,te],w,'logit' if label=='logit'else'prob')
 arms['roll_'+label]=z
arms.update({'checkpoint%03d'%i:z for i,z in enumerate(a)})
names=list(arms);Z=np.stack(list(arms.values()));assert np.isfinite(Z).all()
allrows=[];dif=[];daily=[]
M=(delta[:,None]==day)*good;N=M.sum(1)
boot=np.random.default_rng(8952).multinomial(10,[.1]*10,30000)
deletes=np.array([~np.isin(delta,J)for k in range(3)for J in itertools.combinations(delta,k)])
def conditional(z):
 ii,jj=np.triu_indices(len(y),1);ok=(day[ii]==day[jj])&good[ii]&good[jj]&(y[ii]!=y[jj]);i,j=ii[ok],jj[ok]
 true=z[:,i,y[i]]+z[:,j,y[j]];swap=z[:,i,y[j]]+z[:,j,y[i]];g=true-swap
 a=np.logaddexp(0.,-g)-np.log(2.)
 scores=np.stack([a[:,day[i]==d].mean(1) if (day[i]==d).any() else np.zeros(len(z)) for d in delta],1)
 return a.mean(1),g.mean(1),len(i),scores
controls=[]
for readout,z in [('raw',Z),('v8',np.log(fm['alpha']*softmax(Z,axis=2)+fm['beta']))]:
 Q=log_softmax(z,axis=2);p=np.exp(Q)
 loss=-Q[:,np.arange(len(y)),y];brier=((p-np.eye(7)[y])**2).sum(-1)
 cond,margin,nc,cd=conditional(Q)
 choice=p.argmax(2);correct=choice==y
 daily_tan=np.stack([((Q[:,b]-Q[:,b].mean(1,keepdims=True))[:,np.arange(b.sum()),y[b]]).sum(1) for b in M],1)
 audit['oracle_example_'+readout]=float(loss[-114:,good].min(0).mean())
 audit['best_single_'+readout]=float(loss[-114:,good].mean(1).min())
 audit['best_daily_linear_tangent_'+readout]=float(daily_tan[-114:].max(0).sum()/good.sum())
 audit['n_pairs']=nc
 for i,n in enumerate(names):
  row=dict(readout=readout,name=n,nll=loss[i,good].mean(),brier=brier[i,good].mean(),hits=correct[i,good].sum(),changed=(choice[i]!=choice[0]).sum(),nov=loss[i,good&(day<20788)].mean(),dec=loss[i,good&(day>=20788)].mean(),pair_excess=cond[i],pair_margin=margin[i],slope=daily_tan[i].sum()/good.sum())
  allrows.append(row)
  for b in ['source','constant177','biasOnly']+(['BPce256_'+n[3:],'BPsq256_'+n[3:]] if n.startswith('LS_') else []):
   j=names.index(b);d=loss[i]-loss[j];sums=M@d
   l=deletes@sums/(deletes@N);band=np.percentile(boot@sums/(boot@N),[2.5,97.5])
   miss=-Q[i,~good]+Q[j,~good]
   dif.append(dict(readout=readout,name=n,base=b,delta=d[good].mean(),lo=band[0],hi=band[1],del2best=l.min(),del2worst=l.max(),improved_days=int(sum(sums<0)),miss_best=(sums.sum()+miss.min(1).sum())/len(y),miss_worst=(sums.sum()+miss.max(1).sum())/len(y)))
  for j,d in enumerate(delta):daily.append(dict(readout=readout,name=n,day=d,n=N[j],nll=loss[i,M[j]].mean(),pair=cd[i,j],tangent=daily_tan[i,j]/N[j]))
 # Compute historical action path without letting price labels enter the control readout.
 ix=fm['A_ix'];A=fm['A_pay'];U=fm['V'][ix%4]*15/16
 q=np.stack([np.einsum('ark,mak->mar',np.clip(sg*fm['M']-fm['A_cost'][:,None,None]-.1+U[:,:2,None],-4,4),p)for sg in (1,-1)],3)-U[:,1:,None]
 lookup=np.zeros((len(Z),len(A),2),int)
 lookup[:,ix]=np.array([0,1,-1])[np.concatenate([np.zeros(q.shape[:-1]+(1,)),q],3).argmax(3)]
 r=np.full((len(Z),len(A)//4),2,int);act=np.zeros_like(lookup[:,:,0])
 for k in range(4):
  act[:,k::4]=np.where(r,np.take_along_axis(lookup[:,k::4],(r-1)[:,:,None],axis=2)[:,:,0],0)
  r-=abs(act[:,k::4])
 assert r.min()>=0
 for j,lag in enumerate([1,250,1000]):
  for fee in [0,.1,.25,.5]:
   net=np.where(act==0,0.,act*A[:,j,0]-A[:,j,1]-fee).reshape(len(Z),-1,4);l=u=0.
   for k in (3,2,1,0):
    l=np.nan_to_num(np.clip(net[:,:,k]+15/16*l,-4,4),nan=-4.)
    u=np.nan_to_num(np.clip(net[:,:,k]+15/16*u,-4,4),nan=4.)
   for i,n in enumerate(names):
    controls.append(dict(readout=readout,name=n,lag=lag,fee=fee,call=int((act[i]==1).sum()),put=int((act[i]==-1).sum()),change=int((act[i]!=act[0]).sum()),miss=int(np.isnan(net[i]).sum()),known_cash=float(np.nansum(net[i])),lower=l[i].mean(),upper=u[i].mean()))
dump('quality',allrows);dump('paired',dif);dump('days',daily);dump('control',controls)
(R/'hull.json').write_text(json.dumps(audit,indent=2))
(R/'diagnostics.json').write_text(json.dumps(em,indent=2))
print(json.dumps(audit))

"""Intercept-decoupled PRICE experiment. Bias resides outside the trading checkpoint."""
def second():
 h=torch.cat([hidden([x[i:i+1]for x in t],origin)for i in range(len(Y))]).double()
 h=center(h)
 current=w['scorer.3.weight'].double().flatten()+get(origin,p3).reshape(-1)
 B=float(origin[p3+'B'].item())
 day=times//86400000;u=np.unique(day)
 assert len(u)==4
 def solve(h,y,day,diagnose):
  n=len(h);f=F.one_hot(y,7).double();p=(f.sum(0)+.5)/(n+3.5)
  M=h.mean(0);a=h-M
  labels=f-p
  out={}
  def add(name,x,sec=0.):
   out[name]=(x.clone(),p.log()-M@x,float(sec))
  add('intercept',current*0)
  for name,S,T0 in [('global',a,labels),('within',a.clone(),labels.clone())]:
   if name=='within':
    for d in np.unique(day):
     ok=day==d;S[ok]-=S[ok].mean(0);T0[ok]-=T0[ok].mean(0)
   start=st();L=S.flatten(0,1);G=L.T@L;v=L.T@T0.flatten()
   W=p.diag()-p[:,None]*p[None]
   J=(W@S).flatten(0,1);Hess=L.T@J
   setup=st()-start
   r0=float(G.trace()/768)
   # Single-step analytic quadratic models about the prior. No gradients are backpropagated.
   for key,K in [('global_bound',G*.5),('local_fisher',Hess)]:
    for scale in [.1,1.,10.,100.]:
     tic=st()
     r=scale*r0
     x=torch.linalg.solve(K+r*torch.eye(768,dtype=torch.double),v)
     add(name+'_'+key+str(int(10*scale)),x,st()-tic+setup)
   # Same feature map, fixed log prior, quadratic penalty, FISTA with a global curvature bound.
   lm=float(torch.linalg.eigvalsh(G)[-1])
   for scale in [.1,1.,10.,100.]:
    tic=st();r=scale*r0;Lips=.5*lm+r
    x=torch.zeros_like(current);th=x.clone().requires_grad_()
    for k in range(1,257):
     z=p.log()+S@th
     # Recover the exact within-day linear term by adding a zero-mean feature control.
     loss=F.cross_entropy(z,y,reduction='sum')+.5*r*th.square().sum()
     loss.backward()
     with torch.no_grad():
      xx=th-th.grad/Lips
      th.copy_(xx+(k-1)/(k+2)*(xx-x));x=xx.clone()
     th.grad=None
    add(name+'_BP'+str(int(10*scale)),x,st()-tic+setup)
   guard()
  return out
 train=solve(h,Y,day,True)
 # Prequential menu selection within early block only. Fold 2 has a single time stamp.
 losses={n:[] for n in train}
 for d in u[1:]:
  ii=day<d;val=day==d
  selected=solve(h[ii],Y[ii],day[ii],False)
  for n,(x,b,tic)in selected.items():
   losses[n].append(float(F.cross_entropy(h[val]@x+b,Y[val],reduction='sum')))
 choices={}
 for k,patt in [('direct','_BP'),('BP','_BP')]:
  avail=[n for n in train if n=='intercept' or (patt in n)==(k=='BP')]
  choices[k]=min(avail,key=lambda n:sum(losses[n]))
 q=np.random.default_rng(8952)
 for i in range(8):
  d=Y.clone()
  for k in u:
   v=np.where(day==k)[0];d[v]=Y[q.permutation(v)]
  # Negative control on exactly the same within-day features, reg=10.
  S=h.clone()
  for k in u:S[day==k]-=S[day==k].mean(0)
  L=S.flatten(0,1);G=L.T@L;g=L.T@F.one_hot(d,7).double().flatten()
  x=torch.linalg.solve(G*.5+(10*G.trace()/768)*torch.eye(768,dtype=torch.double),g)
  train['shuffle'+str(i)]=(x,train['intercept'][1]-h.mean(0)@x,0.)
 scores=[];stats=[];print('chosen',choices,flush=True)
 for name,(x,b,sec) in train.items():
  # d = new total row - frozen base. Only explicit PRICE A is rewritten.
  key=p3+'A';q=dict(origin);q[key]=((x-w['scorer.3.weight'].double().flatten())/B)[None].float()
  raw=encode(q);q=load(raw);a=score_a(q)
  residual=H.double()@x
  err=float((center(a.double())-center(residual)).abs().max())
  pred=a.double()+b.float()
  assert err<.003
  scores.append(pred.numpy())
  stats.append(dict(name=name,changed=int((q[key]!=origin[key]).sum()),norm=float((x-current).norm()),err=err,time=sec,sha=sha(raw),intercept=b.float().tolist()))
  with tempfile.TemporaryFile() as tmp:
   tmp.write(raw);tmp.seek(0);checkq=load(tmp.read())
   assert torch.equal(score_a(checkq),a)
   checkq[key]=origin[key]
   tmp.seek(0);tmp.write(encode(checkq));tmp.seek(0);assert tmp.read()==source
 assert pin(cfg['latest']['path'],sha(source))==source
 export("second.npz",dict(score=np.stack(scores),ix=ix,meta=json.dumps(dict(names=['ext_'+k for k in train],stats=stats,choices=choices,losses=losses))))
second()

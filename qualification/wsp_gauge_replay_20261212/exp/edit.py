# Only PRICE scorer.3.A is changed. All arms start from the same loaded file.
def solve():
 h=torch.cat([hidden([x[i:i+1]for x in t],origin)for i in range(len(Y))]).double()
 z=center(t[5].double()); h=center(h)
 h0=h.mean(0); z0=z.mean(0)
 B=origin[p3+'B'].double().item()
 W=origin[p3+'A'].double().flatten()*B
 base=w['scorer.3.weight'].double().flatten()+W
 I=torch.eye(768,dtype=torch.double)
 prior=((torch.bincount(Y,minlength=7)+.5)/(len(Y)+3.5)).double()
 target=prior.log()-prior.log().mean()
 proj=torch.linalg.pinv(h0,rtol=1.e-7)
 P0=I-proj@h0
 a=proj@(target-z0)
 L=h.reshape(-1,768); y=F.one_hot(Y,7).double()
 # Fit the time component after removing all seven class means.
 G=(L@P0).contiguous()
 V=(y-y.mean(0)).reshape(-1)
 K=G.T@G
 def apply(A,b,R=None):
  x=torch.linalg.solve(A,b)
  if R is None or x.norm()<=R:return x,0.
  val,U=torch.linalg.eigh(A);p=b@U
  lo,hi=0.,float(b.norm())/R
  for _ in range(64):
   md=(lo+hi)/2
   if (p/(val+md)).norm()>R:lo=md
   else:hi=md
  return U@(p/(val+hi)),hi
 arms={};meta={}
 def add(n,d,sec=-1.,**kwargs):
  arms[n]=d.detach()
  meta[n]=dict(time=sec,**kwargs)
 add('source',torch.zeros_like(a))
 add('priorMatch',a);add('remove',-base);add('priorOnly',proj@target-base)
 add('priorResid25',proj@target-base+.25*(P0@base))
 add('priorResid50',proj@target-base+.5*(P0@base))
 add('doubleMean',a*2)
 add('shuffledMean',proj@(target.roll(2)-z0))
 add('normRandom',torch.randn(768,dtype=torch.double,generator=torch.Generator().manual_seed(18952))*a.norm()/768**.5)
 for mode in ['raw','time']:
  # Same feasible set for closed-form projected ridge, SGD on squared loss and CE.
  X=L if mode=='raw' else G
  b=((target-z)+7*(y-y.mean(0))).flatten() if mode=='raw' else (7*V-(z-z0).flatten())
  r=0.1*(X.square().sum()/768)
  gram=X.T@X+r*I;rhs=X.T@b
  vals,U=torch.linalg.eigh(gram);c=rhs@U
  for R in (.00258,.0258,.129,.4128):
   key=mode+'_'+str(R)
   start=st();step,lam=apply(gram,rhs,R)
   add('LS_'+key,step,st()-start,kkt=float(((gram+lam*I)@step-rhs).norm()/rhs.norm()),lambda_=lam)
   for lossname in ['sq','ce']:
    th=torch.zeros_like(a,requires_grad=True);tm=st()
    for k in range(1,257):
     if lossname=='sq':loss=.5*((X@th-b).square().sum()+r*th.square().sum())
     else:loss=F.cross_entropy(z+(X@th).reshape(-1,7),Y)
     loss.backward()
     with torch.no_grad():
      if lossname=='sq':th-=th.grad/vals[-1]
      else:th-=th.grad*((R*.5/k**.5)/(th.grad.norm()+1.e-18))
      th*=min(1.,R/max(th.norm().item(),1.e-18))
      if k in (1,256):add('BP'+lossname+str(k)+'_'+key,th.clone(),st()-tm)
     th.grad=None
    guard()
 # Full, identifiable minimum-norm prior correction followed by partial fitting of time residual.
 for ratio in (1.,10.,100.):
  r=ratio*float(K.trace())/768
  s0=st()
  d=torch.linalg.solve(K+r*I,G.T@(7*V))
  add('res'+str(int(ratio)),proj@target-base+d,st()-s0)
  add('onlytime'+str(int(ratio)),d)
 # Multinomial representation control. Same initial uniform scores, frozen prior, same l2 penalty.
 for ratio in (1.,10.,100.):
  r=ratio*float(K.trace())/768
  th=torch.zeros_like(a,requires_grad=True)
  s0=st()
  for k in range(256):
   q=target+(G@th).reshape(-1,7)
   loss=F.cross_entropy(q,Y,reduction='sum')*7+r/2*th.square().sum()
   loss.backward()
   with torch.no_grad():th-=th.grad/(3.5*torch.linalg.matrix_norm(K,ord='fro')+r)
   th.grad=None
  add('regCE'+str(int(ratio)),proj@target-base+th,st()-s0)
 out=[];gout=[];diag={}
 print('start replay',len(arms),flush=True)
 for name,delta in arms.items():
  guard()
  key=p3+'A'; q=dict(origin);q[key]=(origin[key].double()+delta/B).float()
  b=encode(q);q=load(b)
  assert all(torch.equal(q[k],origin[k]) for k in q if k!=key)
  changed=((q[key]!=origin[key]).sum().item())
  err=(q[key].double().flatten()*B-W)-delta
  a1=score_a(q)
  u=logits(hidden(g,q),q);act0=act(g[4],u,q)
  train=rowfn(hidden(t,q),q)
  diag[name]=dict(**meta[name],norm=float(delta.norm()),rel=float(delta.norm()/base.norm()),changed=changed,error=float(err.norm()),sha=sha(b),
    early=float(F.cross_entropy(train,Y)),shift=float((h0@delta).norm()),resid=float((G@delta).norm()),
    match=float((center(train).double().mean(0)-target).norm()),argg=int((u.argmax(1)!=g[5].argmax(1)).sum()),
    gate=int((act0.argmax(1)!=g[6].argmax(1)).sum()),amax=float((act0-g[6]).abs().max()))
  out.append(a1.numpy());gout.append(u.numpy())
  # Serialize to an anonymous file, reopen, restore and compare every byte.
  with tempfile.TemporaryFile() as f:
   f.write(source);f.seek(0);f.write(b);f.seek(0);e=load(f.read())
   assert torch.equal(score_a(e),a1)
   e[key]=origin[key]
   f.seek(0);f.write(encode(e));f.seek(0);assert f.read()==source
 assert pin(cfg['latest']['path'],sha(source))==source
 obj=dict(names=list(arms),methods=diag,prior=prior.tolist(),r=int(torch.linalg.matrix_rank(h0,rtol=1.e-7)),Perr=float((h0@P0).norm()),base=float(base.norm()),z0=z0.tolist())
 export("edits.npz",dict(ix=ix,score=np.stack(out),meta=json.dumps(obj)))
 export("grid.npz",dict(ts=g[0].numpy(),score=np.stack(gout)))
 print('complete',len(out),float(a.norm()),float(base.norm()),float((h0@P0).norm()),max(v['gate'] for v in diag.values()),flush=True)
solve()

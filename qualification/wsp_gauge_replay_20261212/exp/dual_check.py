"""Hindsight minimum norm via a regularization path. No model produced."""
def solve_crossing():
 labels=np.asarray(cfg['replay'],dtype=np.int64)
 assert sha(labels.astype('<i8').tobytes())==cfg['replay_sha256']
 assert np.array_equal(np.asarray(ix),labels[:,0])
 y=labels[:,1];good=y>=0;assert sum(good)==378
 x=H.double()[good].numpy();k=y[good];n=len(k);r=np.arange(n)
 z=expect.double()[good].numpy();z-=z.mean(1,keepdims=True)
 x-=x.mean(1,keepdims=True)
 X=x.reshape(-1,768).copy()
 prior=np.bincount(Y.numpy(),minlength=7)+.5;prior/=prior.sum()
 target=-np.log(prior[k]).mean()
 lower=0.;upper=None;latest=None
 def assess(u,hessian=True):
  zz=z+(X@u).reshape(n,7)
  zz-=zz.max(1,keepdims=True)
  P=np.exp(zz);d=P.sum(1)
  val=(np.log(d)-zz[r,k]).mean()
  P/=d[:,None]
  A=None
  if hessian:
   mean=(P[:,None,:]@x)
   a=P[:,:,None]*(x-mean)
   A=(X.T@a.reshape(-1,768))/n
  P[r,k]-=1
  grad=(P.ravel()@X)/n
  return val,grad,A
 u=np.zeros(768);path=[]
 lowlog=None;highlog=None;diag=np.diag_indices(768)
 for step in range(42):
  guard()
  ell=(-1.-step) if lowlog is None else (highlog+lowlog)*.5
  lam=10**ell
  for s in range(36):
   val,g,M=assess(u);grad=g+lam*u
   M[diag]+=lam
   p=np.linalg.solve(M,grad)
   if float(grad@p)<1.e-18:break
   d=1.
   for j in range(42):
    w0=u-d*p;loss=assess(w0,False)[0]
    if loss-val+.5*lam*((w0-u)@(w0+u))<=-.0001*d*(grad@p)+1.e-14:break
    d*=.5
   assert j<41
   u=w0
  val,g,_=assess(u,False);ns=float(norm(u))
  lower=max(lower,float((val-target-g@u)/norm(g)))
  if val<target-1.e-11:
   lowlog=ell
   if upper is None or ns<upper:latest=u.copy()
   upper=min((upper if upper is not None else ns),ns)
  else:highlog=ell
  path.append(dict(lambda_=lam,value=val,norm=ns,steps=s+1,residual=norm(g+lam*u),lower=lower,upper=upper))
  if upper is not None and upper-lower<1.e-5*upper:break
  if ell<-15:break
 assert upper is None or lower<upper+1.e-5
 assert pin(cfg['latest']['path'],sha(source))==source
 # Independent long-double audit uses raw hidden tensors, entropy and a Fenchel feasible point.
 assert latest is not None
 LD=np.longdouble
 h=H.double()[good].numpy().astype(LD)
 src=expect.double()[good].numpy().astype(LD)
 score=src+(h@latest.astype(LD))
 score-=score.max(1,keepdims=True)
 p=np.exp(score);p/=p.sum(1,keepdims=True)
 a=p.copy();a[r,k]-=1
 c=(a*src-p*np.log(p)).sum()/n
 w=(a.flatten()@h.reshape(-1,768))/n
 tau=-np.log((np.bincount(Y.numpy(),minlength=7).astype(LD)+.5)[k]/LD(180.5)).mean()
 actual=-np.log(p[r,k]).mean()
 ratio=(c-tau)/norm(w)
 assert ratio<=norm(latest) and abs(float(ratio)-lower)<1.e-4 and actual<tau
 out=dict(target=float(tau),slope=float(norm(w)),fenchel_intercept=float(c),minimum_possible_radius=float(ratio),
          feasible_loss=float(actual),feasible_radius=float(norm(latest)),mantissa=int(np.finfo(LD).nmant))
 print(json.dumps(out,allow_nan=False))
solve_crossing()

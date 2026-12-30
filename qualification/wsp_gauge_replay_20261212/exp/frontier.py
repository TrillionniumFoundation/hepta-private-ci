"""Convex support bounds for the frozen hidden row, diagnostic labels only.
Combine with pocket.py and the output of make_frontier.py. Never serialize a hindsight model."""
def frontier():
 labels=np.asarray(cfg['replay'],dtype=np.int64)
 assert sha(labels.astype('<i8').tobytes())==cfg['replay_sha256']
 assert np.array_equal(np.asarray(ix),labels[:,0])
 y=labels[:,1];good=y>=0;assert sum(good)==378
 x=H.double()[good].numpy();k=y[good]
 z=expect.double()[good].numpy();assert z.shape==(378,7)
 X=x-x.mean(1,keepdims=True)
 X=X.reshape(-1,768).copy();n=len(k);r=np.arange(n)
 Z=z-z.mean(1,keepdims=True)
 # Absolute KKT gap derived by minimizing the supporting plane on the whole sphere.
 def calc(u):
  zz=Z+(X@u).reshape(n,7)
  zz-=zz.max(1,keepdims=True)
  P=np.exp(zz);d=P.sum(1)
  val=(np.log(d)-zz[r,k]).mean()
  P/=d[:,None];P[r,k]-=1
  return val,(P.ravel()@X)/n
 L=float(np.linalg.eigvalsh(X.T@X)[-1]/(2*n))
 initial=np.zeros(768);v0,g0=calc(initial)
 row=w['scorer.3.weight'].double().flatten().numpy()+get(origin,p3).reshape(-1)
 # Spectral support lower bound on the minimum radius reaching any given scalar loss.
 counts=np.bincount(Y.numpy(),minlength=7)+.5;prior=counts/counts.sum()
 floor=-np.log(prior[k]).mean()
 out=dict(n=n,baseline=v0,lipschitz=L,prior=floor,initial_floor_radius=max(0.,(v0-floor)/norm(g0)),row_norm=norm(row),minima=[])
 # Margin radii for correcting a single erroneous argmax, exact to the reference winner for pairwise comparisons.
 zt=Z.argmax(1);gaps=Z[r,zt][:,None]-Z
 den=norm(x-x[r,zt][:,None],axis=2);margins=gaps/np.where(den>0.,den,np.inf)
 margins[r,zt]=np.inf
 out['min_flip']=float(margins.min())
 err=k!=zt
 out['min_correct_vs_winner']=float(margins[r[err],k[err]].min())
 for R in [.00258,.0258,.129,.4128,1.,2.,4.]:
  guard();low=-1.e50;upper=1.e50
  v=initial.copy();a=v;best=v;tr=0.
  for it in range(801):
   val,grad=calc(v)
   if norm(v)<=R*(1+1.e-12) and val<upper:upper=val;best=v.copy()
   lb=val-grad@v-R*norm(grad)
   low=max(low,lb)
   if norm(grad)>0:tr=max(tr,(val-grad@v-floor)/norm(grad))
   if upper-low<1.e-8:break
   b=v-grad/L
   b*=min(1.,R/max(norm(b),1.e-18))
   v=b+(it/(it+3))*(b-a);a=b
   # All extrapolates give dual bounds, feasible projected steps give primal upper bounds.
   if it%10==9:
    vb,gb=calc(b)
    if vb<upper:upper=vb;best=b.copy()
    low=max(low,vb-gb@b-R*norm(gb))
  assert norm(best)<=R+1.e-10 and upper>=low-1.e-11
  hit_bound=int((~err).sum()+(margins[r[err],k[err]]<=R).sum())
  out['minima'].append(dict(radius=R,lower=low,upper=upper,iterations=it,gap=upper-low,crossing_lower_radius=tr,max_hits_bound=hit_bound,possible_flips=int((margins.min(1)<=R).sum())))
  initial=best
 assert pin(cfg['latest']['path'],sha(source))==source
 print(json.dumps(out,allow_nan=False))
frontier()

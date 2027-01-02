"""Second-order exclusion, with interval upper bounds on the angular maximization."""
# Run via compose.py. All bounds concern the exact-real, cached residual extension.
import math
sel=(np.arange(935)>=453)&(Y.numpy()>=0)
J=t.where(t.tensor(sel))[0]
x=x[J].double().numpy();s=s[J].double().numpy();h=h[J].double().numpy()
w=W[:4].numpy();Q=np.eye(4) if cfg.get('free_front',False) else U.numpy();y=Y[J].numpy();z=z[J].double().numpy()
fp=(.5*(1+t.erf(t.from_numpy(s)/math.sqrt(2)))).numpy()+s*np.exp(-s*s/2)/math.sqrt(2*math.pi)
xx=np.einsum('ijk,ijk->ij',x,x)
n=np.arange(len(y));top=z.argmax(1);bad=top!=y
def per(A,C):
 return A[n,C]
def derivative(k):return ((per(fp,k)*w)@Q)[:,:,None]*per(x,k)[:,None,:]
a=np.linalg.norm(per(h,y)-per(h,top),axis=1)
b=np.linalg.norm(derivative(y)-derivative(top),axis=(1,2))
k=.4*abs(w).max()*(per(xx,y)+per(xx,top))
c=1.129*(per(xx,y)**.5+per(xx,top)**.5)
gap=per(z,top)-per(z,y)
# Cauchy-Schwarz + spectral envelope for r^2, then a finer interval upper bound.
d=(k+np.sqrt(k*k+c*c))/2
lin=np.hypot(a,b);idx=np.where(bad)[0]
lower=2*gap[idx]/(lin[idx]+np.sqrt(lin[idx]**2+4*d[idx]*gap[idx]))
N=1024
A=np.sin(np.arange(1,N+1)*math.pi/(2*N));B=np.cos(np.arange(N)*math.pi/(2*N))
def partition(R):
 return (R*(a[idx,None]*B+b[idx,None]*A)+R**2*(k[idx,None]*A**2+c[idx,None]*A*B)).max(1)
def search():
 l=0.;u=1.
 for _ in range(40):
  v=(l+u)/2
  if (partition(v)<gap[idx]).all():l=v
  else:u=v
 return l
# NLL lower bounds from an independent score vector per radius.
def support(q):
 e=(q-np.eye(7)[y])/len(y)
 const=(e*z).sum()-(q*np.log(q.clip(1e-290))).sum()/len(y)
 aa=np.linalg.norm(np.einsum('ic,icd->d',e,h))
 M=np.einsum('ic,icj,jr,icd->jrd',e,fp,Q,x,optimize=True).reshape(4,-1)
 bb=np.linalg.norm(w@M)
 K=.4*(abs(e)*xx).sum()
 return const,aa,bb,K,np.linalg.norm(M,2),1.129*(abs(e)*np.sqrt(xx)).sum()
def bound(R,trial):
 q=np.exp(trial-trial.max(1,keepdims=True));q/=q.sum(1,keepdims=True)
 cc,aa,bb,K,op,old=support(q)
 T=R*A;V=R*B
 penalty=aa*V+bb*T+K*abs(w).max()*T*T+np.minimum(old*T*V,op*T*V+K*T*T*V)
 return float(cc-penalty.max())
def loss(p):return float((np.logaddexp.reduce(p,axis=1)-per(p,y)).mean())
m=np.load(folder/'experiments.npz')
out=dict(n=len(y),errors=int(bad.sum()),r_exact_row=float((gap[idx]/a[idx]).min()),joint_lower_coarse=float(lower.min()),joint_lower_angular=search(),source_nll=loss(z),rows=[])
for R in [.00258,.0258,.129,.4128,2.]:
 r=list(m['names']).index('joint_'+str(R));p=m['z'][r,sel].astype(float)
 out['rows'].append(dict(R=R,eligible=int((partition(R)>=gap[idx]).sum()),real_nll_lb=max(0.,bound(R,z),bound(R,p)),stored_nll=loss(p),new_correct=int((bad&(p.argmax(1)==y)).sum())))
print(json.dumps(out))
# Sharpen by coupling the two markers before applying the GELU bound.
dx=np.linalg.norm(per(x,y)-per(x,top),axis=1)[idx]
ds=abs(per(s,y)-per(s,top))[idx]
xsmall=np.minimum(per(xx,y),per(xx,top))[idx]**.5
delta=per(h,y)-per(h,top)
tail=np.linalg.norm(delta[idx,4:],axis=1)
head=np.linalg.norm(delta[idx,:4],axis=1)
def coupled(R):
 T=R*A;V=R*B
 D=1.129*dx[:,None]*T+np.minimum(.8*ds.max(1)[:,None]*xsmall[:,None]*T,1.258*np.linalg.norm(ds,axis=1)[:,None])
 return (V*np.hypot(tail[:,None],head[:,None]+D)+np.linalg.norm(w)*D).max(1)
l=0.;r=.1
for _ in range(39):
 v=.5*(l+r)
 if (coupled(v)<gap[idx]).all():l=v
 else:r=v
# Physical positive witness for a single correction. Full target-versus-all test.
# No selection or promotion of this hindsight probe as a training result.
j=int(idx[np.argmin(gap[idx]/a[idx])])
proposed=gap[j]*delta[j]/a[j]**2
u=proposed*1.00010
new=z[j]+h[j]@u
u0=origin[q+'A'].clone()
newA=u0+(t.from_numpy(u)/origin[q+'B'].item()).float()[None]
buf=bytearray(source)
i0,i1=meta[q+'A']['data_offsets']
buf[offset+i0:offset+i1]=newA.numpy().tobytes()
with tempfile.TemporaryFile(dir=folder)as f:
 f.write(buf);f.seek(0)
 try:
  edited=load(f.read())
  row=t.from_numpy(h[j]).float()
  actual_score=score(row[None],edited)[0].numpy()
  actual_r=float((eff(edited,q)-eff(origin,q)).norm())
 finally:
  f.seek(0);f.write(source);f.seek(0);assert f.read()==source
assert pin(cfg['adapter'],sha(source))==source
print(json.dumps(dict(coupled_lower=l,first_possible=float(min(gap[idx]/a[idx])),real_correct=int(new.argmax()==y[j]),f32_correct=int(actual_score.argmax()==y[j]),radius=actual_r,real_margin=float(new[y[j]]-max(np.delete(new,y[j]))),actual_margin=float(actual_score[y[j]]-max(np.delete(actual_score,y[j]))),eligible=[int((coupled(R)>=gap[idx]).sum())for R in [.00258,.0258,.075,.08,.085,.087,.088,.089,.1,.129]],restored=True)))
# Close the one remaining pair with a global quadratic majorant. Analytic
# derivatives are used here only to bound a hindsight diagnostic.
rtest=.08805
active=idx[coupled(rtest)>=gap[idx]]
assert len(active)==1 and active[0]==j
K=np.array([y[j],top[j]]);X=x[j,K];S=s[j,K];D=h[j,K][0]-h[j,K][1];sign=np.array([1.,-1.])
def gelu(a):
 return .5*a*(1+t.erf(t.tensor(a)/math.sqrt(2)).numpy())
def deriv(a):
 return .5*(1+t.erf(t.tensor(a)/math.sqrt(2)).numpy())+a*np.exp(-a*a/2)/math.sqrt(2*math.pi)
def fun(u):
 L=u[:-1];v=u[-1];v4=v[:4]+w
 vshift=S+X@L.T@Q.T
 inc=sign@(gelu(vshift)-gelu(S))
 val=v@D+v4@inc-gap[j]
 dv=D.copy();dv[:4]+=inc
 dl=(sign[:,None]*deriv(vshift)*v4@Q).T@X
 return val,np.vstack((dl,dv))
def optimize(R):
 # For any admissible pair, a uniform operator-norm bound on the Hessian blocks.
 boundxx=.8*np.sum(X**2)*(max(abs(w))+R)
 boundxv=1.129*np.linalg.norm(X,axis=1).sum()
 L=.5*(boundxx+math.hypot(boundxx,2*boundxv))
 u=np.zeros((Q.shape[1]+1,768))
 for it in range(80):
  val,g=fun(u)
  u=R*g/np.linalg.norm(g)
 u*=1-2.e-14
 val,g=fun(u);mult=np.linalg.norm(g)/R
 assert mult>L and np.linalg.norm(u)<=R
 residual=np.linalg.norm(g-mult*u)
 upper=val+.5*mult*(R**2-np.sum(u*u))+.5*residual**2/(mult-L)
 return float(val),float(upper),u,[float(L),float(mult),float(residual)]
lo=.088;hi=rtest
for _ in range(34):
 m=(lo+hi)/2;lb,ub,_,_=optimize(m)
 if ub<0:lo=m
 elif lb>0:hi=m
 else:break
lo-=1e-10;hi+=1e-10
lb,ub,_,dlo=optimize(lo)
val,_,u,dhi=optimize(hi)
tst=z[j]+h[j]@u[-1]+(gelu(s[j]+x[j]@u[:-1].T@Q.T)-gelu(s[j]))@(w+u[-1,:4])
margin=tst[y[j]]-max(np.delete(tst,y[j]))
assert margin>0 and ub<0 and val>0 and abs(margin-val)<1.e-10
# Confirm derivative by symmetric differences along orthogonal and radial probes.
rg=np.random.default_rng(131273)
def err(q):
 v,g=fun(q)
 J=rg.normal(size=(20,Q.shape[1]+1,768));J/=np.linalg.norm(J,axis=(1,2))[:,None,None]
 return float(max(abs((fun(q+1.e-6*e)[0]-fun(q-1.e-6*e)[0])/2.e-6-(g*e).sum())for e in J))
error=err(u)
assert error<1e-7
print(json.dumps(dict(pair_count=len(active),threshold=[lo,hi],probe_upper_at_lo=ub,margin_at_hi=float(margin),hessian_multiplier_residual=dlo,gradient_probe_error=error,split_norms=[float(np.linalg.norm(u[:-1])),float(np.linalg.norm(u[-1]))])))

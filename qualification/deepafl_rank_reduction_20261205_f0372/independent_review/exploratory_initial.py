import numpy as np,json
from threadpoolctl import threadpool_limits
rng=np.random.default_rng(20261206)
def reduced(f,w,r,g):
 a=f.T@f
 av,qa=np.linalg.eigh((a+a.T)*0.5);av=np.maximum(av,0)
 u,s,vh=np.linalg.svd(w,full_matrices=False)
 rhs=(f.T@r@vh.T)*s
 l=qa@((qa.T@rhs)/(av[:,None]*s[None,:]**2+g))
 return l@u.T

def full(f,w,r,g):
 a=f.T@f;c=w@w.T;d=f.T@r@w.T
 av,qa=np.linalg.eigh((a+a.T)*.5);cv,qc=np.linalg.eigh((c+c.T)*.5)
 av=np.maximum(av,0);cv=np.maximum(cv,0)
 return qa@((qa.T@d@qc)/(av[:,None]*cv[None,:]+g))@qc.T

def check(name,f,w,r,g):
 a=f.T@f;c=w@w.T;d=f.T@r@w.T
 k=np.kron(c,a)+g*np.eye(a.shape[0]*c.shape[0])
 red=reduced(f,w,r,g);old=full(f,w,r,g)
 direct=np.linalg.solve(k,d.ravel(order='F')).reshape(d.shape,order='F')
 norm=lambda z:float(np.linalg.norm(z))
 grad=lambda om:f.T@(f@om@w-r)@w.T+g*om
 scale=max(1.,norm(d))
 return {'case':name,'shape':[len(f),f.shape[1],w.shape[0],w.shape[1]],'gamma':g,'normal_condition':float(np.linalg.cond(k)),'full_reduced_relative':norm(old-red)/max(1.,norm(red)),'reduced_kronecker_relative':norm(red-direct)/max(1.,norm(direct)),'original_normal_residual_full':norm(grad(old))/scale,'original_normal_residual_reduced':norm(grad(red))/scale,'reduced_norm':norm(red),'no_tolerance_based_promotion':True}
with threadpool_limits(1):
 f=rng.normal(size=(7,3));w=rng.normal(size=(4,2));r=rng.normal(size=(7,2))
 cases=[('ordinary_nonsquare',f,w,r,.7),('zero_W',f,0*w,r,.7),('zero_F',0*f,w,r,.7),('zero_R',f,w,0*r,.7),('dependent_F',np.column_stack([f[:,0],f[:,0],f[:,2]]),w,r,.7),('dependent_W',f,np.column_stack([w[:,0],w[:,0]]),r,.7)]
 q=np.linalg.qr(rng.normal(size=(4,4)))[0];v=np.linalg.qr(rng.normal(size=(2,2)))[0]
 cases.append(('repeated_singular',f,q[:,:2]@np.diag([2.,2.])@v.T,r,.7))
 cases.append(('tiny_nonzero_singular',f,q[:,:2]@np.diag([1.,1e-8])@v.T,r,.7))
 cases.append(('tiny_gamma_rank_deficient',f,q[:,:2]@np.diag([1.,1e-8])@v.T,r,1e-12))
 cases.append(('wide_output',rng.normal(size=(7,3)),rng.normal(size=(2,4)),rng.normal(size=(7,4)),.7))
 cases.append(('underdetermined_F',rng.normal(size=(3,5)),rng.normal(size=(4,2)),rng.normal(size=(3,2)),.7))
 for case in cases:print(json.dumps(check(*case)))

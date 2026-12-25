"""Second prospective study. See DISCRETE_PROTOCOL.md."""
import json,sys,time,traceback
import numpy as np
from pathlib import Path
from . import flow as F,discrete as D,discrete_oracle as Q
from .qualify import error,norm,hashfile
import reflected_channel_parameter_jvp_v2 as legacy
here=Path(__file__).resolve().parent


def single(n,knot=False):
    p=F.DEFAULT.copy()
    b=-.09
    dt=.4/n
    if knot:
        p[5]=.1625
        dt=.025
    g=F.Mesh(n,int(np.ceil(p[5]/dt))+3,dt)
    g.check(p)
    table,jac,K,dK=D.tables(g,p,b)
    exact,price=Q.dense(g,p,b)
    accuracy=[error(exact,table),error(K,price)]
    errors=[]
    for j in range(7):
        eps=1e-6
        if knot and j==5:eps=3e-7
        a,c=p.copy(),p.copy()
        if j<6:a[j]+=eps;c[j]-=eps
        v,k=Q.dense(g,a,b+eps*(j==6))
        u,l=Q.dense(g,c,b-eps*(j==6))
        errors.append(max(error((v-u)/(2*eps),jac[:,:,j]),error((k-l)/(2*eps),dK[j])))
    shift=Q.dense(g,p,b,.17)[0]
    neg=error((shift[:,0]-exact[:,0])/.17,-table[:,3])
    # Place all active samples at the same ALE coordinates in the continuum.
    old=legacy.evaluate(b,legacy.Parameters(*p[:6]),reference_x=g.centers)
    labels=['U','C','h','N']
    cols=np.stack([old[i] for i in labels],axis=1)
    J=np.stack([old['jacobian'][i][:,:7] for i in labels],axis=1)
    cont=[error(cols,table[:n]),error(J,jac[:n]),error(K,old['K'][0]),error(dK,old['jacobian']['K'][0,:7])]
    return dict(cells=n,dt=dt,delay=float(p[5]),equation_errors=accuracy,shift=neg,
                tangent_errors=errors,continuum=cont,
                passed=bool(max(accuracy)<2e-9 and max(errors)<2e-6 and neg<2e-6))


def move():
    p=F.DEFAULT.copy()
    g=F.Mesh()
    n=g.size
    k=n+len(p)
    s=F.equilibrium(g,p,-.18)
    # Positive initial mass for symmetric input perturbations.
    s[:-2]=.98*s[:-2]+.02/(n-2)
    x=.52*np.sin(.21*np.arange(40))+.19*np.cos(.73*np.arange(40))
    path=D.rollout(g,p,s,x)
    totals,grad,statebar,valbar,direct=D.totals(g,p,path)
    v=D.conditional(g,p,path)
    cond_error=error(totals,s[:-2]@v[0])
    shift=D.conditional(g,p,path,.31)
    shift_error=error((shift[:,:,0]-v[:,:,0])/.31,-v[:,:,1])
    departure=(s[:-2]@v[0]-path.values[0,[2,5]])
    old=D.rollout(g,p,s,np.full(len(x),s[-2]),prescribed=True)
    rec=D.conditional(g,p,old)
    invariance=error(rec,rec[-1])
    t=np.r_[s,p,x]
    ref=Q.trajectory(g,p,s,x)
    forward=error(ref,totals)
    delta=[]
    fd=[]
    def oracle(w):
        return Q.trajectory(g,w[n:k],w[:n],w[k:])
    for j,u in enumerate(np.eye(len(t))):
        ds,dp,dx=u[:n],u[n:k],u[k:]
        dstate,dval=path.jvp(ds,dp,dx)
        witness=np.einsum('ijk,jk->i',statebar,dstate)+np.einsum('ijk,jk->i',valbar,dval)+direct@dp
        delta.append(error(witness,grad[:,j]))
        eps=1.e-6
        fd.append(error((oracle(t+eps*u)-oracle(t-eps*u))/(2*eps),grad[:,j]))
    return dict(steps=len(x),inputs=x.tolist(),initial=s.tolist(),observations=path.values.tolist(),totals=totals.tolist(),
                state_gradient=grad[:,:n].tolist(),parameter_gradient=grad[:,n:k].tolist(),input_gradient=grad[:,k:].tolist(),
                control_names=F.PARAMS,checks=len(t),jvp_vjp=max(delta),max_fd=max(fd),worst_fd=int(np.argmax(fd)),
                max_dense=forward,backward_to_forward=cond_error,cost_shift_error=shift_error,
                moving_minus_frozen=departure.tolist(),fixed_invariance=invariance,
                passed=bool(max(max(delta),forward,cond_error,invariance)<2e-9 and max(max(fd),shift_error)<2e-6
                and norm(departure)>1e-6))


def run():
    j=here/'DISCRETE_MANIFEST.json'
    for f,s in json.loads(j.read_text())['sources'].items():
        if hashfile(here.parent/f)!=s:raise ValueError(f)
    data=[single(n) for n in (12,24,48,96)]
    knot=single(20,True)
    path=move()
    gains=np.array(data[-1]['continuum'])/np.array(data[0]['continuum'])
    return dict(schema='reflected-discount.v1',manifest=hashfile(j),levels=data,half_knot=knot,
           continuum_ratio=gains.tolist(),moving=path,
           passed=bool(max(gains)<1 and all(t['passed'] for t in [*data,knot,path])))

if __name__=='__main__':
    start=time.perf_counter()
    path=here/(sys.argv[1] if len(sys.argv)>1 else 'DISCRETE_RESULT.json')
    if path.parent!=here:raise ValueError('local output only')
    with path.open('x') as f:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-start
        json.dump(r,f,indent=2,allow_nan=False)
    print(r['passed'],r['seconds'],r.get('error'))
    if not r['passed']:raise SystemExit(1)


"""Primal-only cross-check, active-face switches and continuous value adjoint."""
import json
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

import encoder as e


def optimal(sys,u):
    # Fresh active-set solves. No precomputed affine maps and no share rounding.
    a=np.full((3,4),.05)
    sign=np.empty_like(a)
    for i in range(3):
        P=sys.mu[0,i]-u@sys.jump[0,i]/u[i]
        Q=sys.scale[0,i]*e.Q[i]
        free=np.ones(4,dtype=bool)
        for _ in range(20):
            k=int(free.sum())
            ids=np.where(free)[0]
            K=np.ones((k+1,k+1))
            K[:-1,:-1]=Q[np.ix_(free,free)]
            K[-1,-1]=0.
            rhs=P[free]-.05*Q[np.ix_(free,~free)].sum(1)
            sol=np.linalg.solve(K,np.r_[rhs,1-.05*(4-k)])
            if min(sol[:-1])<.05-1e-13:
                free[ids[np.argmin(sol[:-1])]]=False
                continue
            a[i]=.05
            a[i,free]=sol[:-1]
            g=Q@a[i]-P+sol[-1]
            if (~free).any() and min(g[~free])<-1e-13:
                free[np.where(~free)[0][np.argmin(g[~free])]]=True
                continue
            # Positive distance on a free coordinate, negative KKT gap at its bound.
            sign[i]=np.where(free,a[i]-.05,-g)
            break
        else:
            raise ArithmeticError('active set failed')
    return a,sign


def matrix(sys,a):
    q=sys.scale[0,:,None,None]*e.Q
    z=np.einsum('ij,ijk,ik->i',a,q,a)/2-(sys.mu[0]*a).sum(1)
    return (sys.rate[0]+np.einsum('ijk,ik->ij',sys.jump[0],a)
            +np.diag(z-sys.rate[0].sum(1)))


def solution(theta,x,truth=e.TRUE):
    env=e.encode(theta,x[None])
    true=e.encode(truth,x[None])
    def rhs(t,y):
        a,_=optimal(env,y[:3])
        return np.r_[matrix(env,a)@y[:3],matrix(true,a)@y[3:]]
    y0=np.r_[env.terminal[0],true.terminal[0]]
    sol=solve_ivp(rhs,(0,1),y0,method='DOP853',rtol=3e-12,atol=3e-13,dense_output=True)
    assert sol.success
    u,w=sol.y[:,-1].reshape(2,3)
    out=(env.x[0]-np.log(env.p[0]@u),true.x[0]-np.log(true.p[0]@w))
    return np.array(out),sol


def adjoint(theta,x,sol):
    # Differentiate fixed-action linear rows by central parameter differences.
    # The forward trajectory was obtained from the independent solver above.
    env=e.encode(theta,x[None])
    u=sol.y[:3,-1]
    p=env.p[0]
    z=-p/(p@u)
    h=1.e-5
    sides=[(e.encode(theta+d,x[None]),e.encode(theta-d,x[None])) for d in np.eye(8)*h]
    outer=lambda s:s.x[0]-np.log(s.p[0]@u)
    fixed=np.array([(outer(P)-outer(M))/(2*h) for P,M in sides])
    rows=[((P.rate-M.rate)[0],(P.mu-M.mu)[0],(P.jump-M.jump)[0],
           (P.scale-M.scale)[0]) for P,M in sides]
    rate,mu,jump,scale=[np.stack(a)/(2*h) for a in zip(*rows)]
    terminal=np.stack([(P.terminal[0]-M.terminal[0])/(2*h) for P,M in sides])
    def backward(t,y):
        v=sol.sol(t)[:3]
        a,_=optimal(env,v)
        matrix_now=matrix(env,a)
        quad=np.einsum('ij,ijk,ik->i',a,e.Q,a)/2
        diag=scale*quad-(mu*a).sum(2)-rate.sum(2)
        forcing=diag*v+(rate+np.einsum('pijk,ik->pij',jump,a))@v
        return np.r_[-matrix_now.T@y[:3],-forcing@y[:3]]
    ans=solve_ivp(backward,(1,0),np.r_[z,fixed],rtol=1e-11,atol=1e-12,method='DOP853')
    assert ans.success
    return ans.y[3:,-1]+terminal@ans.y[:3,-1]


def switches(theta,x,sol):
    env=e.encode(theta,x[None])
    gap=lambda t:optimal(env,sol.sol(t)[:3])[1]
    times=np.linspace(0,1,101)
    values=np.stack([gap(t) for t in times])
    result=[]
    for j,i,k in np.argwhere((values[:-1]>0)!=(values[1:]>0)):
        t=brentq(lambda q:gap(q)[i,k],times[j],times[j+1],xtol=2e-13)
        result.append(dict(tau=float(t),state=int(i),head=int(k),
                     slope=float((gap(t+1.e-6)[i,k]-gap(t-1.e-6)[i,k])/2.e-6)))
    return result


def kink():
    # At tau=0 the continuation is known, so the image share switches exactly.
    zeros=np.zeros(8)
    obs=np.ones((1,4))
    base=e.encode(zeros,obs)
    a,gap=optimal(base,base.terminal[0])
    star=-gap[0,2]/.22
    assert 0<star<.95
    def answer(d):
        p=zeros.copy()
        p[3]=star+d
        env=e.encode(p,obs)
        a,_=optimal(env,env.terminal[0])
        value=matrix(env,a)[0]@env.terminal[0]
        return np.array([a[0,2],value])
    records=[]
    for step in (1e-3,1e-5,1e-7):
        L=(answer(0)-answer(-step))/step
        R=(answer(step)-answer(0))/step
        records.append(dict(step=step,left=L.tolist(),right=R.tolist()))
    expected=-.22*.05*base.terminal[0,0]
    assert abs(L[0])<1e-6 and R[0]>.1
    assert max(abs(L[1]-expected),abs(R[1]-expected))<1e-7
    return dict(theta3=float(star),expected_value_slope=float(expected),traces=records)


def gauge():
    obs=np.ones((1,4))
    a=e.encode(e.TRUE,obs)
    b=e.encode(e.TRUE,obs)
    h=.17
    b.terminal*=np.exp(h)
    b.x+=h
    # Scale terminal and initial quality together. A separate horizon-1 gauge
    # shifts every drift component by gamma and initial quality by -gamma.
    c=e.encode(e.TRUE,obs)
    gamma=.12
    c.mu+=gamma
    c.x-=gamma
    def evaluate(env):
        def rhs(t,u):
            return matrix(env,optimal(env,u)[0])@u
        ans=solve_ivp(rhs,(0,1),env.terminal[0],method='DOP853',rtol=3e-12,atol=3e-13,dense_output=True)
        assert ans.success
        times=np.linspace(0,1,21)
        return (env.x[0]-np.log(env.p[0]@ans.sol(1.)),
                np.stack([optimal(env,ans.sol(t))[0] for t in times]))
    v,acts=evaluate(a)
    result=[]
    for alt in (b,c):
        u,A=evaluate(alt)
        result.append(dict(value_difference=float(abs(u-v)),action_difference=float(abs(A-acts).max())))
    assert max(max(x.values()) for x in result)<1e-7
    return result


def split_sensitivity(theta,x,truth,sol,events):
    env=e.encode(theta,x[None])
    Y=e.initial(env,truth)
    cuts=[0.]+[q['tau'] for q in events]+[1.]
    faces=[]
    for start,stop in zip(cuts,cuts[1:]):
        mid=sol.sol(.5*(start+stop))[:3]
        _,_,face=e.best(env,mid[None])
        faces.append(face[0].tolist())
        solve=solve_ivp(lambda t,y:e.rhs(env,truth,y.reshape(Y.shape),face).flatten(),
                        (start,stop),Y.flatten(),rtol=1e-12,atol=1e-13,method='DOP853')
        assert solve.success
        Y=solve.y[:,-1].reshape(Y.shape)
        a=e.best(env,Y[:,0,:,0])[0]
        approx=e.best(env,Y[:,0,:,0],face)[0]
        assert np.max(abs(a-approx))<1e-7
    _,g,_,d=e.summarize(env,truth,Y)
    u=Y[:,0]
    a,B,_=e.best(env,u[:,:,0])
    _,qa=e.matrix(env,a)
    full=e.action_sensitivity(env,u,a,B,qa)
    frozen=u.copy()
    frozen[:,:,1:]=0
    direct=e.action_sensitivity(env,frozen,a,B,qa)
    return dict(faces=faces,gradient=np.stack((g[0],d[0])).tolist(),
                action_tau_one=a[0].tolist(),action_derivative=full[0].tolist(),
                fixed_continuation=direct[0].tolist())


def main():
    x=np.ones(4)
    p=np.zeros(8)
    truth=e.encode(e.TRUE,x[None])
    val,sol=solution(p,x)
    ref=np.array(json.loads((Path(e.flow.__file__).parent/'flow.json').read_bytes())['results']['optimal']['low'])
    high=json.loads((Path(e.flow.__file__).parent/'flow.json').read_bytes())['results']['optimal']['high']
    u=sol.y[:3,-1]
    assert (ref/e.flow.U<=u).all() and (u<=np.array(high)/e.flow.U).all()
    adj=adjoint(p,x,sol)
    events=switches(p,x,sol)
    resolved=split_sensitivity(p,x,truth,sol,events)
    steps=[]
    for h in (1e-3,2e-4):
        jac=np.stack([(solution(p+d,x)[0]-solution(p-d,x)[0])/(2*h)
                     for d in np.eye(8)*h],1)
        steps.append(dict(h=h,jacobian=jac.tolist()))
    levels=[]
    for count in (16,64,256,1024):
        c,g,r,b=e.integrate(p,x[None],truth,count)
        D=np.stack([g[0],b[0]])
        levels.append(dict(steps=count,gradient=D.tolist(),error=np.max(abs(D-jac),axis=1).tolist(),
                           values=[float(c[0]),float(r[0])]))
    assert np.max(abs(adj-D[0]))<1e-7
    resolved['error']=np.max(abs(np.array(resolved['gradient'])-jac),axis=1).tolist()
    assert max(resolved['error'])<1e-6
    assert levels[-1]['error'][0]<1e-7 and levels[-1]['error'][1]<1e-4
    return dict(values=val.tolist(),u=u.tolist(),theta=p.tolist(),observation=x.tolist(),
                adjoint=adj.tolist(),switches=events,finite=steps,grids=levels,resolved=resolved,
                kink=kink(),gauge=gauge())


if __name__=='__main__':
    print(json.dumps(main(),indent=2,allow_nan=False))

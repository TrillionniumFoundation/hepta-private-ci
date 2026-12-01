"""Identify an additive native dual-price layer by querying only its final scalar."""
import json
import time
import itertools
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import linear_sum_assignment, minimize

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hcsn_stopped_voltage_20261201/deep-native-direct"))
from native_contract import RolloverCell
CELL = RolloverCell()
D, K = 6, 3
H = .025


def channel(x):
    e = CELL.equity(x)/CELL.boundary
    loss = (CELL.amortized+CELL.terminal-CELL.bond(x))/(CELL.amortized+CELL.terminal-CELL.recovery_value)
    return e, loss


class Curves:
    def __init__(self):
        grid = np.linspace(0,6,12001)
        self.spline=CubicSpline(grid,np.array([channel(float(m)) for m in grid]),axis=0)
    def __call__(self,m):
        u = np.clip(m,0,6)
        if np.max(m)>6:
            raise ValueError("Exceeds reference domain")
        return self.spline(u)


def design(seed):
    rng=np.random.default_rng(seed)
    q=np.linalg.qr(rng.normal(size=(D,K)))[0]
    mixes=np.array([[1.,.25,-.18],[0.,1.,.32],[0.,0.,1.]])
    axes=q@mixes
    axes/=np.linalg.norm(axes,axis=0)
    scales=rng.uniform(.45,.8,K)
    bias=rng.uniform(.45,.7,K)
    coeff=np.stack([rng.uniform(.6,1.2,K)*np.array([1,-1,1]),rng.uniform(.1,.5,K)*np.array([-1,1,1])],axis=1)
    def scalar(x):
        margins=np.atleast_2d(x)@axes*scales+bias
        values=np.array([channel(float(v)) for v in margins.ravel()]).reshape(*margins.shape,2)
        return .2+np.sum(values*coeff,axis=(1,2))
    return axes,scales,bias,coeff,scalar


class Oracle:
    def __init__(self,scalar,noise,seed,labels=False):
        self.scalar,self.noise,self.rng,self.labels=scalar,noise,np.random.default_rng(seed),labels
        self.x=[]; self.y=[]; self.seconds=0.
    def __call__(self,x):
        start=time.perf_counter()
        x=np.atleast_2d(x)
        y=self.scalar(x)
        if self.labels:
            y=(y>self.scalar(np.zeros(D))[0]+.9).astype(float)
        elif self.noise:
            y+=self.rng.normal(scale=self.noise,size=len(y))
        self.x.extend(x);self.y.extend(y)
        self.seconds+=time.perf_counter()-start
        return y


def hessian(oracle,center):
    n=len(center); vectors=[np.zeros(n)]
    rows=[]; e=np.eye(n)*H
    for i in range(n):
        rows.append((i,i,len(vectors)))
        vectors.extend((e[i],-e[i]))
        for j in range(i):
            rows.append((i,j,len(vectors)))
            vectors.extend((e[i]+e[j],e[i]-e[j],-e[i]+e[j],-e[i]-e[j]))
    y=oracle(center+np.array(vectors))
    mat=np.empty((n,n))
    for i,j,m in rows:
        if i==j:
            v=(y[m]+y[m+1]-2*y[0])/H**2
        else:
            v=(y[m]-y[m+1]-y[m+2]+y[m+3])/(4*H**2)
        mat[i,j]=mat[j,i]=v
    return mat


def estimate_axes(mats):
    h0=mats[0]
    s,u=np.linalg.eigh(h0)
    ix=np.argsort(np.abs(s))[-K:]
    if min(np.abs(s[ix]))<1e-7:return None
    basis=u[:,ix]; base=basis.T@h0@basis; candidates=[]
    for h1 in mats[1:]:
        op=(basis.T@h1@basis)@np.linalg.inv(base)
        vals,vectors=np.linalg.eig(op)
        if np.max(abs(vals.imag))>1e-6:continue
        gap=min(abs(a-b) for a,b in itertools.combinations(vals.real,2))
        candidates.append((gap/np.linalg.cond(vectors),basis@vectors.real))
    if not candidates:return None
    return max(candidates,key=lambda x:x[0])[1]


def train(seed,noise,curves,labels=False,training_record=None):
    truth,scales,bias,coeff,teacher=design(seed)
    oracle=Oracle(teacher,noise,seed+120,labels)
    rng=np.random.default_rng(757)
    centers=[np.zeros(D),*rng.normal(0,.18,(3,D))]
    start=time.perf_counter()
    mats=[hessian(oracle,v) for v in centers]
    axes=estimate_axes(mats)
    if axes is None:
        return dict(seed=seed,noise=noise,labels_only=labels,queries=len(oracle.x),identifiable=False,
                    hessian_ranks=[int(np.linalg.matrix_rank(m)) for m in mats])
    axes/=np.linalg.norm(axes,axis=0)
    dual=np.linalg.pinv(axes.T)
    affine=[]
    ts=np.linspace(-2.75,2.75,81)
    for j in range(K):
        y=oracle(ts[:,None]*dual[:,j])
        def residual(q):
            a,b=q
            z=curves(ts*a+b)
            m=np.column_stack([np.ones(len(ts)),z])
            return np.mean((y-m@np.linalg.lstsq(m,y,rcond=1e-10)[0])**2)
        candidates=[]
        for sign in [-1,1]:
            bounds=[(.22,1.20) if sign==1 else (-1.20,-.22),(.22,1.)]
            for b0 in [.35,.65,.9]:
                o=minimize(residual,[sign*.6,b0],method="Nelder-Mead",bounds=bounds,
                           options={"maxiter":300,"fatol":1e-16,"xatol":1e-9})
                candidates.append(o)
        affine.append(min(candidates,key=lambda r:r.fun).x)
    z=np.array(affine)
    def features(x):
        f=curves(np.asarray(x)@axes*z[:,0]+z[:,1]).reshape(len(x),-1)
        return np.column_stack([np.ones(len(x)),f])
    pred=np.linalg.lstsq(features(oracle.x),oracle.y,rcond=1e-10)[0]
    if training_record is not None:
        training_record.update(x=np.asarray(oracle.x),y=np.asarray(oracle.y))
    fitted=time.perf_counter()-start
    xt=rng.normal(0,.90,(1024,D))
    yt=teacher(xt); yhat=features(xt)@pred
    # Match is for evaluation only and never passed to fitting.
    pairs=linear_sum_assignment(-np.abs(axes.T@truth))
    matched=np.abs((axes.T@truth)[pairs]).clip(0,1)
    return dict(seed=seed,noise=noise,labels_only=labels,queries=len(oracle.x),identifiable=True,
                teacher_evaluations_seconds=oracle.seconds,fit_including_queries_seconds=fitted,
                max_direction_degrees=float(np.max(np.rad2deg(np.arccos(matched)))),
                max_scale_error=float(max(abs(abs(z[pairs[0],0])-scales[pairs[1]]))),
                max_bias_error=float(max(abs(z[pairs[0],1]-bias[pairs[1]]))),
                relative_holdout_rmse=float(np.linalg.norm(yhat-yt)/np.linalg.norm(yt-yt.mean())),
                holdout_rmse=float(np.sqrt(np.mean((yhat-yt)**2))),scale_hat=z[:,0].tolist(),
                bias_hat=z[:,1].tolist(),directions_hat=axes.tolist(),output_hat=pred.tolist())


if __name__=="__main__":
    curves=Curves()
    grid=np.random.default_rng(77).uniform(0,4,500)
    err=float(np.max(abs(curves(grid)-np.array([channel(v) for v in grid]))))
    out=[train(s,n,curves) for s in (191,267,541) for n in (0.,1e-5,1e-3)]
    out.extend(train(s,0.,curves,True) for s in (191,267,541))
    print(json.dumps(dict(interpolation_max_error=err,rows=out),indent=2))

"""Independent forward-mode sensitivity of the entire physical port and killed-density check."""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from receiver import DT, GAIN, GRID, MU, QUOTES, RESET, SIGMA, features, transfer_kernel
from edit_study import data


def tangent(images, direction, seed):
    rng=np.random.default_rng(seed)
    w=rng.normal(size=(8,16))/np.sqrt(8)
    b=rng.normal(scale=.12,size=16)
    rec=rng.normal(size=(16,16))/np.sqrt(16)
    seq=(images-.2)@w+b
    dseq=direction@w
    n=len(seq)
    wall=np.zeros((n,16)); dwall=wall.copy()
    ref=wall.copy(); dref=wall.copy()
    live=np.broadcast_to(RESET,(n,16,4)).copy(); dlive=np.zeros_like(live)
    eq,put=RESET@QUOTES.mean(0); deq,dput=0.,0.
    kernel=transfer_kernel(); slope=kernel.derivative()
    gain=np.logaddexp(0.,-1.5)
    signals=[]; derivs=[]
    for ti in range(8):
        g=np.tanh(seq[:,ti]+wall@rec+.25*ref)
        dg=(1-g*g)*(dseq[:,ti]+dwall@rec+.25*dref)
        nw=np.log1p(GAIN*g); dnw=GAIN*dg/(1+GAIN*g)
        total=live.sum(-1); center=(live@GRID)/total
        dc=(dlive@GRID-center*dlive.sum(-1))/total
        te,tp=np.tanh(eq/20),np.tanh(put/20)
        de,dp=(1-te*te)*deq/20,(1-tp*tp)*dput/20
        v=MU-.7*g+gain*(te*(.3-center)-tp)+(wall-nw)/DT
        dv=-.7*dg+gain*(de*(.3-center)-te*dc-dp)+(dwall-dnw)/DT
        clipped=np.clip(v,-4,4)
        raw=kernel(clipped)
        dprob=slope(clipped)*((abs(v)<4)*dv)[:,:,None,None]*(raw>0)
        prob=np.maximum(raw,0)
        norm=prob.sum(-1,keepdims=True)
        prob/=norm
        dprob=(dprob-prob*dprob.sum(-1,keepdims=True))/norm
        mul=lambda q,p: np.einsum('bwg,bwgj->bwj',q,p)
        nxt=mul(live,prob)
        dnxt=mul(dlive,prob)+mul(live,dprob)
        live=nxt[:,:,1:]+ref[:,:,None]*RESET
        dlive=dnxt[:,:,1:]+dref[:,:,None]*RESET
        ref=nxt[:,:,0]; dref=dnxt[:,:,0]
        delta=QUOTES[1]-QUOTES[0]
        tab=QUOTES[0]+((g+1)/2)[:,:,None,None]*delta
        dtab=(dg/2)[:,:,None,None]*delta
        eq,put=mul(live,tab).transpose(2,0,1)
        deq,dput=(mul(dlive,tab)+mul(live,dtab)).transpose(2,0,1)
        te,tp=np.tanh(eq/20),np.tanh(put/20)
        signals.append(nw/GAIN+.4*ref+.15*(te-tp))
        derivs.append(dnw/GAIN+.4*dref+.15*((1-te*te)*deq-(1-tp*tp)*dput)/20)
        wall,dwall=nw,dnw
    def pool(series):
        return np.stack(series,1).reshape(n,4,2,16).mean(2).reshape(n,64)
    return pool(signals),pool(derivs)


def killed_check():
    kernel=transfer_kernel()
    edges=[0,.15,.30,.45,np.inf]
    maxdiff=0.
    for drift in (-1.025,-.2415,.105,1.674):
        for i,x in enumerate(GRID):
            def density(z):
                free=np.exp(-.5*((z-x-drift*DT)/(SIGMA*np.sqrt(DT)))**2)/(SIGMA*np.sqrt(2*np.pi*DT))
                return free*(-np.expm1(-2*x*z/(SIGMA**2*DT)))
            bins=np.array([quad(density,lo,hi,epsabs=1.e-12)[0] for lo,hi in zip(edges[:-1],edges[1:])])
            target=np.r_[1-bins.sum(),bins]
            maxdiff=max(maxdiff,float(max(abs(target-kernel(drift)[i]))))
    return maxdiff


def main():
    images=data()[0][[91,216,431]]
    result=[]
    for seed in (17,41,73):
        d=np.random.default_rng(seed*511).normal(size=images.shape)
        base,der=tangent(images,d,seed)
        target=features(images,"physical",seed)[0]
        grid = []
        for h in (1.e-3,1.e-4,1.e-5,1.e-6,1.e-7):
            diff=(features(images+h*d,"physical",seed)[0]-features(images-h*d,"physical",seed)[0])/(2*h)
            grid.append(dict(step=h,max_abs_error=float(abs(der-diff).max()),
                        relative_l2=float(np.linalg.norm(der-diff)/np.linalg.norm(diff))))
        row=dict(seed=seed,forward_error=float(abs(base-target).max()),directional_checks=grid)
        assert row['forward_error']<1.e-10 and max(r['max_abs_error'] for r in grid[-2:])<1.e-6
        result.append(row)
    k=killed_check()
    assert k<1.e-5
    path=Path(__file__).with_name("receiver_checks.json")
    path.write_text(json.dumps(dict(seeds=result,killed_mass_max_abs_error=k),indent=2)+"\n")

if __name__=="__main__":main()

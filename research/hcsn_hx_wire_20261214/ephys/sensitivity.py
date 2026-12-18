"""Independent smooth reset replay and exact tangent wrt current amplitude."""
import sys,json
import numpy as np
import benchmark as b
from scipy.interpolate import CubicHermiteSpline

def compute(model,tag,x,params,factor=1.,compact=False):
    h,q=b.contract(**b.PANELS[model])
    z=np.arange(5121)/1024
    c,p,cx,px=b.pair(h,q,z,panic=tag=="two")
    table=CubicHermiteSpline(z,np.stack([c,p],1),np.stack([cx,px],1))
    c0,p0=table(.32)
    dt,r,eps,g,k,ref=np.array(params).T
    decay=np.where(ref>0,np.exp(-1/np.maximum(ref,1.)),0.)
    X=np.full_like(dt,.32)
    a=H=dx=da=dh=np.zeros_like(dt)
    spikes=[]
    raw=[]
    deriv=[]
    maxs=np.zeros_like(dt)
    for value in x:
        v=np.maximum(X,0.)
        c,p=table(v).T
        dc,dp=table(v,1).T
        force=g*(p-p0)
        drive=.32*r*value*(1.-H)
        y=X+dt*(.32-X-k*(c-c0)-force+a-factor*drive)
        dy=dx+dt*(-(1+k*dc+g*dp)*dx+da-drive+factor*.32*r*value*dh)
        pre=a+dt*.4*(force-a)
        dpre=da+dt*.4*(g*dp*dx-da)
        t=np.minimum(y,0.)
        gate=t*t/(t*t+eps**2)
        dg=2*t*eps**2/(t*t+eps**2)**2
        if compact:
            z=np.minimum(1.,-t/eps)
            gate=z*z*(3.-2.*z)
            dg=-6*z*(1-z)/eps
        slope=1.-gate+(.32-y)*dg
        maxs=np.maximum(maxs,abs(slope))
        spikes.append((X>0)&(y<=0))
        raw.append(y)
        deriv.append(dy)
        X=np.where(gate==1.,.32,y+gate*(.32-y))
        dx=slope*dy
        a=pre*(1-gate)
        da=dpre*(1-gate)-pre*dg*dy
        dh=decay*(1-gate)*dh+np.where(ref>0,(1-decay*H)*dg*dy,0.)
        H=np.where(ref>0,decay*(1-gate)*H+gate,0.)
    return np.stack(spikes),np.stack(raw),np.stack(deriv),maxs

def main(folder=None):
    x,truth=b.data(folder)
    groups=["A_hx_1.0_0.0001","A_no_put_1.0_0.0001","A_leak_0.0_0.0001",
            "B_hx_1.0_0.0001","B_hx_1.0_0.001","B_hx_0.25_0.0001"]
    allrows=json.loads((b.HERE/"soft.json").read_text())
    out={}
    f=b.build()
    for model in "AB":
        tags=[name for name in groups if name.startswith(model)]
        params=[row for name in tags for row in allrows[name]["params"]]
        pred,raw,deriv,mx=compute(model,"hx",x,params)
        eps=1e-6
        rp=[compute(model,"hx",x[:1000],params,s)[1] for s in [1.+eps,1.-eps]]
        # Check on prefixes, before highly sensitive reset encounters.
        fd=(rp[0]-rp[1])/(2*eps)
        idx=np.max(abs(deriv[:1000]),axis=1)
        stop=int(np.flatnonzero(idx>3)[0]) if idx.max()>3 else 1000
        err=float(np.max(abs(fd[:stop]-deriv[:stop])))
        assert stop>=10 and err<1e-3
        for i,name in enumerate(tags):
            row=allrows[name]
            def held(arr):
                return np.concatenate([arr[j*2000:(j+1)*2000,j] for j in range(5)])
            sl=slice(i*5,i*5+5)
            rerun=b.foldscore(truth,held(pred[:,sl]),40)
            refold=rerun.tolist()==row['folds']
            sensitivity={}
            for frac in (.98,.995,1.,1.005,1.02):
                tag="_".join(name.split("_")[1:-2])
                ev,_=b.simulate(f,frac*x,model,tag,tuple(map(float,name.split("_")[-2:])))
                e=held(ev[row["selected"]].T)
                sensitivity[str(frac)]=b.metrics(b.foldscore(truth,e,40).sum(0))
            quant=np.quantile(np.abs(held(deriv[:,sl])),[.5,.9,.99,1.])
            out[name]=dict(match=refold,replay=rerun.tolist(),prefix=stop,max_diff=err,slope=float(mx[sl].max()),
                           tangent=quant.tolist(),gain=sensitivity)
    return out

if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),indent=2,allow_nan=False))

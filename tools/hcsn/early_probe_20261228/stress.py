"""Numeric fixtures only. No vocabulary, examples, labels, or model tensors."""
import json
import numpy as np

from .probe import Probe,require


def uniform(n=2048):
    rng = np.random.default_rng(61228601)
    return [rng.uniform(-bound,bound,(n,77,2)).astype("<f4") for bound in (2.,6.)]


def boundaries():
    d = np.array([-2.,-1.,-0.,0.,.825,1.,2.,2.**-149,2.**-30,3*2.**-30,2.**-6],"<f4")
    t = np.array([-6.,-2.,-.01,0.,.01,2.,6.],"<f4")
    around = np.unique(np.concatenate([d,np.nextafter(d,np.inf),np.nextafter(d,-np.inf)])).clip(-2,2)
    a,b = np.meshgrid(around,t,indexing="ij")
    count = a.size
    ia = np.arange(count)[:,None]+np.arange(77)
    ib = np.arange(count)[:,None]+37*np.arange(77)
    x = np.stack([a.ravel()[ia%count],a.ravel()[ib%count]],axis=-1)
    y = np.stack([b.ravel()[ia%count],b.ravel()[(ib+3)%count]],axis=-1)
    return x,y


def near(n=512):
    # Lanes 0 and 1 differ by just one binary32 step, all other classes coincide.
    rng = np.random.default_rng(61228602)
    a,b = [np.empty((n,77,2),"<f4") for _ in range(2)]
    a[:] = [-2.,2.]
    b[:] = 6.
    a[:,0,0] = rng.uniform(-1.,1.5,n)
    a[:,0,1] = rng.uniform(-2.,-.5,n)
    b[:,0] = rng.uniform(-6.,6.,size=(n,2))
    a[:,1],b[:,1] = a[:,0],b[:,0]
    a[:,1,0] = np.nextafter(a[:,0,0],np.float32(np.inf))
    return a,b


def summary():
    probe = Probe()
    results = {}
    for key,maker in (("uniform",uniform),("edges",boundaries),("close",near)):
        a,b = maker()
        out = probe.run(a,b)
        info = out["summary"]
        require(info["f32"]["peak"]<4.e-6 and info["f64"]["peak"]<5.e-7,"fixture numeric discrepancy")
        require(not np.any(out["winner_disagreement"]&~out["critical"]),"missed critical case")
        if key=="close":
            idx = np.flatnonzero(out["winner_disagreement"])
            require(len(idx)>0,"missing adversarial ties")
            i = idx[0]
            info["example"] = dict(index=int(i),drive=a[i,:2].tolist(),time=b[i,:2].tolist(),
                           words=out["score_words"][i,:2].tolist(),gap=float(out["margin"][i]),
                           native=int(out["winner"][i]),f32=int(out["f32_winner"][i]),
                           f64=int(out["f64_winner"][i]))
        results[key] = info
    return results


if __name__=="__main__":
    print(json.dumps(summary(),sort_keys=True,indent=1,allow_nan=False))

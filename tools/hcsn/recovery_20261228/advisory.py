"""Each row becomes eligible only after the source outcome plus the prespecified lag."""
from datetime import datetime
import numpy as np
from ..brier_guard_20261228.guard import endpoints
from ..brier_guard_20261228.reduced import generate

METHODS = ("gated","compact","cheap_gate","g6","external","ema","repeat","frozen",
           "inside","projected","never","always")


def check(ok,label):
    if not ok:
        raise ValueError(label)


def projection(plain,preferred,truth):
    total = np.zeros(plain.shape[1])
    issued = []
    for j,row in enumerate(plain):
        _,lo,hi = endpoints(row,total)
        issued.append(min(hi,max(lo,preferred[j])))
        total += (row-truth[j])**2
    return np.array(issued,dtype="<f4").astype(float)


def use_branch(expert,base,y):
    # At forecast i only target labels strictly before i have arrived.
    gain,ones = 0.,0
    use = []
    for i,(p,b) in enumerate(zip(expert,base,strict=True)):
        use.append(0<ones<i and gain>0.)
        gain += (b-y[i])**2-(p-y[i])**2
        ones += int(y[i])
    return np.array(use)


def construct(stream,archive):
    # The archive's three F32 columns were computed before seeing the target.
    y = np.asarray(stream["y"],dtype=int)
    truth = y[8:]
    extended,plain = generate(y[:-1],compact=True)
    experts = archive["experts"]
    check(experts.shape==(len(truth),5) and abs(extended-experts[:,2:]).max()<1.e-12,"compact reconstruction")
    forecast = archive["events"][:,0]
    base = extended[:,0].astype("<f4").astype(float)
    g6 = projection(plain,extended[:,1],truth)
    use = use_branch(forecast,base,truth)
    use_small = use_branch(g6,base,truth)
    rows = archive["weights"].copy()
    x = archive["features"]
    check(rows.shape==x.shape==(len(truth),3) and np.all(x[:,2]==1.),"bias")
    check(np.array_equal(forecast,(rows*x).sum(axis=1,dtype="<f4").clip(0,1)),"stored rows")
    rows[~use,:2] = 0.
    rows[~use,2] = base[~use]
    actual = np.sum(rows*x,axis=1,dtype="<f4").clip(0,1).astype(float)
    check(np.array_equal(actual,np.where(use,forecast,base)),"outside equation")
    result = dict(gated=actual,compact=base,cheap_gate=np.where(use_small,g6,base),g6=g6,
                  external=extended[:,1],ema=extended[:,2],repeat=plain[:,-1],
                  frozen=experts[:,0],inside=experts[:,1],projected=forecast)
    check(all(len(v)==len(truth) and np.all((0<=v)&(v<=1)) for v in result.values()),"probability")
    return result,use,rows


def origins(stamps,lag):
    check(lag>=0 and stamps==sorted(set(stamps)) and len(stamps)>8,"times")
    sec = np.array([int(datetime.fromisoformat(s).timestamp()) for s in stamps],dtype=np.int64)
    check(np.all(np.diff(sec)>0),"ascending time")
    # Forecast after y[7] occupies forecast slot 0. At a tie do not publish.
    eligible = sec[7:-1]+lag
    source = np.searchsorted(eligible,sec[8:],side="left")-1
    check(np.all(source<=np.arange(len(source))),"future")
    return source


def delayed(result,use,origins):
    active = origins>=0
    j = np.maximum(0,origins)
    p = {k:np.where(active,1-v[j],0.) for k,v in result.items()}
    p.update(never=np.zeros(len(j)),always=np.ones(len(j)))
    return p,use[j]&active

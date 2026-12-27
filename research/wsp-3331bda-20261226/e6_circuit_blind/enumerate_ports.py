"""Enumeration over physical bridge pairs and signed output layouts."""
from harness import *
from scipy.spatial import cKDTree


def unique(x):
    a=np.ascontiguousarray(x)
    obj=a.view('V'+str(a.shape[1]*a.itemsize)).reshape(-1)
    _,counts=np.unique(obj,return_counts=True)
    return dict(classes=len(counts),single=int(sum(counts==1)),largest=int(max(counts)))


def rank(tensors,bus,controls):
    code,tail,act=alg.observations(tensors,bus,controls)
    assert code.shape==(3571*24,12) and np.all(np.isfinite(code))
    assert np.min(abs(tail))>alg.RESPONSE_EPS
    opposite=act.copy()
    for j,(p,s)in enumerate(controls):
        k=len(alg.legal(p,s))
        assert k in (0,1,2)
        sel=opposite[:,j]>k
        opposite[sel,j]=2*k+3-opposite[sel,j]
    action=unique(np.vstack((act,opposite)))
    quant={}
    for n in (8,12,16,20,24,32,36):
        rounded=np.rint(code*(1<<n)).astype(np.int64)
        quant[str(n)]=unique(rounded)
    nearest,idx=cKDTree(code).query(code,k=2,p=np.inf,eps=0,workers=1)
    d=float(nearest[:,1].min())
    # For an independent discrete separation check, look at the maximum
    # coordinate separation of every closest integer-key pair.
    coded=np.rint(code*(1<<36)).astype(np.int64)
    assert np.max(abs(coded))<2**51
    delta,_=cKDTree(coded).query(coded,k=2,p=np.inf,eps=0,workers=1)
    gap=int(delta[:,1].min())
    named=unique(coded[::24])
    shorter=[unique(coded[:,:j])for j in (4,9)]
    energy=alg.energy(code)
    costs={str(n):unique(np.rint(energy*2.**n).astype(np.int64))for n in (12,16,18,19,20,21,22,24)}
    single=np.min(cKDTree(energy).query(energy,k=2,p=np.inf,workers=1)[0][:,1])
    return dict(actions=action,quantized=quant,raw_min=d,discrete_min=gap,
           energy=costs,energy_min=float(single),
           deadline_min=float(np.min(abs(tail))),named=named,prefixes=shorter),code,tail


def cache_gap(g,tables):
    ref=alg.cache_reference(g)
    fifth=[];residual=[]
    for k,T in tables.items():
        i,j=np.triu_indices(33,1)
        diff=abs(T[i]-T[j])
        fifth.append(np.partition(diff,-5,axis=1)[:,-5].min())
        residual.append(np.max(abs(T-ref[k])))
    return float(min(fifth)),float(max(residual))



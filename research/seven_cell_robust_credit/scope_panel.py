"""A paired current-event versus six-event scope panel for one local ACT edit."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

SEED = 63180477
N = 64
GROUPS = ("independent", "opposite", "proportional", "same_last", "near_last",
          "near_all", "one_wrong_context", "near_boundary", "gray")
SCALES = ("0.1B","0.5B","1B")
S = 1/32


def check(valid):
    if not valid:
        raise ValueError("scope experiment invariant")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(x):
    return sha(np.asarray(x,dtype="<f4").tobytes())


def design():
    # Reference is the one exposed episode containing the edited final key.
    ref = np.random.Generator(np.random.PCG64(62027139)).uniform(-.9,.9,(6,32)).astype("<f4")
    r = np.random.Generator(np.random.PCG64(SEED))
    base = r.uniform(-.9,.9,(N,6,32))
    def noise(radius):
        v = r.standard_normal(base.shape)
        return v*(radius/np.linalg.norm(v,axis=-1,keepdims=True))
    near = ref+noise(.02)
    same = base.copy()
    same[:,-1] = ref[-1]
    similar = base.copy()
    similar[:,-1] = near[:,-1]
    wrong = near.copy()
    wrong[np.arange(N),np.arange(N)%5] = base[np.arange(N),np.arange(N)%5]
    opposite = base.copy()
    opposite[:,-1] = -ref[-1]
    proportional = base.copy()
    proportional[:,-1] = r.uniform(.42,.60,(N,1))*ref[-1]
    boundary = near.copy()
    boundary[:,-1] = ref[-1]*(1-.72/np.linalg.norm(ref[-1].astype(float)))
    # Controls just outside the tight support but inside the broad one.
    gray = near.copy()
    gray[:,-1] = ref[-1]*(1-.25/np.linalg.norm(ref[-1].astype(float)))
    x = np.stack((base,opposite,proportional,same,similar,near,wrong,boundary,gray),axis=1)
    x = x.astype("<f4").reshape(-1,6,32)
    check(np.max(abs(x))<=1 and len(x)==N*len(GROUPS))
    a = np.linalg.norm(x.astype(float)-ref,axis=2)
    d = a[:,-1].reshape(N,-1)
    z = a.max(1).reshape(N,-1)
    check((d[:,[0,1,2,7]]>.7).all() and (z[:,[0,1,2,3,4,6,7]]>.7).all())
    check((d[:,3:7]<.025).all() and (z[:,5]<.025).all())
    check(np.max(abs(d[:,8]-.25))<1e-6 and np.max(abs(z[:,8]-.25))<1e-6)
    return ref,x


def panel():
    ref,x = design()
    return dict(seed=SEED,blocks=N,groups=list(GROUPS),shape=list(x.shape),key=digest(ref),
                inputs=digest(x),unique_episodes=len(set(row.tobytes() for row in x)),
                unique_final_events=len(set(row[-1].tobytes() for row in x)))


def inputs_record(hidden,act,delta,reference):
    # No outcomes or group indicators are used here. All six times include
    # their own hidden vector. Only the last ACT output is under evaluation.
    check(hidden.ndim==3 and hidden.shape[1:]==reference.shape)
    check(act.shape==(*hidden.shape[:2],4))
    h = hidden.astype(float)
    factor = 8/np.sqrt(h.shape[-1])
    r = np.linalg.norm(h-reference.astype(float),axis=2)*factor
    d = h[:,-1] @ delta[:-1]+delta[-1]
    return np.ascontiguousarray(np.column_stack((act[:,-1,0],d,r)),dtype="<f8")


def cap(r,lo,hi):
    return S*np.clip((hi-r)/(hi-lo),0,1)


def summary(records):
    ref,x = design()
    check(records.shape==(len(x),8) and np.isfinite(records).all())
    y = records[:,0].astype("<f4")
    g = records[:,1]
    r = records[:,2:]
    q = np.linalg.norm(x.astype(float)-ref,axis=2)
    result = {}
    for scope,truth in [("event",[3,4,5,6]),("episode",[5])]:
        pos = np.tile(np.isin(np.arange(len(GROUPS)),truth),N)
        gray = np.tile(np.arange(len(GROUPS))==8,N)
        valid = ~gray
        def chosen(a):
            return a[:,-1] if scope=="event" else a.max(1)
        dist = chosen(r)
        arms = {"unchanged":0*g,"linear":g,"positive":np.clip(g,0.,S),
                "current_only":cap(r[:,-1],.33,.39),"context_only":cap(r.max(1),.33,.39),
                "wide":cap(dist,.33,.39),"tight":cap(dist,.05,.20),
                "raw":cap(chosen(q),.05,.20)}
        detail = {}
        for arm,d in arms.items():
            change = ((y+d.astype("<f4"))-y).astype(float)
            count = lambda mask:int(np.count_nonzero(mask))
            misses = pos & (abs(change-S)>2e-4)
            spill = (~pos) & (abs(change)>2e-5)
            detail[arm] = dict(missed=count(misses),wrong=count(spill&valid),
                               gray_wrong=count(spill&gray),
                               max_missed_error=float(np.max(abs(change[pos]-S))),
                               max_protected_change=float(np.max(abs(change[valid&~pos]))),
                               failures_by_group=(misses|spill).reshape(N,-1).sum(0).tolist())
        result[scope] = dict(positives=int(pos.sum()),protected=int((valid&~pos).sum()),
                             gray=int(gray.sum()),largest_positive_distance=float(dist[pos].max()),
                             closest_negative_distance=float(dist[valid&~pos].min()),arms=detail)
    return dict(rows=len(x),sha256=sha(records.tobytes()),max_distance_error=float(abs(q-r).max()),
                by_scope=result)


if __name__=="__main__":
    if len(sys.argv)==1:
        report=panel()
    else:
        a=np.frombuffer(Path(sys.argv[1]).read_bytes(),dtype="<f8").reshape(3,N*len(GROUPS),8)
        report={k:summary(v) for k,v in zip(SCALES,a,strict=True)}
    print(json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False))

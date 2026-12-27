"""Center local scalar projections with a single intercept, using A only."""
import numpy as np

from ...model import Adam, check
from ..fit import BATCH,EPOCHS
from ..model import VOTE_BYTES, features, gate_values, uplink, votes


KINDS = ("center","relocated","logistic")


def scalar_sum(packet,n):
    check(len(packet)==n*VOTE_BYTES and n>0,"invalid scalar stream")
    rows = np.frombuffer(packet,dtype="<f4").reshape(8,n)
    check(np.isfinite(rows).all(),"bad vote")
    return rows.sum(axis=0)


def center(data,a,gate):
    check(np.all(data.half[data.ids[a]]==0),"outside A")
    values = []
    for j in range(0,len(a),BATCH):
        x = features(data.x[a[j:j+BATCH]])
        values.append(scalar_sum(uplink(x,gate),x.shape[1]))
    raw = np.concatenate(values)
    median = np.median(raw)
    shifted = dict(routing=gate["routing"].copy(),intercept=np.array([-median],dtype=np.float32))
    return shifted,dict(scan_bytes=VOTE_BYTES*len(a),ties=int((raw==median).sum()),
                        median=float(median),before=float(gate["intercept"][0]))


def relocate(gate):
    return dict(routing=np.roll(gate["routing"],1,axis=0),intercept=gate["intercept"].copy())


def supervised(data,a,seed):
    check(np.all(data.half[data.ids[a]]==0),"outside A")
    gate = votes(seed)
    opt = Adam(gate)
    rng = np.random.default_rng([seed,1,2])
    for _ in range(EPOCHS):
        indices = rng.permutation(a)
        for j in range(0,len(indices),BATCH):
            take = indices[j:j+BATCH]
            x = features(data.x[take])
            p = gate_values(x,gate,True)[0]
            delta = (p-data.y[take])/len(take)
            d = dict(routing=np.einsum("nbi,b->ni",x,delta),intercept=delta.sum(keepdims=True))
            opt.update(gate,d)
    return gate

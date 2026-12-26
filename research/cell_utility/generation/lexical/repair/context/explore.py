"""Local sequential exploration. Only feedback from previously selected subsets is read."""
import numpy as np

from ....data import require
from .. import fit
from ..factors.model import errors
from ..factors.training import LOC,draw

REPEATS = 32
CAPS = (10,12,16,24)
LAYOUTS = {
    "CC":("C","C"),"GG":("G","G"),"GC":("G","C"),"CG":("C","G"),
    "UU":("U","U"),"UV":("U","V"),"BB":("B","B"),
    "AGC":("AG","AC"),"ACG":("AC","AG"),"ACC":("AC","AC"),"AUU":("AU","AU"),
}
BENCH = ("CC","GC","CG","UU","AGC","ACG","ACC","AUU")
STEPS = (12,120,600)


def balanced(order):
    count = [0]*9
    free = list(order)
    result = []
    while free:
        def cost(m):
            i,j = fit.SUBSETS[m]
            return count[i]+count[j],max(count[i],count[j])
        choice = min(free,key=cost)
        for j in fit.SUBSETS[choice]:
            count[j] += 1
        result.append(choice)
        free.remove(choice)
    return result


def setup(repetition,reports):
    groups,orders = draw(24123400+repetition,reports)
    orders["B"] = orders["U"][:10]+balanced(orders["U"][10:])
    return groups,orders


def evidence(x,labels):
    mask = labels>=0
    return errors(x[mask],labels[mask])==0


def pack(live):
    payload = np.packbits(live).tobytes()
    require(len(payload)==21,"candidate payload")
    return payload


def unpack(payload):
    require(len(payload)==21,"candidate payload length")
    return np.unpackbits(np.frombuffer(payload,np.uint8),count=162).reshape(9,18).astype(bool)


def scores(d,live,pairs):
    count = d.astype(np.int64)@live.T
    totals = live.sum(1)
    size = np.where(fit.BITS[pairs][None,:,:],count[:,None,:],totals-count[:,None,:])
    return np.prod(size,axis=2,dtype=np.int64)


def sweep(x,feedback,order,active):
    """Complete a round before readout, but incorporate successes between trials."""
    n = len(x)
    require(len(order)==46 and len(set(order))==46,"exploration inventory")
    d = fit.dictionary(x)
    # All ten first attempts are paid for and observed before any adaptive decision.
    initial = np.array(sorted(order[:10],key=lambda m:(m.bit_count(),m)))
    require(all(m.bit_count()<2 for m in initial),"singleton prefix")
    first = np.array([[feedback(i,int(m)) for m in initial] for i in range(n)],bool)
    labels = np.where(first.any(axis=1),initial[first.argmax(axis=1)],-1)
    live = evidence(x,labels)
    history = {10:(labels.copy(),0,0)}
    pairs = np.array(order[10:])
    tried = np.zeros((n,len(pairs)),bool)
    updated = True
    ties = top_changed = 0
    for k in range(11,max(CAPS)+1):
        for i in range(n):
            j = k-11
            if active:
                if updated:
                    quality = scores(d,live,pairs)
                    updated = False
                values = quality[i].copy()
                values[tried[i]] = -1
                j = int(values.argmax())
                ties += int((values==values[j]).sum()>1)
                top_changed += int(j!=int((~tried[i]).argmax()))
            require(not tried[i,j],"repeated attempt")
            tried[i,j] = True
            m = int(pairs[j])
            ok = feedback(i,m)
            if ok and (labels[i]<0 or (int(labels[i]).bit_count()==2 and m<labels[i])):
                labels[i] = m
                live = evidence(x,labels)
                updated = True
        if k in CAPS:
            require((tried.sum(1)==k-10).all(),"equal attempt cap")
            history[k] = labels.copy(),ties,top_changed
    return history


def endpoint(x,outcomes,indices,orders,key):
    local = x[indices]
    active = key.startswith("A")
    def lookup(i,m):
        return outcomes[indices[i],LOC[m]]
    return local,sweep(local,lookup,orders[key[-1]],active)

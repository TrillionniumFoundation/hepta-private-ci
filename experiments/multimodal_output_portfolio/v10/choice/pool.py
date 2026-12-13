"""Bellman minimization for equal-size blocks with preselected signal broadcasts."""
from belief import np,json,law,tables,OPEN,TREES,BITS,ETA
from itertools import combinations_with_replacement
from hashlib import sha256


def solve_blocks(n,prob,route_loss):
    # A complete directed two-action allocation is a multiset of n ordered pairs.
    idx=np.array(list(combinations_with_replacement(range(len(OPEN)),n)))
    origin=TREES[OPEN,0][idx]
    initial=np.stack([(origin==i).sum(1) for i in range(4)],axis=1)
    order=np.argsort(initial@np.array([(n+1)**k for k in range(4)]))
    counts=initial[order]
    boundaries=np.flatnonzero(np.r_[True,(counts[1:]!=counts[:-1]).any(1)])
    route=idx[order]
    # Integrate exp of the realized average loss before taking a minimum.
    losses=np.zeros((len(idx),16))
    for j in range(n):
        losses+=route_loss[route[:,j]]
    tilted=np.exp(ETA*losses/n)*prob
    masks=np.sum((counts[boundaries]>0)*2**np.arange(4),axis=1)
    costs=np.full((16,len(boundaries)),np.inf)
    partitions=[]
    for mask in range(16):
        signal=BITS@[(1<<j)&mask for j in range(4)]
        partition=np.array([signal==z for z in sorted(set(signal))]).T
        partitions.append(partition)
        vals=tilted@partition
        valid=(masks&mask)==mask
        costs[mask,valid]=np.minimum.reduceat(vals,boundaries,axis=0).sum(1)[valid]
    result=[]
    for budget in range(5):
        options=np.flatnonzero([m.bit_count()<=budget for m in range(16)])
        a,b=np.unravel_index(costs[options].argmin(),costs[options].shape)
        mask=int(options[a])
        lo=boundaries[b]
        hi=boundaries[b+1] if b+1<len(boundaries) else len(idx)
        best=(tilted[lo:hi]@partitions[mask]).argmin(0)+lo
        # Replay the actual hidden states using the selected public signal, with no future readout.
        c=0.
        for k in range(16):
            action=best[partitions[mask][k].argmax()]
            assert np.array_equal(counts[action],counts[lo])
            c+=prob[k]*np.exp(ETA*route_loss[route[action],k].mean())
        assert abs(c-costs[mask,b])<1.e-12
        result.append([float(np.log(c)/ETA),int(mask),counts[lo].tolist(),
                       sha256(route[best].astype("<i2").tobytes()).hexdigest()[:16]])
    assert np.max(np.diff([q[0] for q in result]))<1.e-10
    return result


def run_pool():
    laws,weights=law()
    _,loss=tables(weights)
    report=[]
    for p,l in zip(laws,loss,strict=True):
        series={str(n):solve_blocks(n,p,l[OPEN]) for n in (1,2,4,8)}
        assert abs(np.log((np.exp(ETA*l)@p).min())/ETA-series["1"][4][0])<1.e-12
        for a,b in zip((1,2,4),(2,4,8)):
            assert series[str(a)][-1][0]>=series[str(b)][-1][0]-1.e-12
        report.append(series)
    return report


if __name__=="__main__":
    with open("result.json","w") as f:
        json.dump(run_pool(),f,separators=(",",":"),allow_nan=False)

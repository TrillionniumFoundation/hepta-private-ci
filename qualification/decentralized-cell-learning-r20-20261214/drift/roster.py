"""Cross-source gate support, using a known common roster in a simulated experiment."""
from drift import Corpus, FOLDS, ORDER, ROOT, Path, partition, np, d, json, sys, sha
import hashlib

def packet(x,owners,n):
    # First the counts on both sides, then fixed-length owner masks per predicate and side.
    sides=np.stack((~x,x))
    freq=sides.sum(1).astype('>u4')
    active=np.zeros((2,x.shape[1],n),bool)
    for owner in np.unique(owners):
        active[:,:,owner]=sides[:,owners==owner].any(1)
    return freq.tobytes()+np.packbits(active,axis=2,bitorder='little').tobytes()

def unpack(buf,n,p):
    size=(n+7)//8
    assert len(buf)==2*p*(4+size)
    counts=np.frombuffer(buf,dtype='>u4',count=2*p).reshape(2,p).astype(np.int64)
    raw=np.frombuffer(buf,dtype=np.uint8,offset=2*p*4).reshape(2,p,size)
    bits=np.unpackbits(raw,axis=2,bitorder='little')
    assert not bits[:,:,n:].any()
    return counts,bits[:,:,:n].astype(bool)

def feasible(n,k):
    return ((n>=128)&(k>=8)).all(0)

def panel(tau):
    corpus=Corpus(tau)
    output=[]
    for f in FOLDS:
        tr,te,data=partition(f)
        roster=np.unique(d.owner[tr])
        n=len(roster)
        z=corpus.lexical(data['A'])
        x=np.column_stack((d.X,z[:,:512]))>0
        p=x.shape[1]
        assert p==573
        visits=[]
        for active in ORDER:
            ids=np.sort(np.concatenate([data[name] for name in active]))
            parts=[]
            for src in sorted(set(d.source[ids])):
                rows=ids[d.source[ids]==src]
                pos=np.searchsorted(roster,d.owner[rows])
                assert np.array_equal(roster[pos],d.owner[rows])
                parts.append(packet(x[rows],pos,n))
            levels,masks=zip(*(unpack(buf,n,p) for buf in parts))
            counts=sum(levels)
            owners=np.logical_or.reduce(masks).sum(2)
            wrong=sum(m.sum(2) for m in masks)
            assert (wrong>=owners).all()
            # Direct recomputation without packet code or source-local sums.
            for side in range(2):
                direct=x[ids]==side
                assert np.array_equal(counts[side],direct.sum(0))
                nominal=sum(direct[d.owner[ids]==u].any(0).astype(int) for u in np.unique(d.owner[ids]))
                assert np.array_equal(owners[side],nominal)
            keep=feasible(counts,owners)
            over=feasible(counts,wrong)
            assert not (keep&~over).any()
            visits.append(dict(active=active,packet_bytes=sum(map(len,parts)),
                               candidates=int(keep.sum()),false_admissions=int((over&~keep).sum()),
                               largest_overcount=int((wrong-owners).max())))
        output.append(dict(fold=f,visits=visits))
        print(f,file=sys.stderr,flush=True)
    return dict(folds=output,pins={f:sha((ROOT/f).read_bytes())for f in ('roster.py','roster.md','drift.py')})

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(json.dumps(panel(Path(sys.argv[1])),sort_keys=True,indent=2))

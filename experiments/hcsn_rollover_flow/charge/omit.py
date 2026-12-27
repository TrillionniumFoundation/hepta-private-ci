"""Certify a two-rank decision against all allowed centroids, or request further keys."""
import sys
import json
import numpy as np
from charge.integer import source
from charge.geometry import panels,ROOT,A,decide,full,rates

FILE=ROOT/"omit.json"
RADIUS=56


def guarded(p,order,d,strictly_above,metric=False):
    # Only distance comparisons go through the independently verified predicate.
    # Bounds, products by small constants, indices, packing and control are on host.
    deltas=((p[::2]-p[1::2])**2).sum(1).tolist()
    assert (p**2).sum(1).max()<=39**2
    pivot=(((2*p[:,None]-p[None,::2]-p[None,1::2])**2).sum(2)).tolist()
    def separated(k,x,j,cap):
        A=pivot[k][j]
        h=A+4*x
        assert x<=78**2 and A<=156**2 and h**2<2**32
        return strictly_above(h,cap) and strictly_above((h-cap)**2,16*A*x)
    for (a,b),(u,v) in zip(order.tolist(),d.tolist(),strict=True):
        assert a!=b and 0<=u<=v<=A.D*(2*A.LEVEL)**2
        candidate=a
        score=4*u
        tie=not strictly_above(v,u)
        if a//2==b//2:
            dist=2*(u+v)-deltas[a//2]
            assert 0<=dist<2**32
            if strictly_above(score,dist):
                candidate,score,tie=8+a//2,dist,False
            elif not strictly_above(dist,score):
                tie=True
        reject=tie or strictly_above(score,4*RADIUS)
        cutoff=min(score,4*RADIUS)
        missing=set()
        for j,delta in enumerate(deltas):
            if a//2==j==b//2:
                continue
            # Lower bound for 4*q-to-center^2 without a signed u32 subtraction.
            lhs=2*(u+v) if j==a//2 else 4*v
            if not strictly_above(lhs,cutoff+delta):
                if metric and (separated(a,u,j,cutoff) or separated(b,v,j,cutoff)):
                    continue
                missing.update((2*j,2*j+1))
        missing.difference_update((a,b))
        yield -1 if reject else candidate,tuple(sorted(missing))


def replies(p,q,order,d,above,enhanced):
    pairs=list(guarded(p,order,d,above,enhanced))
    return np.array([x for x,_ in pairs]),np.array([len(m) for _,m in pairs]),pairs


def complete(p,q,order,d,pairs):
    # Only request the two-key distances missing from unresolved pairs.
    # A host dot product emulates each additional response.
    out=[]
    for i,(first,missing) in enumerate(pairs):
        if not missing:
            out.append(first)
            continue
        known=dict(zip(order[i].tolist(),d[i].tolist(),strict=True))
        for j in missing:
            known[j]=int(np.sum((p[j]-q[i])**2))
        scores={j:4*z for j,z in known.items()}
        for j in range(0,len(p),2):
            if j in known and j+1 in known:
                scores[8+j//2]=2*(known[j]+known[j+1])-int(np.sum((p[j]-p[j+1])**2))
        win=min(scores,key=scores.get)
        out.append(win if scores[win]<=4*RADIUS and list(scores.values()).count(scores[win])==1 else -1)
    return np.array(out)


def cases():
    # Includes repeated keys, exact ties, zero-radius hits, and off-grid midpoints.
    gen=np.random.default_rng(11453)
    q=np.indices((23,23)).reshape(2,-1).T.astype(np.int32)-11
    count=0
    for _ in range(32):
        p=gen.integers(-11,12,(8,2),dtype=np.int32)
        if count%2==0:
            p[-1]=p[1]
        order,d=A.direct(p,q)
        _,_,pairs=replies(p,q,order,d,lambda a,b:a>b,True)
        np.testing.assert_array_equal(complete(p,q,order,d,pairs),full(p,q,RADIUS))
        count+=len(q)
    return count


def run(data):
    above,_=source()
    out=[]
    for k,(keys,q,_,cue,group) in enumerate(panels(data)):
        p,q=map(A.compact,(keys,q))
        order,d=A.direct(p,q)
        tentative,more,plain=replies(p,q,order,d,above,False)
        metric,extra,pairs=replies(p,q,order,d,above,True)
        np.testing.assert_array_equal(tentative,metric)
        assert (extra<=more).all()
        local=decide(p,order,d,RADIUS)
        np.testing.assert_array_equal(tentative,local)
        correct=full(p,q,RADIUS)
        for reply in (plain,pairs):
            np.testing.assert_array_equal(complete(p,q,order,d,reply),correct)
        miss=more>0
        np.testing.assert_array_equal(tentative[~miss],correct[~miss])
        # Fail closed when extra precision / extra scores cannot be provided.
        reject=np.where(miss,-1,tentative)
        np.testing.assert_array_equal(tentative[extra==0],correct[extra==0])
        tighter=np.where(extra>0,-1,tentative)
        labels=np.where(group==4,8+cue//2,cue)
        out.append(dict(queries=len(more),diff=int((local!=correct).sum()),
                        request=int(miss.sum()),keys=int(more.sum()),maximum=int(more.max()),
                        refused=int(((local!=-1)&miss).sum()),summary=rates(reject,labels,group),
                        metric_requests=int((extra>0).sum()),metric_keys=int(extra.sum()),
                        metric_refusals=int(((local!=-1)&(extra>0)).sum()),tight=rates(tighter,labels,group)))
    return out


def report(data):
    assert len(data)==17
    for row in data:
        assert row["diff"]<=row["request"]<=row["keys"]<=6*row["request"]
        assert 0<=row["maximum"]<=6
        assert row["diff"]<=row["metric_requests"]<=row["request"]
        assert row["metric_requests"]<=row["metric_keys"]<=row["keys"]
        assert sum(r[0] for r in row["summary"])==row["queries"]
        for total,no,one,two,ok,wrong in row["summary"]:
            assert total==no+one+two==no+ok+wrong
    for panel in (data[:1],data[1:]):
        print({k:sum(r[k] for r in panel) for k in ("queries","request","refused","diff","keys")})
        print(np.sum([r["summary"] for r in panel],axis=0))
        print({k:sum(r[k] for r in panel) for k in ("metric_requests","metric_keys","metric_refusals")})
        print(np.sum([r["tight"] for r in panel],axis=0))
    assert sum(r["diff"] for r in data[1:])==3


if __name__=="__main__":
    assert __debug__ and cases()==16928
    if len(sys.argv)>1:
        new=run(sys.argv[1])
        if "--write" in sys.argv:
            FILE.write_text(json.dumps(new,separators=(",",":"))+"\n")
        assert new==json.loads(FILE.read_text())
    report(json.loads(FILE.read_text()))

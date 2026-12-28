"""Single and registered pair decoding with a local geometric rejection rule."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
from charge import address as A
from entropy.study import features

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"geometry.json"
R=(56,28,112)
SET=("stored","small","medium","missing_frame","mixture","unregistered","unlisted")


def panels(data):
    keys,queries,payload,cues,group,_=A.make(data)
    masks=np.isin(group,[0,1,2,4,5,6])
    yield keys,queries[masks],payload,cues[masks],np.select([group[masks]==i for i in (0,1,2,4,5,6)],range(6))
    with np.load(Path(data)/"transfer"/"har.npz",allow_pickle=False) as h:
        x=h["x"][:7352].astype(float)
        idx=np.isin(h["who"][:7352],[8,17,25,30])
    tr=x[~idx]
    n=len(tr)
    mean=tr.mean((0,1))
    sigma=np.maximum(tr.std((0,1)),1.e-6)
    def encode(z):
        return A.unit(features(((z-mean)/sigma).clip(-5,5),n,"har")[:,:A.D])
    bank=encode(tr)
    out=encode(np.concatenate((tr,x[idx])))[n:]
    assert n==5911 and len(out)==1441
    prev=np.argmax(keys@bank.T,1)
    np.testing.assert_allclose(keys,bank[prev],atol=1e-11,rtol=0)
    used=set(prev.tolist())
    assert len(used)==8
    rng=np.random.default_rng(81321)
    noisegen=np.random.default_rng(7803)
    for trial in range(16):
        anchors=rng.choice(sorted(set(range(n))-used),4,replace=False)
        used.update(anchors)
        pairs=[]
        for i in anchors:
            sim=bank@bank[i]
            sim[list(used)]=-np.inf
            j=int(sim.argmax())
            pairs.extend((i,j))
            used.add(j)
        assert len(used)==8*(2+trial)
        key=bank[pairs]
        payload=noisegen.choice(np.arange(1,256,dtype=np.uint8),8,replace=False)
        noise=A.unit(noisegen.standard_normal((8,8,A.D)))
        parts=[key]
        for a in (.08,.30):
            parts.append(A.unit(key[None]+a*noise).reshape(-1,A.D))
        omit=np.repeat(tr[pairs][None],8,axis=0)
        for j in range(8):
            omit[j,:,j]=omit[j,:,j-1 if j else 1]
        parts.append(encode(np.concatenate((tr,omit.reshape(-1,8,12))))[n:])
        parts.append(np.vstack([A.unit(p*key[::2]+(1-p)*key[1::2]) for p in (.45,.5,.55)]))
        parts.append(out)
        parts.append(A.unit(np.array([key[i]+key[j] for i in range(8) for j in range(i+1,8) if i//2!=j//2])))
        labels=np.concatenate((np.tile(np.arange(8),25),np.tile(np.arange(0,8,2),3),np.full(len(out)+24,-1)))
        groups=np.repeat(np.arange(7),[len(v) for v in parts])
        yield key,np.vstack(parts),payload,labels,groups


def rates(kind,target,group):
    rows=[]
    for i in np.unique(group):
        take=group==i
        y=kind[take]
        ref=target[take]
        ok=(ref>=0)&(y==ref)
        rows.append([int(take.sum()),int((y<0).sum()),int(((y>=0)&(y<8)).sum()),
                     int((y>=8).sum()),int(ok.sum()),int(((y>=0)&~ok).sum())])
    return rows


def decide(p,order,d,r):
    a,b=order.T
    u,v=d.T
    legal=a//2==b//2
    delta=((p[a]-p[b])**2).sum(1)
    q4=2*(u+v)-delta
    assert (q4>=0).all()
    pair=legal&(q4<4*u)
    answer=np.where(pair,8+a//2,a)
    reject=(np.where(pair,q4,4*u)>4*r)|(legal&(q4==4*u))
    # Abstain on a nearest-single tie too, unless the midpoint is strictly closer.
    return np.where(reject|((u==v)&~pair),-1,answer)


def full(p,q,r):
    centers=np.vstack((2*p,p[::2]+p[1::2]))
    dist=((2*q)**2).sum(1)[:,None]+(centers**2).sum(1)-4*q@centers.T
    best=dist.argmin(1)
    smallest=dist.min(1)
    return np.where((smallest>4*r)|((dist==smallest[:,None]).sum(1)>1),-1,best)


def trial(row,exe):
    keys,queries,payload,cue,group=row
    p,q=A.compact(keys),A.compact(queries)
    rank,d=A.direct(p,q)
    target=np.where(group==4,8+cue//2,cue)
    out={}
    if exe is not None:
        masks,measured,diag=A.search(exe,p,q)
        got=A.value_store(payload,masks)
        np.testing.assert_array_equal(got,payload[rank])
        order=masks.argmax(2)
        np.testing.assert_array_equal(order,rank)
        np.testing.assert_array_equal(measured,d)
        rank,d=order,measured
        out["steps"]=sum(m["updates"] for m in diag)
        out["read_values"]=int(got.size)
    strict,both=A.policies(d)
    out["original_one"]=rates(np.where(strict,rank[:,0],-1),target,group)
    # An unregistered pair returned by the unconditional two-answer baseline counts as a wrong answer.
    out["original_two"]=rates(np.where(both,np.where(rank[:,0]//2==rank[:,1]//2,8+rank[:,0]//2,12),-1),target,group)
    for r in R:
        winner=decide(p,rank,d,r)
        exhaustive=full(p,q,r)
        result=rates(winner,target,group)
        out[str(r)]=result
        out["scan"+str(r)]=rates(exhaustive,target,group)
        out["different"+str(r)]=int((winner!=exhaustive).sum())
        if exe is not None:
            # The two addressed payloads have to implement each accepted decision.
            single=(winner>=0)&(winner<8)
            pair=winner>=8
            np.testing.assert_array_equal(got[single,0],payload[winner[single]])
            j=2*(winner[pair]-8)
            np.testing.assert_array_equal(np.sort(got[pair],1),np.sort(payload[np.column_stack([j,j+1])],1))
    return out


def run(data):
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/"stream"
        subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",ROOT/"stream.cpp","-o",exe],check=True)
        rows=[]
        for i,row in enumerate(panels(data)):
            print("testing bank",i,flush=True)
            rows.append(trial(row,exe if i<2 else None))
    return rows


def check(rows):
    assert len(rows)==17
    for i,z in enumerate(rows):
        counts=[8,64,64,64,12]+([1441,24] if i else [2947])
        if i<2:
            assert z["read_values"]==2*sum(counts)
            assert z["steps"]==16*sum(1107+103+(47*t)%152+34+t%5 for t in range(sum(counts)))
        for tag,entries in z.items():
            if isinstance(entries,int):
                continue
            assert [e[0] for e in entries]==counts
            for n,no,s,p,ok,bad in entries:
                assert min(no,s,p,ok,bad)>=0 and n==no+s+p==no+ok+bad
        for lo,hi in ((28,56),(56,112)):
            for prefix in ("","scan"):
                for a,b in zip(z[prefix+str(lo)],z[prefix+str(hi)],strict=True):
                    assert a[1]>=b[1] and a[4]<=b[4] and a[5]<=b[5]
    for key in ("original_one","original_two","28","56","112","scan56"):
        stats=np.array([r[key] for r in rows[1:]])
        print(key,"new",stats.sum(0).tolist(),"outsiders",int(stats[:,5,-1].min()),int(stats[:,5,-1].max()))
        print(key,"old",rows[0][key])
    print("changes vs exhaustive", [sum(r["different"+str(k)] for r in rows[1:]) for k in R])


if __name__=="__main__":
    assert __debug__
    if len(sys.argv)>1:
        rows=run(sys.argv[1])
        check(rows)
        if "--write" in sys.argv:
            OUT.write_text(json.dumps(rows,ensure_ascii=False,separators=(",",":"))+"\n")
        assert rows==json.loads(OUT.read_text())
    else:
        check(json.loads(OUT.read_text()))

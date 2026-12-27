"""Label-free content addressing with two successive physical firing decisions."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np

from charge import stream, restart_bound as J, bound as C
from entropy.study import features
from implicit.cell import R0,step
from graded.refine import decimal

ROOT=Path(__file__).resolve().parent
DEST=ROOT/"address.json"
N,K,D=1024,8,168
LEVEL=32
ALPHA=1/128
RADIUS=220
GAP=80
GRID=16384
SEED=71057
IDLE=0
GROUPS=("stored","small","medium","large","missing_frame","mixture","unregistered")


def certificate():
    # For a unit 168-vector rounded to the 1/32 mesh, the norm is <= B.
    assert D<13**2 and LEVEL==32 and Q(ALPHA)==Q(1,128)
    b=1+Q(13,64)
    priority=Q(K-1,GRID)
    assert GRID==2*LEVEL**2*K
    strength=Q(ALPHA)*(b*b+b*b/2+priority+4)
    spread=2*b*b+priority
    assert strength<C.CAP and spread<4
    charge=C.error("single",19,None)+J.OFFSET
    score=charge/Q(ALPHA)
    assert Q(1,GRID)-2*score>J.SEAM
    assert 2*LEVEL**2*score<Q(1,2)
    assert D*(2*LEVEL)**2<2**31
    return dict(max_total_charge=decimal(strength),max_score_spread=decimal(spread),
                max_score_error=decimal(score),decoded_gap_min=decimal(Q(1,GRID)-2*score,True),
                distance_error=decimal(2*LEVEL**2*score),seam=str(J.SEAM))


def unit(x):
    v=np.linalg.norm(x,axis=-1,keepdims=True)
    assert np.all(v>0)
    return x/v


def make(data):
    path=Path(data)/"transfer"/"har.npz"
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest=="5c89e67442cca4780c9265fa79829fdb1beeb1bf6c6b7c5a79e020bae9bec9f9"
    with np.load(path,allow_pickle=False) as source:
        # The activity-label array is never accessed.
        raw=source["x"].astype(float)
        ids=source["who"]
    train=~np.isin(ids[:7352],[8,17,25,30])
    tr=raw[:7352][train]
    assert tr.shape==(5911,8,12)
    assert not set(ids[:7352][train])&set(ids[7352:])
    n=len(tr)
    mean=tr.mean((0,1))
    std=np.maximum(tr.std((0,1)),1.e-6)
    def encode(z):
        z=((z-mean)/std).clip(-5,5)
        return unit(features(z,n,"har")[:,:D])
    bank=encode(tr)
    pairs=[]
    anchors=[0,1300,2900,4400]
    used=set(anchors)
    for i in anchors:
        similarities=bank@bank[i]
        similarities[list(used)]=-np.inf
        j=int(similarities.argmax())
        assert j not in used
        pairs.extend((i,j))
        used.add(j)
    keys=bank[pairs]
    rng=np.random.default_rng(SEED)
    payload=rng.choice(np.arange(1,256,dtype=np.uint8),K,replace=False)
    # No parameters or dictionary contents depend on the query pool.
    modes=[keys]
    cue=[np.arange(K)]
    noise=unit(rng.standard_normal((8,K,D)))
    for a in (.08,.30,.55):
        modes.append(unit(keys[None]+a*noise).reshape(-1,D))
        cue.append(np.tile(np.arange(K),len(noise)))
    obscured=np.repeat(tr[pairs][None],8,axis=0)
    for j in range(8):
        obscured[j,:,j]=obscured[j,:,max(1,j)-1 if j else 1]
    mixtures=[]
    for p in (.45,.5,.55):
        mixtures.extend(unit(p*keys[::2]+(1-p)*keys[1::2]))
    test=raw[7352:]
    o=obscured.reshape(-1,8,12)
    f=encode(np.concatenate((tr,o,test)))
    np.testing.assert_allclose(f[:n],bank,atol=1.e-11,rtol=0)
    modes.extend((f[n:n+len(o)],np.array(mixtures),f[n+len(o):]))
    cue.extend((np.tile(np.arange(K),8),np.tile(np.arange(0,K,2),3),np.full(len(test),-1)))
    query=np.concatenate(modes)
    group=np.repeat(np.arange(len(modes)),[len(a) for a in modes])
    assert query.shape==(3223,D)
    pair_cos=np.sum(keys[::2]*keys[1::2],axis=1)
    return keys,query,payload,np.concatenate(cue),group,pair_cos


def compact(x):
    p=np.rint(x*LEVEL).astype(np.int32)
    assert abs(p).max()<=LEVEL and np.all(4*np.sum(p*p,axis=1)<=77**2)
    return p


def direct(p,q):
    # Reference only. It is never supplied to the physical search.
    distances=np.sum(q*q,1)[:,None]+np.sum(p*p,1)[None]-2*q@p.T
    # Direct top two via two reductions, preferring smaller bank slot on a tie.
    first=distances.argmin(1)
    other=distances.copy()
    other[np.arange(len(q)),first]=np.iinfo(np.int32).max
    second=other.argmin(1)
    rank=np.column_stack((first,second))
    return rank,np.take_along_axis(distances,rank,axis=1)


def read_pair(a,b):
    # Smooth plateau after a worst-case absolute error of .007 on each read.
    def gate(v):
        t=np.clip((v-.008)/.015,0.,1.)
        return t*t*(3-2*t)
    def combine(v,w):
        return 1-(1-gate(v))*(1-gate(w))
    # Neither bound uses knowledge of which slot won.
    low=combine(np.maximum(abs(a)-.007,0),np.maximum(abs(b)-.007,0))
    high=combine(abs(a)+.007,abs(b)+.007)
    np.testing.assert_array_equal(low,high)
    assert np.all((low==0)|(low==1))
    return low


def search(exe,p,q):
    """Physical pass 2 takes only the query and the fired mask from pass 1."""
    n=len(q)
    w=np.zeros((N,K))
    w[:D]=p.T/LEVEL
    bias=np.arange(K-1,-1,-1)/GRID
    w[D]=bias-np.sum(p*p,1)/(2*LEVEL**2)
    w[D+1:D+1+K]=-4*np.eye(K)
    x=np.zeros((n,N))
    x[:,:D]=q/LEVEL
    x[:,D]=1.
    masks=[]
    dist=[]
    diagnostics=[]
    for i in range(2):
        assert ((abs(x)@abs(w))*ALPHA).max()<.05
        def inspect(raw,scale,_):
            assert np.all(raw[:,:,20]==13)
            mask=read_pair(raw[:,:,13],raw[:,:,14])
            np.testing.assert_array_equal(mask.sum(1),np.ones(n))
            if i:
                assert not (mask*masks[0]).any()
            # This read uses the returned pulse observations to gate scores.
            score=stream.packed(raw[:,:,8],19)[0]/(.45*scale)
            y=(score*mask).sum(1)-(mask@bias)
            rounded=np.rint(np.sum(q*q,1)-2*LEVEL**2*y).astype(np.int32)
            masks.append(mask)
            dist.append(rounded)
        # The generic audit routine accepts a truth field. A dummy is necessary
        # for its unused accuracy column. It is never transmitted to stream.cpp.
        model=(x,w,np.zeros(n,dtype=int),ALPHA,None)
        trial=stream.trial(None,exe,"content",IDLE,inspect=inspect,extended=True,model=model)
        diagnostics.append({k:trial[k] for k in (
            "rows","lanes","updates","transfer_bytes","prefix_error","terminal_score_error",
            "min_gap","main_drive","return_drive","return_end","min_active","max_quiet",
            "erase_drive","erase_end","changed")})
        if i==0:
            x[:,D+1:D+1+K]=masks[0]
    return np.stack(masks,axis=1),np.stack(dist,axis=1),diagnostics


def value_store(payload,masks):
    """Separate running payload clock. Overlapping reads of one persistent bank."""
    n=len(masks)
    bits=np.unpackbits(payload[:,None],axis=1,bitorder="little")
    rng=np.random.default_rng(SEED+97)
    s=np.zeros((K,8))
    h=np.full_like(s,R0)
    s,h=step(s,h,-.5*bits,.45,1.)
    quotes=[]
    for j in range(2,103+n+38):
        s,h=step(s,h,rng.choice([-4.9e-7,4.9e-7],size=s.shape),.45,1.)
        if j>=103:
            quotes.append(np.expm1(s))
    quotes=np.array(quotes)
    times=np.arange(n)
    selected=[]
    for obs in (quotes[times],quotes[times+34+times%5]):
        selected.append(np.einsum("nik,nkb->nib",masks,obs))
    data=read_pair(*selected).astype(np.uint8)
    return np.packbits(data,axis=-1,bitorder="little")[:,:,0]


def policies(d):
    strict=(d[:,0]<=RADIUS)&(d[:,1]-d[:,0]>=GAP)
    both=d[:,1]<=RADIUS
    return strict,both


def summarize(keys,queries,payload,cue,group,masks,dist,returned):
    p,q=compact(keys),compact(queries)
    digital,d=direct(p,q)
    # Comparison to an unquantized cosine scan on the original unit vectors.
    f=queries@keys.T
    natural=np.argsort(-f,kind="stable",axis=1)[:,:2]
    analog_d=2*LEVEL**2*(1-np.take_along_axis(f,natural,axis=1))
    active=masks.argmax(2)
    np.testing.assert_array_equal(digital,active)
    np.testing.assert_array_equal(payload[digital],returned)
    np.testing.assert_array_equal(dist,d)
    strict,both=policies(dist)
    analog_strict,analog_both=policies(analog_d)
    rows=[]
    for j,mode in enumerate(GROUPS):
        subset=group==j
        target=cue[subset]
        ranking=active[subset]
        single=strict[subset]
        pair=both[subset]
        values=returned[subset]
        record=dict(mode=mode,queries=int(subset.sum()),strict_accept=int(single.sum()),
                    strict_reject=int((~single).sum()),two_values=int(pair.sum()),
                    tied_nearest=int(np.sum(dist[subset,0]==dist[subset,1])),
                    float_top_changed=int(np.sum(ranking[:,0]!=natural[subset,0])),
                    float_pair_changed=int(np.sum(np.any(np.sort(ranking,axis=1)!=
                                                         np.sort(natural[subset],axis=1),axis=1))),
                    float_accept_changed=int(np.sum(single!=analog_strict[subset])),
                    float_strict_accept=int(analog_strict[subset].sum()),
                    float_two_values=int(analog_both[subset].sum()))
        if mode=="mixture":
            gold=np.sort(np.column_stack((payload[target],payload[target+1])),axis=1)
            ok=np.all(np.sort(values,axis=1)==gold,axis=1)
            record.update(both_correct=int((pair&ok).sum()),strict_ambiguous_accept=int(single.sum()))
        elif mode=="unregistered":
            record.update(false_accept=int(single.sum()))
        else:
            expected=payload[target]
            ok=values[:,0]==expected
            record.update(top_correct=int(ok.sum()),top_two_cover=int(np.sum(np.any(
                values==expected[:,None],axis=1))),strict_correct=int((single&ok).sum()),
                          strict_wrong=int((single&~ok).sum()))
        rows.append(record)
    return rows


def run(data):
    keys,queries,payload,cue,group,cos=make(data)
    p,q=compact(keys),compact(queries)
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/"stream"
        subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",ROOT/"stream.cpp",
                        "-o",exe],check=True)
        masks,dist,trials=search(exe,p,q)
    print("Rank banks complete",flush=True)
    received=value_store(payload,masks)
    rows=summarize(keys,queries,payload,cue,group,masks,dist,received)
    swapped=value_store(np.roll(payload,1),masks)
    assert np.all(swapped!=received)
    expect=np.einsum("nkb,b->nk",masks,np.roll(payload,1))
    np.testing.assert_array_equal(swapped,expect)
    return dict(certificate=certificate(),seed=SEED,keys=K,width=D,queries=len(q),
                minimum_pair_cosine=float(cos.min()),maximum_pair_cosine=float(cos.max()),
                rank_replays=trials,score_changes=0,payload_changes=0,swapped_matches=int(swapped.size),
                records=rows)


def check(result):
    assert result["certificate"]==certificate()
    assert result["seed"]==SEED and result["keys"]==K and result["width"]==D
    n=result["queries"]
    assert n==3223 and result["swapped_matches"]==n*2
    assert C.N==N and J.BITS==19
    assert 2*K*19==304 and 2*n*((19*K+7)//8)==122474
    assert K*D+K==1352 and K*8*(103+n+37)==215232
    assert sum(r["updates"] for r in result["rank_replays"])==68145568
    assert Q(".032")/Q("1.032")-Q(".007")>Q(".023")
    assert Q(".0003")/Q(".9997")+Q(".007")<Q(".008")
    assert result["score_changes"]==result["payload_changes"]==0
    assert .85<result["minimum_pair_cosine"]<result["maximum_pair_cosine"]<1.
    assert len(result["rank_replays"])==2
    for r in result["rank_replays"]:
        assert r["rows"]==n and r["lanes"]==K and r["changed"]==0
        assert r["transfer_bytes"]==n*19
        assert r["max_quiet"]<.008<.023<r["min_active"]
        assert r["min_gap"]>3.e-5 and r["main_drive"]<.136
        assert r["prefix_error"]<1.1e-8 and r["terminal_score_error"]<1.e-5
        assert max(r["return_end"],r["erase_end"])<.0003
        assert max(r["return_drive"],r["erase_drive"])<.53
    rows=result["records"]
    assert [v["mode"] for v in rows]==list(GROUPS)
    assert [v["queries"] for v in rows]==[8,64,64,64,64,12,2947]
    assert all(v["strict_accept"]+v["strict_reject"]==v["queries"] for v in rows)
    assert rows[0]["top_correct"]==8 and rows[1]["top_correct"]==64
    assert rows[-2]["both_correct"]==12 and rows[-2]["strict_accept"]==0
    assert rows[-1]["false_accept"]==rows[-1]["strict_accept"]==2
    assert rows[-1]["two_values"]==56 and rows[-1]["float_top_changed"]==398
    assert all(v["top_correct"]==v["queries"] and v["strict_wrong"]==0 for v in rows[:5])
    assert sum(v["strict_correct"] for v in rows[:5])==133


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("data",nargs="?",help="HCSN10 data root")
    arg.add_argument("--write",action="store_true")
    args=arg.parse_args()
    if args.write and not args.data:
        arg.error("--write requires HCSN10")
    if args.data:
        result=run(args.data)
        print(json.dumps(result,indent=2))
        check(result)
        if args.write:
            DEST.write_text(json.dumps(result,indent=2)+"\n")
    saved=json.loads(DEST.read_text())
    check(saved)
    if args.data:
        from reset.plan import verify
        verify(result,saved)
    print("Verified content-addressing summary.")

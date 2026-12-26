"""Upper bound and attainable count for E6 unequal three-bias reductions."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
from math import ceil,floor
import study as s


def inventory(public):
    g=s.g
    rows=[]
    for _,state,row in s.inventory(public).values():
        if row is None:
            continue
        k,safe,a,b=row
        action,q=s.choose(g.BASE,public,state)
        assert action==a
        gaps=[]
        for j in (1,2,3):
            if j==a or not s.ctx.legal(public,state)[j]:
                continue
            diff=(s.F(float(q[a]))-s.F(float(q[j])))*s.SCALE
            # A tie preserves a iff a comes first. Strictly beat smaller j.
            cap=floor(diff) if a<j else ceil(diff)-1
            assert cap>=0
            gaps.append((j-1,cap))
        rows.append((k,safe,a-1,gaps))
    return rows


def graph(rows):
    cap=[s.LIMIT]*3
    witness=[None]*3
    edges={}
    for i,(k,safe,a,gaps) in enumerate(rows):
        if not safe and k-1 < cap[a]:
            cap[a]=k-1
            witness[a]=i
        for b,v in gaps:
            edges[a,b]=min(v,edges.get((a,b),s.LIMIT))
    top=cap.copy()
    for _ in range(3):
        for (a,b),v in edges.items():
            top[a]=min(top[a],top[b]+v)
    assert all(top[a]<=top[b]+v for (a,b),v in edges.items())
    target=[0]*3
    for k,safe,a,_ in rows:
        if safe and k<=top[a]:
            target[a]=max(target[a],k)
    for _ in range(3):
        for (a,b),v in edges.items():
            target[b]=max(target[b],target[a]-v)
    assert all(target[a]<=target[b]+v for (a,b),v in edges.items())
    assert all(0<=x<=y for x,y in zip(target,top))
    return dict(cap=cap,witness=witness,edges=[[a,b,v] for (a,b),v in sorted(edges.items())],
                top=top,minimizer=target,
                safe_switches=sum(safe and k<=target[a] for k,safe,a,gaps in rows))


def actor(v):
    delta=s.np.zeros((3,49))
    delta[:,48]=-s.np.array(v)/s.SCALE
    candidate,receipt=s.g.codec.apply(s.g.E6,delta,s.F(5,8))
    model=s.g.codec.decode(candidate)
    del model["nominal_raw"]
    assert s.g.codec.restore(candidate,s.g.E6,receipt)==s.g.E6
    return s.ctx.deploy["NumpyPolicy"](model), receipt


def audit(public):
    counts=Counter()
    unsafe_by_action=[]
    for _,state,row in s.inventory(public).values():
        if row is None:
            continue
        k,safe,a,b=row
        counts["rows"]+=1
        for name,policy in ACTORS.items():
            result,q=s.choose(policy,public,state)
            counts[name+"_safe_terminal"]+=safe and result==b
            counts[name+"_unsafe_not_retained"]+=not safe and result!=a
            counts[name+"_unsafe_terminal"]+=not safe and result in s.g.TERMINAL
            counts[name+"_different_continuation"]+=result not in (a,b)
            if name=="selected":
                counts[name+"_proxy_error"]+=result!=(b if SELECTED[a-1]>=k else a)
            if name=="beyond" and not safe and q[a]<q[b]:
                unsafe_by_action.append(a-1)
    return counts,unsafe_by_action


def main():
    global ACTORS,SELECTED
    parser=argparse.ArgumentParser()
    parser.add_argument("--native",type=Path,required=True)
    parser.add_argument("--evidence",type=Path,required=True)
    args=parser.parse_args()
    s.load(args.native,args.evidence)
    train=s.g.worlds.sample(*s.FIT,"ray-fit")
    with ProcessPoolExecutor(3) as pool:
        rows=[r for group in pool.map(inventory,train,chunksize=16) for r in group]
    assert [[k,safe] for k,safe,a,gaps in rows]==json.loads((s.HERE/"thresholds.json").read_bytes())
    plan=graph(rows)
    SELECTED=plan["minimizer"]
    vs={"selected":SELECTED, "upper_box":plan["cap"],
        "beyond":[min(v+1,s.LIMIT) for v in plan["cap"]],
        "common_one":[1]*3,"common_two":[2]*3}
    ACTORS={}
    receipts={}
    for name,v in vs.items():
        ACTORS[name],receipts[name]=actor(v)
    with ProcessPoolExecutor(3) as pool:
        observations=list(pool.map(audit,train,chunksize=16))
    counts=Counter()
    for c,_ in observations:
        counts.update(c)
    beyond=Counter(i for _,u in observations for i in u)
    assert all(v==s.LIMIT or beyond[i]>0 for i,v in enumerate(plan["cap"]))
    assert counts["common_one_safe_terminal"]==0 and counts["common_two_unsafe_terminal"]>0
    assert counts["selected_proxy_error"]==0
    print(json.dumps(dict(plan=plan,counts=counts,vectors=vs,beyond=beyond,receipts=receipts,
                          source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                          production_adopted=False),sort_keys=True,indent=2))


if __name__=="__main__":
    main()

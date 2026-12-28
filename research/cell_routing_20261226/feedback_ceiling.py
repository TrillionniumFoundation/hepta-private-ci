"""Recount the fixed-dispatch ceiling and check every update against a finite lattice."""
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np

from circuit_recount import BIDS
from feedback_experts import ORIGIN,records
from feedback_readout import S,Q
from massive_data import checked
from massive_panel import body,require
from reserve_check import FROZEN
from reserve_trial import arrays

DEV="8b7fe8f55605bc3c3e3906dfda1f2817c7326b058a86e8dc80538f8ae6b92079"
TEST="c90cfe02601ed1e193b6cae3517da981d58d95907e25075de1592b29b3999c13"


def lattice():
    # Enumerate by remaining budget, then sort ties by the expanded unit moves.
    def walk(row,budget):
        if len(row)==9:
            yield row
        else:
            for m in range(-budget,budget+1):
                yield from walk(row+(m,),budget-abs(m))
    def key(row):
        return sum(map(abs,row)),tuple(2*i+int(m>0) for i,m in enumerate(row) for _ in range(abs(m)))
    a=np.array(sorted(walk((),3),key=key),dtype=np.int64)
    b=np.array([[m if r==i else 0 for r in range(9)]
                for i in range(9) for m in (-1,1,-2,2,-3,3)])
    require(a.shape==(1159,9) and (a[0]==0).all(),"lattice")
    return a,np.vstack((np.zeros_like(b[:1]),b))


def serialize(w):
    require(w.shape==(9,4) and np.abs(w[:8]).sum(0).max()<=S and
            w.max()<=32767 and w.min()>=-32768,"weights")
    return ORIGIN[:168]+w.astype("<i2").tobytes()


def check_step(kind,w,h,y,whole,single):
    err=y-h@w
    if kind=="bp":
        # Minimize distance to the real step, dropping the constant and
        # multiplying by the common positive denominator 9Q.
        criterion=9*Q*(whole*whole).sum(1)[:,None]-2*(whole@h)[:,None]*err[None,:]
        ids=criterion.argmin(0)
        d=whole[ids].T
    else:
        moves=single if kind=="hia" else whole
        ids=np.square((moves@h)[:,None]-err).argmin(0)
        d=moves[ids].T
    return w+d


def learn(rows,truth,report):
    whole,single=lattice()
    matrix={}
    decisions=0
    for name,entry in report["models"].items():
        kind,policy=name.split("_")
        fitted=[np.zeros((9,4),dtype=np.int64) for _ in entry]
        state=sha256()
        actions=0
        for i,service,x,choices,vote,weighted in rows:
            label=truth[i,service]
            hit=np.array(choices)==label
            if not hit.any() or hit.all():
                continue
            idx=([service] if policy=="local" else [0] if policy=="shared"
                 else [s for s in range(10) if s!=service])
            h=np.r_[(np.array(x)*2+2048)//S-S,S]
            y=6*S*(4*hit.astype(np.int64)-int(hit.sum()))
            for s in idx:
                fitted[s]=check_step(kind,fitted[s],h,y,whole,single)
                state.update(bytes([s])+serialize(fitted[s]))
                actions+=1
        require(state.hexdigest()==report["transitions"][name] and
                actions==report["stats"][name]["calls"] and
                entry==[serialize(w).hex() for w in fitted],"transition replay "+name)
        matrix[name]=fitted
        decisions+=actions
    return matrix,decisions


def score(matrix,rows,truth,report):
    service_rows=[[] for _ in range(10)]
    checksum=sha256()
    for i,j,x,a,vote,weighted in rows:
        h=np.r_[(np.array(x)*2+2048)//S-S,S]
        p=dict(zip(("adaptive","bp","blend","exemplar"),a,strict=True))
        p.update(plurality=vote,weighted=weighted)
        require(vote==max(a,key=a.count),"plurality")
        for kind in ("hia","full","bp"):
            for policy in ("local","shared","omit"):
                key=kind+"_"+policy
                w=matrix[key][0 if policy=="shared" else j]
                p[key]=a[int((h@w).argmax())]
                checksum.update(serialize(w))
        checksum.update(body([i,j,x,p]))
        label=int(truth[i,j])
        p["any"]=label if label in a else -3
        service_rows[j].append((label,p))
    require(checksum.hexdigest()==report["stream"],"action commitments")
    ceiling=[]
    for service,block in enumerate(service_rows+[sum(service_rows,[])]):
        r=report["services"][service] if service<10 else report["total"]
        counts={a:sum(y==p[a] for y,p in block) for a in block[0][1]}
        require(counts==r["correct"] and len(block)==r["n"] and
                sum(y>=0 for y,p in block)==r["known"] and sum(y==-2 for y,p in block)==r["other"] and
                sum(y==-1 for y,p in block)==r["unknown"],"counts")
        for a,bases in r["pairs"].items():
            for b,gain,loss in bases:
                require(sum(p[a]==y!=p[b] for y,p in block)==gain and
                        sum(p[b]==y!=p[a] for y,p in block)==loss,"pairs")
        if service<10:
            need=max(counts["adaptive"],counts["bp"])+1
            ceiling.append(dict(service=service,minimum=need,known=r["known"],
                                union=counts["any"],additional_dispatch=max(0,need-r["known"]),
                                beyond_pool=max(0,need-counts["any"])))
    require(all(sum(r["correct"][name]>=goal["minimum"] for r,goal in
                    zip(report["services"],ceiling,strict=True))==wins
                for name,wins in report["wins_both"].items()),"strict")
    return ceiling


def main(folder,settings,rules):
    menus=checked(Path(settings)/"reserve_frozen.json",FROZEN)["menus"]
    bids=checked(Path(rules)/"circuit_bid.json",BIDS)
    dev=checked(Path("feedback_frozen.json"),DEV)
    test=checked(Path("feedback_scored.json"),TEST)
    x,y,s=records(arrays(Path(folder),"freeze"),menus,bids,True)
    require(s==dev["features"],"development dispatch")
    matrix,count=learn(x,y,dev["report"])
    x,y,s=records(arrays(Path(folder),"score"),menus,bids,False)
    require(s==test["features"] and test["frozen"]==DEV,"test dispatch")
    bounds=score(matrix,x,y,test["report"])
    return dict(development=DEV,test=TEST,transitions=count,services=bounds,
                minimum_total=sum(x["minimum"] for x in bounds),
                new_dispatch=sum(x["additional_dispatch"] for x in bounds),
                beyond_pool=sum(x["beyond_pool"] for x in bounds))


if __name__=="__main__":
    sys.stdout.buffer.write(body(main(*sys.argv[1:]))+b"\n")

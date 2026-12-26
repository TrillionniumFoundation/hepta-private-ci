"""Exact equal-price comparisons using only weights committed before opening Test."""
from collections import Counter,defaultdict
from fractions import Fraction as Q
from pathlib import Path
import json
import sys

from month_fit import MODEL,QUOTA,POLICIES,N
from month_score import DETAIL,GROUP
from month_worker import HERE,check,digest,pin,reference


def compare(fit,folder,report):
    lock=reference()
    ref=json.loads(report.read_bytes())
    check(all(digest(HERE/name)==v for name,v in ref["source"].items()),"scorer")
    heads=(fit/"heads.bin").read_bytes()
    weights=(fit/"controls.bin").read_bytes()
    keep=(folder/"keep.bin").read_bytes()
    check(pin(heads)==lock["models"] and pin(weights)==lock["weights"] and pin(keep)==ref["kept"],"precommit")
    def arm(name):
        data=(folder/(name+".bin")).read_bytes()
        check(pin(data)==ref["arms"][name]["details"],name)
        return DETAIL.iter_unpack(data)
    seq=[arm(name) for name in POLICIES]
    groups=[0]*8
    error=orders=net=capped=trimmed=0
    cases={}
    for tag in ("before","after","half"):
        cases[tag]=Counter()
    ctrl={k:dict(count=Q(0),orders=Q(0),increment=Q(0),distinct=Q(0),error=Q(0)) for k in ("uniform","margin")}
    strata=defaultdict(lambda:[0,0,Q(0),Q(0)])
    stats=Counter()
    gains=[]
    for i,(h,w,new,*details) in enumerate(zip(MODEL.iter_unpack(heads),QUOTA.iter_unpack(weights),
                                                 keep,*seq,strict=True)):
        b,f,r,bits,_,_,_,volume,d,j=h
        check((bits==7)==(d>0) and bool(bits&2)==(2*d+j>0) and bool(bits&4)==(d+j>0),"decisions")
        table=dict(zip(POLICIES,details,strict=True))
        check(table["free"]==table[("skip","season","linear")[f]],"free")
        check(table["four"]==table[("skip","season","linear","always")[r]],"four")
        proposal=table["paid"]
        parent=table["free"]
        check(proposal[2]==volume and parent[2]==0,"actual volume")
        contrast=proposal[0]-parent[0]
        for k,mask in (("before",1),("half",2),("after",4)):
            take=bool(bits&mask)
            check(table[k]==(proposal if take else parent),"composition")
            cases[k]["adopt" if take else "keep"]+=1
            if take and contrast<0:
                cases[k]["false_adopt"]+=1
                cases[k]["false_adopt_loss"]-=contrast
            if not take and contrast>0:
                cases[k]["missed"]+=1
                cases[k]["missed_loss"]+=contrast
            cases[k]["ties"]+=int(contrast==0)
        delta=table["after"][0]-table["before"][0]
        groups[i//GROUP]+=delta
        net+=delta
        orders+=table["after"][2]-table["before"][2]
        error+=table["before"][1]-table["after"][1]
        gains.append(delta)
        capped+=max(-512,min(512,delta))
        trimmed+=new*delta
        if bits&1:
            check(w==(0,0,0,0),"already selected")
            continue
        u,v,s,t=w
        a,m=Q(u,v),Q(s,t)
        check(0<=a<=1 and 0<=m<=1,"selection proportion")
        sets=strata[b,volume]
        sets[0]+=1
        sets[1]+=int(bits&4>0)
        sets[2]+=a
        sets[3]+=m
        for tag,prob in (("uniform",a),("margin",m)):
            data=ctrl[tag]
            data["count"]+=prob
            data["orders"]+=prob*volume
            data["increment"]+=prob*contrast
            data["distinct"]+=prob*contrast*new
            data["error"]+=prob*(parent[1]-proposal[1])
        if bits&4:
            stats["new"]+=1
            stats["wins" if delta>0 else "losses" if delta<0 else "ties"]+=1
    check(len(gains)==N and net==error-64*orders and orders==lock["reads"],"panel")
    check(len(strata)==len(lock["cohorts"]),"strata")
    for b,k,num,q in lock["cohorts"]:
        check(strata[b,k]==[num,q,q,q],"within-stratum equality")
    gates=dict(gain=net>0,groups=sum(x>0 for x in groups)>=6,omit=net>max(groups),capped=capped>0)
    controls={}
    for k,item in ctrl.items():
        check(item["count"]==stats["new"]==lock["extra"] and item["orders"]==orders,"cost")
        check(item["increment"]==item["error"]-64*orders,"fee")
        advantage=net-item["increment"]
        gates[k]=advantage>0
        controls[k]=dict(expected_net=str(item["increment"]+ref["arms"]["before"]["net"]),
                         increment=str(item["increment"]),difference=str(advantage),approx=round(float(advantage),6),
                         dedup_difference=str(trimmed-item["distinct"]))
    bases={k:ref["arms"]["after"]["net"]-ref["arms"][k]["net"] for k in POLICIES if k!="after"}
    return dict(net=net,orders=orders,gross=error,groups=groups,omit=net-max(groups),capped=capped,distinct=trimmed,
                low=min(gains),high=max(gains),wins=sum(v>0 for v in gains),ties=gains.count(0),
                losses=sum(v<0 for v in gains),changes=dict(stats),decisions=cases,comparisons=bases,
                controls=controls,strata=len(strata),gates=gates,passed=all(gates.values()),
                source=digest(Path(__file__)),report=digest(report))


if __name__=="__main__":
    print(json.dumps(compare(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))

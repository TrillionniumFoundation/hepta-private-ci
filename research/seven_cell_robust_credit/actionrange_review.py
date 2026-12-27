"""Independent sharpness and subset check on the archived C panels."""
from itertools import combinations, product
from pathlib import Path
import sys

from daycenter import Kernel, scalar
from daycenter_review import model, recompute, statistics
from fremont_daily import check, fingerprint, wire
from second_review import inspect, read


def sign(lo,hi):
    return "gain" if lo>0 else "retain" if hi<=0 else "open"


def verify_one(row,observations,selected,policy,take,score):
    # Original archive has a complete 115-day by 24-hour grid in every C.
    n=len(observations)
    check(n==2760)
    old=selected[policy]
    new=selected["transfer"]
    same=set(range(n))-(old^new)
    minus=old-new
    plus=new-old
    check(len(old)==len(new)==row["parent_reads"]==690)
    check(len(minus)==len(plus)==row["swaps"])
    err=[abs(x-y) for _,_,x,y in observations]
    width=[max(x,1000000-x) for _,_,x,y in observations]
    observed=sum(err[i] for i in minus)
    true=sum(err[i] for i in plus)-observed
    check(row["full"]==true==score[policy]["loss"]-score["transfer"]["loss"])
    later={i for i in plus if i+168<n}
    unknown=sorted(plus-later)
    check(all(observations[i][3]==observations[i+168][2] for i in range(n-168)))
    check(row["delayed"]==len(later) and row["unknown"]==len(unknown))
    check(len(unknown)<=12)
    def span(i,late):
        if i in same:
            return 0,0
        if i in minus:
            return 20-err[i],20-err[i]
        if late and i in later:
            return err[i]-20,err[i]-20
        return -20,width[i]-20
    proof=[[observations[i][:2],span(i,False),span(i,True)] for i in range(n)]
    check(row["proof"]==fingerprint(proof))
    base=sum(err[i] for i in later)-observed
    start=[-observed,sum(width[i] for i in plus)-observed]
    end=[base,base+sum(width[i] for i in unknown)]
    check(start==row["instant"] and end==row["period"])
    check(sign(*start)==row["initial"] and sign(*end)==row["post"])
    # Enumerate every endpoint assignment, separately from every purchase set.
    possible=[base+sum(bits) for bits in product(*[(0,width[i]) for i in unknown])]
    check(end==[min(possible),max(possible)])
    best={}
    for count in range(len(unknown)+1):
        best[count]=max(base+sum(err[i] for i in bought)-20*count
                        for bought in combinations(unknown,count))
    for k,rank in [("paid",take),("oracle",err)]:
        order=sorted(unknown,key=lambda i:(-rank[i],i))
        history=[]
        for t in range(len(unknown)+1):
            lo=base-20*t+sum(err[i] for i in order[:t])
            hi=lo+sum(width[i] for i in order[t:])
            if t:
                history.append((observations[order[t-1]][:2],lo,hi))
            check(lo<=best[t] and (k!="oracle" or lo==best[t]))
            if sign(lo,hi)!="open":
                break
        check(row[k]==dict(lower=lo,upper=hi,decision=sign(lo,hi),
                           reads=t,fee=20*t,trace=fingerprint(history)))
    check(row["oracle_lower_at_paid_count"]==best[row["paid"]["reads"]])
    check(row["net"]==true-row["paid"]["fee"])
    return dict(worlds=len(possible),subsets=2**len(unknown),best=max(best.values()),
                affordable=max((base+sum(sorted([err[i] for i in unknown],reverse=True)[:t])-1)//t
                               for t in range(1,len(unknown)+1)) if base<=0 and unknown else None)


def run(ab,c,native):
    archive=read("actionrange_replay.json")
    lock=read("second_lock.json")
    scores=read("second_score.json")
    pins={**read("second_ab.json"),**read("second_c.json")}
    check(archive["lock"]==fingerprint(lock) and archive["score"]==fingerprint(scores))
    kernel=Kernel(native)
    output={}
    for name in ["street"+str(y) for y in range(2017,2026)]+["bridge2025"]:
        record=lock["cases"][name]
        recorded=scores["cases"][name]
        panels=[]
        for phase,folder,stamp in zip("ABC",[ab,ab,c],[record["a"],record["b"],recorded["c"]],strict=True):
            panel=name+phase
            panels.append(inspect(folder/(panel+".csv"),int(name[-4:]),phase,pins[panel],stamp))
        a,b,test=panels
        trained=model(a+b)
        fitted=[statistics(trained[j]) for j in range(48)]
        parents=["gap","E_gap","E_auto","shared","auto"]
        methods={n:record["policy"][n] for n in parents+["transfer"]}
        deployed=recompute(fitted,test,methods,kernel,False)
        check(all(item[0]==recorded["scores"][p] for p,item in deployed.items()))
        sets={p:{i*24+h for i,(_,chosen) in enumerate(item[2]) for h in chosen}
              for p,item in deployed.items()}
        observations=[]
        order=[]
        for d,rows in test:
            check([x[0] for x in rows]==list(range(24)))
            for h,j,x,y in rows:
                observations.append((d,h,x,y))
                m,gap,total=fitted[j][:3]
                weight=methods["transfer"][j]
                z=sum(abs(x-b) for _,b in trained[j])
                order.append(scalar(m,gap,z,total,weight)&0xffffffff)
        evidence=archive["cases"][name]
        check(set(evidence)==set(parents))
        output[name]={p:verify_one(evidence[p],observations,sets,p,order,recorded["scores"]) for p in parents}
    check(archive["day_calls"]==kernel.calls==165600 and archive["range_calls"]==276000)
    check(set(output)==set(archive["cases"]))
    stats=[row for case in output.values() for row in case.values()]
    return dict(results=output,records=len(stats),worlds=sum(r["worlds"] for r in stats),
                subsets=sum(r["subsets"] for r in stats),day_calls=kernel.calls,
                archive=fingerprint(archive))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))

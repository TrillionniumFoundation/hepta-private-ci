"""Independent conditional checks, timing distributions, and counterexamples for two attempts."""
from functools import lru_cache
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from ..student_teacher_lag import verify as lag
from ..student_teacher_reuse import stress as old

a,b,audit,check=lag.a,lag.b,lag.audit,lag.check
G,D,Q0,K,R,W,S,T=lag.G,lag.D,lag.Q0,audit.a.K,lag.R,audit.W,lag.S,lag.a.T
HERE=Path(__file__).parent
ZERO=[0,0]
prod=a.r.combined


def difference(x,y):
    return [max(0,x[0]-y[1]),max(0,x[1]-y[0])]


def forecast(hits,costs,law,stats,n):
    """Independently distribute the virtual opening mass over all later boards."""
    alive=[ZERO]*64
    charge=twice=opened=ZERO
    for tick,(pre,follow,post) in enumerate(stats,1):
        base=hits[tick-1]
        charge=a.add(charge,base)
        twice=a.add(twice,prod(base,follow))
        for depth,q in enumerate((pre,post),1):
            used=tick+depth
            start=prod(base,q)
            opened=a.add(opened,start)
            # Start after used+1 charged boards, using one-indexed physical slots.
            for frame in range(used+2,n+1):
                h=frame-used-2
                survival=difference(law[h+1],law[h])
                alive[frame-1]=a.add(alive[frame-1],prod(start,survival))
    active=a.add(*alive)
    ordinary=costs[len(stats)-1]
    sent=a.add(ordinary,charge,twice,opened,active)
    bill=dict(active=active,opening=opened,wait=opened,pilot=ordinary,verify=charge,extra=twice,sent=sent)
    return bill,alive[:n]


def compare(first,backup,mode,expected):
    x,p=first
    y,s=backup
    no=difference(a.ONE,x["opening"])
    ready=no if mode=="unopened" else difference(a.ONE,p[32])
    extra={k:prod(ready,value) for k,value in y.items()}
    total={k:a.add(value,extra[k]) for k,value in x.items()}
    both=ZERO if mode=="unopened" else prod(difference(ready,no),y["opening"])
    path=p[:32]+[a.add(u,prod(ready,v)) for u,v in zip(p[32:],s,strict=True)]
    total["active"]=a.add(*path)
    total.update(eligible=ready,both=both)
    errors=[]
    for obs,reference in ((x,expected["first"]),(extra,expected["added"]),(total,expected)):
        errors.extend(audit.fits(pair,reference[k]) for k,pair in obs.items())
    return total,path,max(errors)


def guarantee(path,lower,amplitude):
    # U[4] is the first possible actual use. It reads at most the first two
    # panels. By board i, i-3 conditionally independent transitions suffice.
    check(len(path)==64 and path[:3]==[ZERO]*3)
    def gain(rho):
        amount=sum(Q(v[0],G)*(1-rho)**(i-3) for i,v in enumerate(path,1) if i>=4)
        bias=4*amplitude*sum(rho**i for i in range(2,63))
        return (amount*lower-bias)/64
    values={}
    for p in (0,10**6,10**7,11*10**6,2*10**7,5*10**7,10**8):
        value=gain(Q(p,b.D))
        values[p]=b.outward(value,value)
    return dict(positive=b.bracket(gain),copy=values)


def repeated(rule,j,table,cap,n):
    score=0
    used=0
    use=False
    for t,(_,s,lo,hi) in enumerate(rule,1):
        score+=j
        used=t
        state=2 if score>K else 0 if score< -K else table[t*W+K+score]
        if state==0:
            break
        if state==1:
            continue
        check(state==2)
        second=lo<=j<hi
        used+=1+int(second)
        use=2*j>=s if second else j>=hi
        break
    if use:
        used+=1
    active=0 if not use else (n-used if j>=0 else min(n-used,(cap-1)//(-j)+1))
    return active,active+used


def copied(table,moves,weight,item):
    total=[0]*5
    for j in moves:
        ac,paid=repeated(item["first"],j,table,item["life"]["cap"],64)
        allowed=not ac or item["mode"]=="retired" and paid<=32
        extra,charge=repeated(item["second"],j,table,477,32) if allowed else (0,0)
        events=(ac>0 or extra>0,ac>0 and extra>0,ac+extra,paid+charge,allowed)
        for i,x in enumerate(events):
            total[i]+=weight[j+R]*x
        check(ac+extra<=paid+charge<=64)
    labels=("any","both","active","sent","eligible")
    return {k:a.r.span((max(0,Q(x,T)-n*a.E),min(n,Q(x,T)+n*a.E)))
            for k,x,n in zip(labels,total,(1,1,64,64,1),strict=True)}


def disjoint(left,right):
    # Couple complete latent trials, keeping their own path marginals. For an
    # unopened prefix, the second trial is then enriched in positive outcomes.
    check(left[1]+right[1]<G)
    limit=a.add(left,right)
    conditional=a.r.span([Q(right[k],G-left[k]) for k in (0,1)])
    return dict(any=limit,second_after_miss=conditional,above_five=limit[0]>G//20)


def run(raw,body):
    data=(HERE/"selection.json").read_bytes()
    fitted=json.loads(data)
    check(all(sha256((HERE/x).read_bytes()).hexdigest()==h for x,h in fitted["files"].items()))
    check(fitted["grid"]==G and fitted["pressure"]==Q0 and fitted["pressure_scale"]==D)
    table,totals,moves,rows=audit.read(raw,body)
    tails=a.read(totals)
    first=[a.v.first_hits(table,row) for row in rows]
    cols=[a.v.v.columns(row,W,False) for row in rows[2:]]
    loss=S-min(map(sum,rows[2:]))
    info=b.read("reuse","bounds")["results"]
    reference=b.read("ambiguous","selection")["levels"][str(Q0)]["tiers"]["adaptive"]["pick"]["rule"]
    @lru_cache(None)
    def duration(cap):
        return lag.history(rows[2:],cap)
    @lru_cache(None)
    def stay(i,cap):
        return a.lengths(rows[i],cap)
    @lru_cache(None)
    def gate(row):
        result=a.full_precision(totals,tails,row,Q0)
        check(result[0]==old.branch(old.polynomial(row,totals,tails),Q0))
        return result
    @lru_cache(None)
    def risk(rule):
        return a.v.conditional(table,cols,moves,loss,[gate(x)[0] for x in rule],Q0)[0]
    @lru_cache(None)
    def stages(rule,cap,n):
        return [forecast(*first[i],stay(i,cap),[gate(x)[1][i] for x in rule],n) for i in range(4)]
    def prepare(item,index):
        off=item["h"+str(index)]
        m=item["m"+str(index)]
        rule=item["first" if index==1 else "second"]
        check(rule==[[kind,s+off,lo+off,hi+off] for kind,s,lo,hi in reference[:m]])
        return tuple(map(tuple,rule))
    def exposure(c,n):
        return a.add(a.ONE,duration(c)[n-4])
    reserve=exposure(477,32)
    bounds={}
    for key,z in fitted["bounds"].items():
        step=int(key)
        def limit(c):
            h=exposure(c,64)
            total=a.add(h,prod(reserve,[G*step//100]*2))
            return [max(x,y) for x,y in zip(total,reserve)]
        c=z["cap"]
        check(z["bin"]==step and z["first"]==exposure(c,64) and z["second"]==reserve)
        for name,cap in (("sufficient",c),("neighbor",c+1),("unchanged",477)):
            audit.fits(z[name],limit(cap))
        check(limit(c)[1]<=8*G<limit(c+1)[0])
        bounds[key]=dict(cap=c,bound=limit(c),adjacent=limit(c+1),original=limit(477))
    result={}
    for key,item in fitted["picks"].items():
        mode=item["mode"]
        cap=item["life"]["cap"]
        left,right=prepare(item,1),prepare(item,2)
        check(mode in ("unopened","retired") and 1<=len(left)<=9 and 1<=len(right)<=9)
        check(len(left)+len(right)+6<=16)
        x,y=risk(left),risk(right)
        check(x==item["r1"] and y==item["r2"])
        union=a.r.span([Q(x[i]+y[i],G)-Q(x[i]*y[i],G*G) for i in (0,1)])
        check(union==item["risk"]["any"] and union[1]<=G//20)
        reset=mode=="retired"
        check(item["risk"]["both_upper"]==(prod(x,y)[1] if reset else 0))
        check(item["risk"]["count_upper"]==(x[1]+y[1] if reset else union[1]))
        bin_id=-((-100*y[1])//G) if reset else 0
        check(fitted["bounds"][str(bin_id)]==item["life"])
        early=stages(left,cap,64)
        late=stages(right,477,32)
        laws={}
        confidence={}
        counter={}
        err=0
        for i,name in enumerate(audit.NAMES):
            bills,path,gap=compare(early[i],late[i],mode,item["laws"][name])
            err=max(err,gap)
            laws[name]=bills
            if i<=1:
                row=info[name]
                confidence[name]=guarantee(path,Q(row["lower"]),Q(row["amplitude"]))
            else:
                counter[name]=copied(table,moves,totals[i],item)
        change={}
        for bad in audit.NAMES[2:]:
            for j,good in enumerate(audit.NAMES[:2]):
                point=bad+"_to_"+good
                change[point]=prod(laws[bad]["eligible"],late[j][0]["active"])
                audit.fits(change[point],item["additional"][point])
        lowest=[min(v[i] for v in change.values()) for i in (0,1)]
        audit.fits(lowest,item["minimum"])
        check(laws["one"]["active"][0]>=60*G)
        objective=difference(laws["hidden"]["active"],laws["independent"]["sent"])
        audit.fits(objective,item["resource"])
        result[key]=dict(union=union,joint_marginals=disjoint(x,y),laws=laws,resource=objective,
                         minimum=lowest,gain=confidence,whole_period_copy=counter,max_grid_difference=err)
        print(key,union,lowest,err,file=sys.stderr,flush=True)
    return dict(selection=sha256(data).hexdigest(),grid=G,copy_scale=b.D,bounds=bounds,results=result)


if __name__=="__main__":
    print(json.dumps(run(*(Path(x).read_bytes() for x in sys.argv[1:3])),indent=2,sort_keys=True))

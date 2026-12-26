"""Predictable execution delays and exact worst switch duration on a single active segment."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from ..student_teacher_reuse import stress as prev

b,a,margin,check=prev.b,prev.a,prev.margin,prev.check
f,t=margin.f,margin.t
G,K,Q0,D=prev.G,prev.K,11*10**7,prev.D
N,M=64,16
NAMES=("hidden","one","independent","sizes")
LEVELS=(0,10**6,10**7,11*10**6,2*10**7,5*10**7,10**8,2*10**8,3*10**8,b.D)
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","model.py","test_model.py","../student_teacher_ambiguous/selection.json",
       "../student_teacher_ambiguous/audit.json","../student_teacher_ambiguous/independent.py",
       "../student_teacher_reuse/bounds.py","../student_teacher_reuse/bounds.json",
       "../student_teacher_reuse/stress.py","../student_teacher_recheck/lifetime.cc")


def identity():
    return {entry:sha256((HERE/entry).read_bytes()).hexdigest() for entry in FILES}


def timeouts(lag):
    check(0<=lag<=6)
    return 15 if not lag else 14-lag


def horizon(lag):
    return 62-2*lag


def exposure(test,lag,cap):
    lo,hi=test(cap,horizon(lag))
    return lo+lag,hi+lag


def choose(test,lag,maximum):
    def bound(c):
        return exposure(test,lag,c)
    start=bound(maximum)
    if start[1]<=8:
        return maximum,start,None
    low,high=0,maximum
    while high-low>1:
        middle=(low+high)//2
        if bound(middle)[1]<=8:
            low=middle
        else:
            high=middle
    if not low:
        return None,None,bound(1)
    return low,bound(low),bound(high)


def init_inputs(raw,packet):
    selected=b.read("ambiguous","selection")
    check(selected["main"]==Q0)
    entry=selected["levels"][str(Q0)]
    check(entry["cap"]==548)
    choice=entry["tiers"]["adaptive"]["pick"]
    check(choice["feasible"] and choice["rule"][0][0]==a.WINDOW)
    audit=b.read("ambiguous","audit")
    check(audit["selection"]==t.metadata((prev.audit.HERE/"selection.json").read_bytes())["digest"])
    table,totals,moves,rows=prev.audit.read(raw,packet)
    check(max(moves)==2*K and all({i-2*K for i,x in enumerate(row) if x}==moves for row in totals))
    check(table[K]==1)
    packed=dict(rows=[margin.a.k.pack(row) for row in rows[2:]],error=max(a.S-sum(row) for row in rows[2:]))
    signals=a.read(totals)
    estimates=[a.full_precision(totals,signals,gate,Q0) for gate in choice["rule"]]
    first=[a.v.first_hits(table,row) for row in rows]
    evidence=b.read("duo","audit")
    constants=b.read("tilt","constants")
    check(constants["rest"]==458)
    stats={tag:(Q(evidence[tag]["base_lower"]),b.amplitude(tag,constants["rest"])) for tag in b.KINDS}
    return dict(choice=choice,initial=entry["cap"],policy=table,moves=moves,rows=rows,
                scenario=packed,gates=estimates,arrival=first,stats=stats)


def admission(data,index,lag):
    n=timeouts(lag)
    accepted,fees=data["arrival"][index]
    waiting=[[0,0] for _ in range(M+1)]
    costs=dict(pilot=fees[n-1],verify=[0,0],second=[0,0])
    for j in range(n):
        tick=j+1
        row=data["choice"]["rule"][j]
        mode=row[0]
        check(mode in (a.WINDOW,a.ONCE) and tick+1+(mode==a.WINDOW)+lag<=M)
        early,mid,late=data["gates"][j][1][index]
        current=accepted[j]
        waiting[tick+1]=f.add(waiting[tick+1],f.product(current,early))
        if mode==a.WINDOW:
            waiting[tick+2]=f.add(waiting[tick+2],f.product(current,late))
        costs["verify"]=f.add(costs["verify"],current)
        costs["second"]=f.add(costs["second"],f.product(current,mid))
    check(all(w==[0,0] for w in waiting[M+1-lag:]))
    start=[sum(rate[j] for rate in waiting) for j in (0,1)]
    return dict(**costs,opening=start,times=waiting)


def total(start,survival,lag):
    # Entries are virtual action times. An opening after p paid boards first turns
    # on at p+1. Its actual execution is p+1+lag, still conditioned on p or more paid boards.
    path=[]
    for j in range(1,N-lag+1):
        top=[0,0]
        for p in range(2,min(j,M+1)):
            top=f.add(top,f.product(start["times"][p],survival[j-p-1]))
        path.append(top)
    active=[sum(x[side] for x in path) for side in (0,1)]
    wait=[lag*y for y in start["opening"]]
    charge=[sum(start[key][side] for key in ("pilot","verify","second"))+wait[side]+active[side]
            for side in (0,1)]
    return dict(active=active,wait=wait,sent=charge,path=path,
                **{key:value for key,value in start.items() if key!="times"})


def dependence(path,lag,lower,bound,rho):
    check(0<=rho<=1 and len(path)==N-lag and path[0]==path[1]==[0,0])
    active=Q(0)
    chance=1-rho
    for item in reversed(path[2:]):
        active=active*chance+Q(item[0],G)
    active*=chance  # t=3 is based on the first two reports. The first report is always fresh.
    weight=rho**(lag+1)*(1-rho**(62-lag))/(1-rho) if rho<1 else Q(62-lag)
    return (active*lower-2*bound*weight)/N


def sensitivity(bill,lag,stats):
    lower,amplitude=stats
    low,high=(Q(x,G) for x in bill["active"])
    get=lambda q:dependence(bill["path"],lag,lower,amplitude,q)
    check(get(Q(0))==lower*low/N)
    return dict(last=b.bracket(get),copy={q:b.outward(get(Q(q,b.D)),get(Q(q,b.D))) for q in LEVELS},
                drift={q:b.outward(*[b.conditional(Q(q,b.D),low,high,lower,amplitude)]*2) for q in LEVELS})


def run(raw,packet):
    stamp=t.start()
    files=identity()
    data=init_inputs(raw,packet)
    clock=dict(prepare=t.elapsed(stamp),levels={})
    levels={}
    memo={}
    with margin.a.compiled() as (fn,meta),f.a.compiled() as (future,cost):
        def life(cap,n):
            key=cap,n
            if key not in memo:
                memo[key]=f.a.lifetime(future,data["scenario"],Q0,cap,n)
            return memo[key]
        tails={}
        def survival(width,index):
            key=width,index
            if key not in tails:
                row=data["rows"][index]
                points=f.f.l.backward(row,width,62)
                tails[key]=list(map(f.span,f.f.l.survival(points,a.E)))
            return tails[key]
        for lag in range(7):
            mark=t.start()
            width,usage,adjacent=choose(life,lag,data["initial"])
            if adjacent:
                check(adjacent[0]>8)
            cutoff=timeouts(lag)
            risk,_=margin.a.solve(fn,data["policy"],data["scenario"],data["moves"],
                                  [pair[0] for pair in data["gates"][:cutoff]],Q0)
            original=exposure(life,lag,data["initial"])
            check(risk["interval"][1]*20<=G)
            record=dict(steps=lag,timeout=cutoff,effective=horizon(lag),cap=width,risk=risk,
                        lifetime=f.span(usage) if usage else None,
                        next_lifetime=f.span(adjacent) if adjacent else None,
                        unchanged_lifetime=f.span(original))
            if width is not None:
                start={name:admission(data,i,lag) for i,name in enumerate(NAMES)}
                for key,wait,limit in (("delay",lag,width),("immediate",0,width),("short",0,data["initial"])):
                    laws={name:total(start[name],survival(limit,i),wait) for i,name in enumerate(NAMES)}
                    scenarios={name:sensitivity(laws[name],wait,data["stats"][name]) for name in b.KINDS}
                    record[key]=dict(laws=laws,resource=f.resource(laws),guarantees=scenarios)
                final=record["delay"]
                record["eligible"]=final["laws"]["one"]["active"][0]>=60*G
                if lag==0:
                    old=data["choice"]["resource"]
                    check(final["resource"][0]<=old[1] and final["resource"][1]>=old[0])
                print(lag,width,record["eligible"],final["resource"],
                      [info["last"]["positive"] for info in final["guarantees"].values()],
                      file=sys.stderr,flush=True)
            else:
                record["eligible"]=False
            levels[lag]=record
            clock["levels"][lag]=t.elapsed(mark)
    check(files==identity())
    clock["total"]=t.elapsed(stamp)
    return dict(files=files,grid=G,pressure=Q0,pressure_scale=D,copy_scale=b.D,
                levels=levels,compiler=meta,duration=cost),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))

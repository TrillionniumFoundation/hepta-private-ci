"""Exhaust switch times with independent wide-integer arithmetic and check activation payments."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from ..student_teacher_ambiguous import verify as audit
from ..student_teacher_reuse import bounds as b

a,G,check=audit.a,audit.G,audit.check
HERE=Path(__file__).parent
D,S,R,E=a.D,a.S,a.R,a.E
Q0=11*10**7


def raw_dot(terms):
    return int.from_bytes(b"".join(x.to_bytes(30,"big") for x in terms),"big")


def history(rows,cap):
    check(all(min(r)>=0 and sum(r)<=S for r in rows))
    factors=[raw_dot(r) for r in rows]
    loss=S-min(map(sum,rows))
    values=[0]*cap
    durations=[[0,0]]
    for n in range(1,63):
        extended=raw_dot([values[0]]*R+values)
        cols=[]
        for loads in factors:
            # sum_p p * remaining <= 62*S*S and each digit is 240 bits
            product=(extended*loads).to_bytes(30*(cap+3*R),"big")
            section=product[2*R*30:(2*R+cap)*30]
            cols.append([int.from_bytes(section[i:i+30],"big")//S for i in range(0,len(section),30)])
        top=values[0]
        values=[S+((D-Q0)*max(i,j)+Q0*top)//D for i,j in zip(*cols,strict=True)]
        check(values[0]==max(values))
        durations.append(a.r.span(a.r.interval(values[0],n,loss,True)))
    return durations


def switch(lag,series):
    profiles={}
    for r in range(63):
        zero=series[max(0,62-lag-r)]
        profiles[r]=[min(lag,r)*G+z for z in zero]
    maximum=profiles[lag]
    check(all(x[0]<=maximum[1] for x in profiles.values()))
    return dict(witness=maximum,largest_upper=max(x[1] for x in profiles.values()),histories=len(profiles))


def aggregate(hits,initial,times,rule,statistics,lag):
    # A forward mass for first admission times, then the total exposure for each branch.
    total=early=second=paid=[0,0]
    for j,(step,flow) in enumerate(zip(rule,statistics),1):
        check(j+lag+1+int(step[0]==a.WINDOW)<=16)
        first,delayed,both=flow
        measure=hits[j-1]
        early=a.add(early,measure)
        second=a.add(second,a.r.combined(measure,delayed))
        for u,z in enumerate((first,both),1):
            weight=a.r.combined(measure,z)
            paid=a.add(paid,weight)
            total=a.add(total,a.r.combined(weight,times[64-j-u-lag]))
    waiting=[v*lag for v in paid]
    sent=a.add(total,waiting,second,early,initial[len(rule)-1])
    return dict(active=total,opening=paid,pilot=initial[len(rule)-1],verify=early,second=second,wait=waiting,sent=sent)


def copy_bound(rate,profile,lag,lower,mag):
    # Independently sum the finite geometric factors, avoiding division near rho=1.
    nominal=sum(Q(pair[0],G)*(1-rate)**(j-2) for j,pair in enumerate(profile,1) if j>=3)
    error=2*mag*sum(rate**j for j in range(lag+1,63))
    return (nominal*lower-error)/64


def run(raw,packet):
    fitted=json.loads((HERE/"selection.json").read_bytes())
    check(fitted["grid"]==G and fitted["pressure"]==Q0)
    check(all(sha256((HERE/name).read_bytes()).hexdigest()==h for name,h in fitted["files"].items()))
    table,totals,moves,rows=audit.read(raw,packet)
    prior=b.read("ambiguous","selection")["levels"][str(Q0)]
    rule=prior["tiers"]["adaptive"]["pick"]["rule"]
    tail=a.read(totals)
    estimates=[a.full_precision(totals,tail,gate,Q0) for gate in rule]
    first=[a.v.first_hits(table,row) for row in rows]
    cols=[a.v.v.columns(row,a.W,False) for row in rows[2:]]
    loss=S-min(map(sum,rows[2:]))
    series={}
    counters={}
    def life(n):
        if n not in series:
            series[n]=history(rows[2:],n)
        return series[n]
    outcomes={}
    evidence=b.read("reuse","bounds")["results"]
    for name,record in fitted["levels"].items():
        k=int(name)
        width=record["cap"]
        base=switch(k,life(prior["cap"]))
        check(base["witness"]==record["unchanged_lifetime"])
        adjacent=switch(k,life((width or 0)+1)) if width!=prior["cap"] else None
        if adjacent:
            check(adjacent["witness"]==record["next_lifetime"] and adjacent["witness"][0]>8*G)
        if not width:
            check(not record["eligible"])
            outcomes[k]=dict(adjacent=adjacent)
            continue
        value=switch(k,life(width))
        check(value["witness"]==record["lifetime"] and value["largest_upper"]<=8*G)
        j=14-k if k else 15
        risk,_=a.v.conditional(table,cols,moves,loss,[x[0] for x in estimates[:j]],Q0)
        check(risk==record["risk"]["interval"] and risk[1]<=G//20)
        bills={}
        limits={}
        for i,group in enumerate(audit.NAMES):
            key=width,i
            if key not in counters:
                counters[key]=a.lengths(rows[i],width)
            actual=aggregate(*first[i],counters[key],rule[:j],[z[1][i] for z in estimates[:j]],k)
            published=record["delay"]["laws"][group]
            for field,pair in actual.items():
                audit.fits(pair,published[field])
            bills[group]=actual
            if group not in b.KINDS:
                continue
            report=record["delay"]["guarantees"][group]
            x=evidence[group]
            check(len(published["path"])==64-k)
            check([sum(row[t] for row in published["path"]) for t in range(2)]==published["active"])
            def test(v):
                return copy_bound(Q(v,b.D),published["path"],k,Q(x["lower"]),Q(x["amplitude"]))
            for level,pair in report["copy"].items():
                measure=test(int(level))
                check(pair==b.outward(measure,measure))
            cap=report["last"]
            check(cap["positive"]+1==cap["nonpositive"])
            check(test(cap["positive"])>0>=test(cap["nonpositive"]))
            limits[group]=cap["positive"]
        check(record["eligible"]==(bills["one"]["active"][0]>=60*G))
        outcomes[k]=dict(original=base,selected=value,adjacent=adjacent,controls=limits,
                         risk=risk,bills=bills,eligible=record["eligible"])
        print(k,width,value["witness"],record["eligible"],file=sys.stderr,flush=True)
    return dict(grid=G,selection=sha256((HERE/"selection.json").read_bytes()).hexdigest(),results=outcomes)


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).read_bytes() for v in sys.argv[1:3])),sort_keys=True,indent=2))

"""Apply the exact same deployment and power accounting to three fixed, bounded scores."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import audit
from ..student_teacher_survey import gate as g
from ..student_teacher_survey import check as independent

HERE,read,check,t=audit.HERE,audit.read,audit.check,g.t
WIDTH={"positive":24,"calibrated":304,"joint":166}
FILES=("PLAN.md","fit.json","audit.json","audit.py","price.py","test_price.py",
       "../student_teacher_survey/gate.py","../student_teacher_survey/check.py",
       "../student_teacher_survey/gate.json","../student_teacher_survey/verified.json",
       "../student_teacher_slope/selection.json","../student_teacher_pilot/price.json")


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def settings(n,k,shift,cuts,data):
    body=g.HEADER.pack(8,shift,n,k,cuts[75],cuts[90])+data
    check(len(body)==WIDTH["joint"])
    return body


def summary(rows):
    count=possible=admit=reject=guarantee=0
    for entry in rows.values():
        for period in entry["application"].values():
            for option in period.values():
                possible+=int(min(option["cuts"])!=g.OFF)
                for a,b,c,d,net in option["power"]:
                    count+=1
                    admit+=int(a>0)
                    reject+=int(b<g.R)
                    guarantee+=int(net>0)
                    check(0<=c<=d<=g.R and c<=a<=b and d<=b)
    return dict(positive=guarantee,permitted=possible,nonzero=admit,not_certain=reject,points=count)


def condition(spec,size,policy,tree,packet):
    moments=g.compact(spec)
    st=independent.groups(spec)
    check(len(st)==len(moments) and all(tuple(x)==y for x,y in zip(st,moments,strict=True)))
    limits=spec["limits"]
    prices=g.preflight(policy)
    payoff=[policy["results"]["main"]["winning"][v] for v in g.FROZEN.values()]
    means={p:g.mix(moments,Q(p,100)) for p in g.POP}
    regimes={}
    digest=sha256()
    verified=0
    for n in g.N:
        wire,clock,fee=g.bill(n,size,tree)
        check(fee==(Q(size)+Q(n*290,48))/100000+n*(tree*2+Q(64,10**6))/10)
        runs={}
        for k in g.K:
            sub={}
            for shift in g.DROP:
                rules=g.cuts(n,k,shift,moments,limits,prices,fee)
                if packet:
                    digest.update(settings(n,k,shift,rules,packet))
                net=[g.floor(prices[x]-fee/(64*k)) if rules[x]!=g.OFF else None for x in g.FROZEN]
                bands=g.envelope(rules,n,k,shift,policy,limits,fee,means)
                check(all(row[1]<=g.R//1024+1 for p,row in zip(g.POP,bands,strict=True) if p<=75+shift))
                check(all(row[3]<=g.R//1024+1 for p,row in zip(g.POP,bands,strict=True) if p<=90+shift))
                output=dict(cuts=list(rules.values()),net=net,power=bands)
                verified+=independent.audit_case(n,k,shift,output,limits,st,fee,net,list(prices.values()),payoff)
                sub[shift]=output
            runs[k]=sub
        regimes[n]=dict(wire=str(wire),cpu=str(clock),fee=str(fee),application=runs)
    results=summary(regimes)
    check(results["positive"]==verified and results["points"]==875)
    return dict(priced=size,grid=regimes,receipt=digest.hexdigest() if packet else None,summary=results)


def compare(data,size,old):
    for n,row in data["grid"].items():
        ref=old["prices"][str(n)]
        check(size==old["bytes"] and ref["wire"]==row["wire"] and ref["fee"]==row["fee"])
        for k,block in row["application"].items():
            for drop,obs in block.items():
                check(obs==ref["application"][str(k)][str(drop)])


def run():
    start=t.start()
    files=identity()
    proof=read("audit")
    check(proof["source"]==files["fit.json"])
    packet=bytes.fromhex(read("fit")["packet"])
    check(len(packet)==142)
    prior=read("../student_teacher_survey/verified")
    book=read("../student_teacher_survey/gate")
    check(book["files"]==g.identity())
    policy=read("../student_teacher_slope/selection")
    tree=Q(read("../student_teacher_pilot/price")["tree"])
    records={}
    references={}
    for name,actual in WIDTH.items():
        states=proof["bounds"] if name=="joint" else prior[name]
        data=packet if name=="joint" else None
        prices={"actual":actual,"matched":304,"installed":0}
        references[name]=prices
        results={}
        for size in sorted(set(prices.values())):
            result=condition(states,size,policy,tree,data)
            if size==actual and name!="joint":
                compare(result,size,book["records"][name])
            results[size]=result
        records[name]=results
    check(files==identity())
    return dict(files=files,charges=references,results=records,grid=g.R,scenarios=g.POP,
                columns=book["columns"],version=8),dict(total=t.elapsed(start))


if __name__=="__main__":
    data,clock=run()
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(data,separators=(",",":"),sort_keys=True))

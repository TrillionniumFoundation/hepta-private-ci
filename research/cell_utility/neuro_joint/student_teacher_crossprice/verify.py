"""Standalone verifier. Read published counts and receipts. Use integer cross-products only."""
import json
import sys
from pathlib import Path
from fractions import Fraction
from itertools import product
from math import lcm
from hashlib import sha256
from time import process_time_ns,perf_counter_ns
from collections import Counter

D=Path(__file__).parent
C=D.parent/"student_teacher_crossdemand"
P=D.parent/"student_teacher_crossstream"
DOMAINS=("service_issue","mobile_data_issue","mms_issue")
ORDERS=("forward","reverse")
PRACTICES=tuple(product(("full","matched","demand"),("H","R"),("pure","price")))


def need(condition):
    if not condition:
        raise ValueError("failed exact inequality")


def read(folder,name):
    return json.loads((folder/(name+".json")).read_bytes())


def scale(values):
    terms=list(map(Fraction,values))
    den=lcm(*(x.denominator for x in terms))
    return [x.numerator*(den//x.denominator) for x in terms],den


def bank():
    known=read(P,"actions")
    online=read(C,"actions")
    reports={"full":read(P,"results"),"matched":read(C,"matched"),"demand":read(C,"demand")}
    out={}
    for mode,part,o,d in product(("lookup","service_lookup"),("disjoint","prior"),ORDERS,DOMAINS):
        ref=mode+"/"+o+"/"+d
        scene=mode+"/"+o+"/"+part
        options={"silent":[0]*5}
        for (arm,letter,gate),mask in product(PRACTICES,range(1,8)):
            j=(14 if letter=="R" else 0)+2*(mask-1)+int(gate=="price")
            name=f"{arm}/{letter}/{mask}/{gate}"
            report=reports[arm]
            need(report["models"][j]==name.split("/",1)[1])
            cell=report.get("results",report.get("groups"))[scene]["cells"]
            gross=0
            for t in ("o4","gpt","claude"):
                x=cell[t+"/"+d]["metrics"][j]
                gross+=4*x[4]+4*x[5]-x[6]
            src=known if arm=="full" else online
            blob=src["results"][ref]["students"][part+"/"+letter+"/"+str(mask)]
            if arm=="full":
                options[name]=[gross,blob["read"],blob["body"],0,0]
            else:
                options[name]=[gross,blob["labels"],blob["requests"]+blob[arm],blob["bytes"],blob["scan"]]
        out[mode,part,o,d]=options
    return out


def vector(fees,mode,part,order,intent,candidate):
    if intent!="all":
        return fees[mode,part,order,intent][candidate]
    return list(map(sum,zip(*(fees[mode,part,order,d][candidate] for d in DOMAINS))))


def confirm(answers,menu,points,fees,mode,part):
    rows=0
    count=Counter()
    for arm,letter,gate in PRACTICES:
        tag=f"{arm}/{letter}/7/{gate}"
        evidence=answers[tag]
        val,den=scale([evidence["margin"]]+evidence["price"])
        need(len(val)==5 and min(val[1:])>=0)
        terms=evidence["dual"]
        w,m=scale(terms.values())
        need(1<=len(w)<=5 and m==sum(w) and min(w)>0)
        weights=dict(zip(terms,w))
        total=[0]*5
        touched=set()
        others=["silent"]
        for (a,b,c),k in product(PRACTICES,range(1,7)):
            if menu=="open" or (a,b,c)==(arm,letter,gate):
                others.append(f"{a}/{b}/{k}/{c}")
        for o,d in points:
            base=vector(fees,mode,part,o,d,tag)
            for alternative in others:
                signal=o+"/"+d+"/"+alternative
                record=vector(fees,mode,part,o,d,alternative)
                diff=[x-y for x,y in zip(base,record)]
                gain=diff[0]*den-sum(c*p for c,p in zip(diff[1:],val[1:]))
                need(gain>=val[0])
                rows+=1
                if signal in weights:
                    need(gain==val[0])
                    touched.add(signal)
                    total=[x+weights[signal]*y for x,y in zip(total,diff)]
        need(touched==set(weights) and min(total[1:])>=0)
        need(total[0]*den==m*val[0])
        count[len(terms)]+=1
    need(len(answers)==len(PRACTICES))
    return rows,count


def run():
    cert=read(D,"certificate")
    for name,stamp in cert["inputs"].items():
        need(sha256((D.parent/name).read_bytes()).hexdigest()==stamp)
    fees=bank()
    checked=0
    weights=Counter()
    answer={}
    for mode,part,order,scope,menu in product(
        ("service_lookup","lookup"),("prior","disjoint"),(*ORDERS,"both"),(*DOMAINS,"all","each"),
        ("same","open")):
        if scope=="each" and order!="both":
            continue
        key="/".join((mode,part,order,scope,menu))
        entries=cert["groups"][key]
        points=list(product(ORDERS if order=="both" else [order],DOMAINS if scope=="each" else [scope]))
        n,dist=confirm(entries,menu,points,fees,mode,part)
        checked+=n
        weights.update(dist)
        peak=max(Fraction(a["margin"]) for a in entries.values())
        answer[key]=dict(maximum=str(peak),best=sorted(name for name,a in entries.items()
                       if Fraction(a["margin"])==peak),strict=sum(Fraction(a["margin"])>0 for a in entries.values()))
    need(set(answer)==set(cert["groups"]) and checked==cert["constraints"]==84480)
    return dict(groups=answer,inequalities=checked,dual_sizes=weights,
                hashes={n:sha256((D/n).read_bytes()).hexdigest() for n in ("certificate.json","verify.py")})


if __name__=="__main__":
    need(len(sys.argv)==2)
    start=process_time_ns(),perf_counter_ns()
    data=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(dict(ns=[process_time_ns()-start[0],perf_counter_ns()-start[1]])),file=f)
    print(json.dumps(data,sort_keys=True,indent=2))

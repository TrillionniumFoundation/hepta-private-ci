"""Reconstruct opponent price regions and check ray obstructions by endpoint cones."""
from fractions import Fraction as F
from itertools import product
from time import process_time_ns,perf_counter_ns
from collections import Counter
from pathlib import Path
from hashlib import sha256
import sys
import resource
import json
from .validate_prices import valid,HERE,load,SIZES,N


def menus():
    packet=(HERE/"actions.json").read_bytes()
    results=json.loads((HERE/"scores.json").read_bytes())
    valid(sha256(packet).hexdigest()==results["source"])
    for topic in ("service_issue","mms_issue","mobile_data_issue"):
        rows=load(topic,json.loads(packet),results).tolist()
        for budget,condition,mode in product(("upto","exact"),("safe","free"),("all","primary")):
            left=[]
            right=[N]
            for j,q in enumerate(SIZES):
                if budget=="exact" and sum(q)<12:
                    continue
                for code in range(12):
                    i=12*j+code
                    if condition=="safe" and (rows[0][i][1] or rows[1][i][1]):
                        continue
                    if 0 in q:
                        right.append(i)
                    elif mode=="all" or code==11:
                        left.append(i)
            yield "/".join((topic,budget,condition,mode)),rows,left,right


def zero_test(rows,options,opposition,witness):
    cap=F(witness["value"])
    chance=F(witness["forward"])
    valid(0<=chance<=1)
    plan=witness["strategy"]
    valid(0<len(plan)<=2 and sum(F(w) for _,w in plan)==1)
    valid(all(i in options and F(w)>0 for i,w in plan))
    values=[]
    for table in rows:
        baseline=max(table[i][0] for i in opposition)
        values.append([r[0]-baseline for r in table])
    valid(min(sum(F(w)*v[i] for i,w in plan) for v in values)==cap)
    valid(max(chance*values[0][i]+(1-chance)*values[1][i] for i in options)==cap)
    return cap


def switches(lines,indices):
    rivals=set(lines[i] for i in indices)
    here=F(0)
    while True:
        yield here
        top,fee=max(rivals,key=lambda t:(t[0]*here.denominator-t[1]*here.numerator,-t[1]))
        if fee==0:
            return
        here2=min(F(top-score,fee-pay) for score,pay in rivals if pay<fee)
        valid(here2>here)
        here=here2


def cone(x,y):
    # Nonpositivity of A(1-t)^2 + B t(1-t) + C t^2 on [0,1].
    a0,b0,c0,d0=x
    a1,b1,c1,d1=y
    a=a0*d0-b0*c0
    c=a1*d1-b1*c1
    b=a0*d1+a1*d0-b0*c1-b1*c0
    valid(a<=0 and c<=0 and (b<=0 or b*b<=4*a*c))


def test_ray(rows,choices,rivals,axis,receipt,total):
    sides=[[(z[0],z[axis+2] if axis<6 else z[3]+z[4]) for z in table] for table in rows]
    if receipt["solution"] is not None:
        rate,i,j,chance,reported=receipt["solution"]
        price=F(rate)
        p=F(chance)
        valid(price>=0 and 0<p<1 and i in choices and j in choices)
        for table in sides:
            def cash(k):
                return table[k][0]-price*table[k][1]
            valid(cash(i)*p+cash(j)*(1-p)-max(map(cash,rivals))==F(reported)>0)
        total["positive_price"]+=1
        return
    knots=sorted(set(switches(sides[0],rivals))|set(switches(sides[1],rivals)))
    valid(len(knots)==receipt["pieces"])
    knots.append(knots[-1]+1)
    # Past the last switch all opponent maxima are constant. Costs are nonnegative.
    pairs=0
    for start,end in zip(knots,knots[1:]):
        def level(d,k,t):
            v,c=sides[d][k]
            return t.denominator*v-t.numerator*c
        best=[[max(level(d,j,t) for j in rivals) for t in (start,end)] for d in (0,1)]
        improve=[[],[]]
        for i in choices:
            line=[(level(d,i,start)-best[d][0],level(d,i,end)-best[d][1]) for d in (0,1)]
            spans=[]
            for y,z in line:
                if max(y,z)<=0:
                    spans.append(None)
                else:
                    lo=F(0) if y>=0 else F(-y,z-y)
                    hi=F(1) if z>=0 else F(y,y-z)
                    spans.append((lo,hi))
            if spans[0] and spans[1]:
                valid(max(x[0] for x in spans)>=min(x[1] for x in spans))
            for d,s in enumerate(spans):
                if s:
                    improve[d].append((*s,line))
        for a,b,left in improve[0]:
            for c,d,right in improve[1]:
                low=max(a,c)
                high=min(b,d)
                if low>=high:
                    continue
                # Positive rescaling at each endpoint just reparametrizes the segment.
                def combination(t):
                    return [x*(1-t)+y*t for x,y in left+right]
                cone(combination(low),combination(high))
                pairs+=1
    valid(pairs==receipt["pairs"])
    total["blocked"]+=1
    total["pairs"]+=pairs


def check_all(out):
    wall,cpu=perf_counter_ns(),process_time_ns()
    packet=(HERE/"mix.json").read_bytes()
    report=json.loads(packet)
    tally=Counter()
    for key,rows,candidates,rivals in menus():
        record=report.pop(key)
        if not candidates:
            valid(record is None)
            tally["empty"]+=1
            continue
        cap=zero_test(rows,candidates,rivals,record["free"])
        tally["zero_certificates"]+=1
        if cap>0:
            valid(record["axes"] is None)
            tally["zero_strict"]+=1
        else:
            valid(len(record["axes"])==7)
            for j,case in enumerate(record["axes"]):
                test_ray(rows,candidates,rivals,j,case,tally)
    valid(not report)
    result=dict(sha256=sha256(packet).hexdigest(),counts=dict(tally),
                wall_ns=perf_counter_ns()-wall,cpu_ns=process_time_ns()-cpu,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(result)
    with (out/"mix_verified.json").open("x") as f:
        print(json.dumps(result,sort_keys=True),file=f)


if __name__=="__main__":
    check_all(Path(sys.argv[2]))

"""Recover ambiguity decisions and incremental costs from the full public simulation laws."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from . import independent as a
from ..student_teacher_margin import verify as monitor

HERE=Path(__file__).parent
r,v,G,W,check=a.r,a.v,a.G,a.W,a.check
NAMES=("hidden","one","independent","sizes")


def fits(x,y):
    check(x[0]<=y[1] and y[0]<=x[1])
    return max(abs(x[i]-y[i]) for i in (0,1))


def read(record,path):
    dual=json.loads((HERE/"../student_teacher_duo/selection.json").read_bytes())
    check(sha256(path).hexdigest()==dual["packet"]["digest"])
    moves=list(struct.unpack_from("<"+"h"*v.v.KEYS,path))
    table=path[2*v.v.KEYS:]
    check(min(moves)>=-a.R and max(moves)==a.R and table[a.K]==1)
    totals=r.masses(record,moves)
    rows=[[x*a.S//a.T for x in row] for row in totals]
    check(v.v.read_laws(record,moves)==rows[2:])
    return table,totals,set(moves),rows


def payments(case,q,totals,tails,arrivals,lifetimes,cache):
    rule=case["rule"]
    check(1<=len(rule)<=16)
    stats=[]
    rates=[]
    for t,each in enumerate(rule,1):
        action=tuple(each)
        mode=action[0]
        check(t+int(mode>=a.ONCE)+int(mode>=a.TWICE)<=16)
        if action not in cache:
            cache[action]=a.full_precision(totals,tails,action,q)
        risk,flow=cache[action]
        stats.append(flow)
        rates.append(risk)
    largest=0
    bills={}
    for i,name in enumerate(NAMES):
        data=a.payment(*arrivals[i],lifetimes[i],rule,[entry[i] for entry in stats])
        for key,pair in data.items():
            largest=max(largest,fits(pair,case["laws"][name][key]))
        bills[name]=data
    h,i=bills["hidden"]["active"],bills["independent"]["sent"]
    resource=[h[0]-i[1],h[1]-i[0]]
    largest=max(largest,fits(resource,case["resource"]))
    return dict(bills=bills,resource=resource,gates=rates,max_grid_difference=largest)


def run(record,path):
    model=json.loads((HERE/"selection.json").read_bytes())
    check(all(sha256((HERE/z).read_bytes()).hexdigest()==h for z,h in model["files"].items()))
    check(model["main"]==11*10**7 and model["grid"]==G and model["denominator"]==a.D)
    table,totals,possible,rows=read(record,path)
    tails=a.read(totals)
    first=[v.first_hits(table,row) for row in rows]
    loss=a.S-min(map(sum,rows[2:]))
    data={}
    for name,level in model["levels"].items():
        q=int(name)
        cache={}
        lifespan=[a.lengths(row,level["cap"]) for row in rows]
        choices={tag:z["pick"] for tag,z in level["tiers"].items()}
        choices.update(level["ablation"])
        choices["previous"]=level["previous"]
        data[name]={tag:payments(item,q,totals,tails,first,lifespan,cache) for tag,item in choices.items()}
        print(name,len(cache),"actions",file=sys.stderr,flush=True)
    cols=[v.v.columns(row,W,False) for row in rows[2:]]
    for name,level in model["levels"].items():
        q=int(name)
        current=data[name]["adaptive"]
        bound,_=v.conditional(table,cols,possible,loss,current["gates"],q)
        direct=level["tiers"]["adaptive"]["pick"]["adversary"]["interval"]
        fits(bound,direct)
        check(bound[1]<=G//20 and current["bills"]["one"]["active"][0]>=60*G)
        current["conditional"]=bound
        print(name,bound,file=sys.stderr,flush=True)
    del cols
    q=model["main"]
    trial=model["levels"][str(q)]
    future=[v.v.columns(row,trial["cap"],True) for row in rows[2:]]
    duration=monitor.verify_life(future,loss,63,q)
    check(duration==trial["duration"] and duration[1]<=8*G)
    return dict(grid=G,primary_lifetime=duration,summary=data,
                selection=sha256((HERE/"selection.json").read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).read_bytes() for v in sys.argv[1:3])),indent=2,sort_keys=True))

"""Independently verify minimax span, all first and second products, and failures of timing assumptions."""
from hashlib import sha256
from fractions import Fraction as Q
from pathlib import Path
import json
import struct
import sys

from ..student_teacher_ambiguous import verify as old

HERE=Path(__file__).parent
NAMES=old.NAMES
check=old.check
U=65535
ROOT=1070


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def unpack(body):
    check(len(body)==280 and not body[267]&224)
    data=list(struct.unpack("<268B6H",body))
    values=[U*((data[j//8]>>(j%8))&1) for j in range(2141)]
    hi,lo,i,x,j,y=data[-6:]
    check(hi>lo and i<j<len(values) and values[i]==values[j]==0)
    values[i],values[j]=x,y
    return values,(hi,lo),(i,j)


def certify(record,weights):
    packet=bytes.fromhex(record["packet"])
    check(len(packet)==record["bytes"] and sha256(packet).hexdigest()==record["digest"])
    fixed,centers,pair=unpack(packet)
    partial={i:Q(z) for i,z in record["fraction"]}
    check(tuple(partial)==pair)
    u,v=map(Q,record["dual"])
    a,b=map(Q,record["centers"])
    check(1>=a>b>=0)
    reference=[Q(z,U) for z in fixed]
    for i,z in partial.items():
        reference[i]=z
    for ideal,actual in [*zip(reference,fixed,strict=True),(a,centers[0]),(b,centers[1])]:
        check(0<=ideal<=1 and -1<=2*(U*ideal-actual)<1)
    denominator=old.a.T
    check(record["mass"]==str(denominator) and record["variation"]==str(old.a.E))
    check(len(weights)==4)
    for i,row in enumerate(weights):
        check(sum(row)==denominator and min(row)>=0)
        check(sum(x*y for x,y in zip(row,reference,strict=True))==denominator*(a if i<2 else b))
    # Sum positive parts of the exact signed combination as a universal upper bound.
    upper=0
    for y,h,o,i,s in zip(reference,*weights,strict=True):
        z=(1+u)*h-u*o+(v-1)*i-v*s
        check(z==0 or z>0 and y==1 or z<0 and y==0)
        upper+=max(0,z)
    check(upper==denominator*(a-b) and Q(record["range"])*upper==denominator)
    return fixed,centers


def path(old,new,cut):
    check(old//2!=new//2 and 0<=cut<=64)
    x=old if cut>=32 else new
    y=old if cut>=33 else new
    event=old>=2 and cut==32
    check(event==(x>=2 and y<2))
    return x,y,event


def moment(row,atoms,shift,k=1):
    return Q(sum(w*(v-shift)**k for w,v in zip(row,atoms,strict=True)),sum(row))


def bounds(record,atoms,centers,weights):
    a,b=centers
    unit=(a-b)**2
    check(record["unit"]==unit and record["centers"]==list(centers))
    check(record["expectations"]==[str(moment(row,atoms,0)) for row in weights])
    levels=sorted(set(atoms))
    support=[(a-v)*(w-b) for v in levels for w in levels]
    lo,hi=min(support),max(support)
    check([lo,hi]==record["limits"])
    radius=2*old.a.E*(hi-lo)
    check(radius==Q(record["errors"]))
    delta=2*old.a.E*(max(lo**2,hi**2)-min(x*x for x in support))
    first=[moment(v,atoms,a) for v in weights]
    last=[moment(v,atoms,b) for v in weights]
    left=[moment(v,atoms,a,2) for v in weights]
    right=[moment(v,atoms,b,2) for v in weights]
    cases={}
    count=0
    for i in range(4):
        for j in range(4):
            if i//2==j//2:
                continue
            for cut in range(65):
                x,y,event=path(i,j,cut)
                name=NAMES[x]+"_"+NAMES[y]
                seen=record["paths"][name]
                mean=-first[x]*last[y]
                check(Q(seen["point"])==mean and seen["positive"]==event)
                low,high=max(mean-radius,lo),min(mean+radius,hi)
                check((Q(seen["low"]),Q(seen["high"]))==(low,high))
                upper=left[x]*right[y]+delta
                check(upper>=mean*mean)
                value=dict(event=event,lo=str(low),hi=str(high),second=str(upper))
                check(cases.setdefault(name,value)==value)
                count+=1
    check(count==520 and set(cases)==set(record["paths"]) and len(cases)==12)
    grouped={}
    for tag in (0,1):
        group=[x for x in cases.values() if x["event"]==bool(tag)]
        grouped[str(tag)]=dict(minimum=str(min(Q(z["lo"]) for z in group)),
                               maximum=str(max(Q(z["hi"]) for z in group)),
                               second=str(max(Q(z["second"]) for z in group)))
    return dict(scenarios=count,groups=grouped,unit=unit,limits=[lo,hi])


def stress(atoms,centers,weights):
    a,b=centers
    table={}
    levels=sorted(set(atoms))
    for key,w in zip(NAMES,weights,strict=True):
        denominator=sum(w)
        extremes=[sum(x for x,z in zip(w,atoms,strict=True) if z==h) for h in (min(atoms),max(atoms))]
        # The same ordered extreme pair may be repeated across all historical periods.
        repeat=Q(extremes[0]*extremes[1],denominator**2)
        common=Q(sum(x*(a-v)*(v-b) for x,v in zip(w,atoms,strict=True)),denominator)
        separate=-moment(w,atoms,a)*moment(w,atoms,b)
        gap=separate-common
        check(gap>=0 and gap==moment(w,atoms,0,2)-moment(w,atoms,0)**2)
        table[key]=dict(copied=str(common),independent=str(separate),
                        full_history_lower=str(max(Q(0),repeat-2*old.a.E)))
    return table


def run(raw,packet):
    record=read("contrast")
    check(all(sha256((HERE/k).read_bytes()).hexdigest()==v for k,v in record["files"].items()))
    _,weights,_,_=old.read(raw,packet)
    atoms,centers=certify(record,weights)
    answer={}
    for key,data,params in (("calibrated",atoms,centers),("positive",[int(i>ROOT) for i in range(2141)],(1,0))):
        answer[key]=dict(**bounds(record[key],data,params,weights),copied=stress(data,params,weights))
    return dict(source=sha256((HERE/"contrast.json").read_bytes()).hexdigest(),**answer)


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).read_bytes() for v in sys.argv[1:3])),sort_keys=True,indent=2))

"""Re-evaluate every candidate on all 520 paths, 76 vertices and both signs."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from ..student_teacher_balance import verify as v

HERE,a,check=Path(__file__).parent,v.a,v.check
BASE=Q(1025,1024)
M=v.M
N=1649


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def cases(table,values):
    # Exact integer powers with one common positive denominator.
    lo=min(values)
    hi=max(values)
    check(-4095<=lo<0<hi<=4095)
    den=1024**hi*1025**(-lo)
    coeff=[1025**(z-lo)*1024**(hi-z) for z in values]
    pad=(max(coeff)-min(coeff))*2*a.E
    result={}
    for name,(event,row) in table.items():
        upper=(Q(sum(x*y for x,y in zip(coeff,row,strict=True)),a.T*a.T)+pad)/den
        result[name]=event,-((-M*upper)//1)
    return result


def vertices(cells,side):
    good={}
    other={}
    paths=0
    for i,x in enumerate(a.NAMES):
        for j,y in enumerate(a.NAMES):
            if (i>=2)==(j>=2):
                continue
            for b in range(65):
                label=(x if b>=32 else y)+"_"+(x if b>=33 else y)
                event,upper=cells[label]
                check(event==(i>=2 and b==32))
                current=good if event else other
                check(current.setdefault(label,upper)==upper)
                paths+=1
    check(paths==520 and len(good)==4 and len(other)==8)
    out={key:x*100 for key,x in (good if side==95 else other).items()}
    for x,u in good.items():
        for y,w in other.items():
            out[x+"/"+y]=u*side+w*(100-side)
    score,idx=max((value,item) for item,value in out.items())
    check(len(out)==(36 if side==95 else 40))
    return [max(other.values()),max(good.values())],Q(score,100*M),idx


def acceptance(states,solution):
    model=solution["model"]
    values=model["score"]
    inc=cases(states,values)
    dec=cases(states,[-z for z in values])
    primary,u,x=vertices(inc,75)
    alternate,z,y=vertices(dec,95)
    check(model["upper"]==primary and model["inverse"]==alternate)
    check((u,z)==v.aggregate(primary,alternate))
    trial=v.step(N,u,z,BASE)
    check(trial==solution["threshold"])
    last=trial[0]-solution["gap"]
    beta=v.mul(v.power(z,N),v.power(BASE,last-1))
    check(beta[1]*20<=v.S<beta[0]*BASE*20)
    check(trial[-1]==(solution["gap"]<=0))
    return dict(complete=520,checked=76,moments=[str(u),str(z)],limiting=[x,y],
                conditions=[trial[0],last],tested=trial)


def money(n):
    clock=Q(read("../student_teacher_pilot/price")["tree"])
    paid=Q(n*290,48)+166
    cpu=n*(2*clock+Q(64,10**6))
    return dict(wire=str(paid),cpu=str(cpu),price=str(paid/100000+cpu/10))


def repeat(states,scores,n,level):
    results={}
    for name,(event,hist) in states.items():
        if event:
            continue
        mass=sum(x for x,v in zip(hist,scores,strict=True) if n*v>=level)
        chance=max(Q(0),Q(mass,a.T*a.T)-2*a.E)
        results[name]=(chance*v.R)//1
    return results


def run(raw,packet):
    path=(HERE/"search.json").read_bytes()
    record=json.loads(path)
    check(all(sha256((HERE/k).read_bytes()).hexdigest()==z for k,z in record["files"].items()))
    states=v.joint_laws(raw,packet)
    audits=dict(control=acceptance(states,record["control"]))
    for i,entry in enumerate(record["trials"]):
        if "solution" in entry:
            audits["proposal_"+str(i)]=acceptance(states,entry["solution"])
    model=record["chosen"]["model"]
    body=bytes.fromhex(record["packet"])
    check(body[:14]==bytes.fromhex(a.read("fit")["packet"])[:14])
    check(list(struct.unpack("<64h",body[14:]))==model["score"])
    upper=Q(record["floor"],record["unit"])
    report=v.audit(model,states,record["audit"],upper)
    hits={}
    for n,row in record["audit"]["rows"].items():
        hits[n]=repeat(states,model["score"],int(n),row[0])
    check(record["audit"]["first"]==report["first"])
    return dict(source=sha256(path).hexdigest(),proposals=audits,verified=report,
                charged={n:money(n) for n in (1649,1650,1653)},copied=hits,grid=v.R)


if __name__=="__main__":
    print(json.dumps(run(*(Path(z).read_bytes() for z in sys.argv[1:3])),indent=2,sort_keys=True))

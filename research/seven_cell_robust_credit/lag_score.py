"""Price original endpoints, always-on blending, learning and opt-in deployment."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from event_fit import Targets,ident
from lag_control import Delay,Kernels,all_costs,tracks
from lag_fit import NEW,counts,init,pins
from lag_theory import check
from offspring_core import data
from replay import HERE,read,same,digest


def delayed(api,d,e,y,v,scale):
    student=Delay(v,scale)
    path=[]
    outputs=[]
    records=[]
    for i,label in enumerate(y):
        w=student.observe(label)
        same(student.paid,min(max(i-3,0),len(y)-4),"complete feedback")
        if i<len(y)-4:
            path.append(w)
            outputs.append(api.mix(d[i],e[i],w))
            student.issue(d[i],e[i])
        state=student.checkpoint()
        records.append(ident(state))
        student=Delay.restore(json.loads(json.dumps(state)))
    same(student.wait,[],"all outcomes paid")
    same(student.paid,len(y)-4,"complete")
    return path,outputs,records


def evaluate(api,root,work,name,locked):
    source=work/(name+".json")
    same(digest(source),locked["base"],"A/B model")
    base=json.loads(source.read_bytes())
    x,y,info=data(root,name,"test")
    scale=F(base["scale"])
    b,n=info["b"],info["n"]
    gate=locked["gate"]
    v=F(gate["v"])
    pred,calls=tracks(api,x,info,base)
    d,e=pred["direct"][b:],pred["event"][b:]
    sequence,output,records=delayed(api,d,e,y[b:],v,scale)
    proof=check(d,e,y[b:],v,scale,sequence,output)
    mixed=[a+c+2 for a,c in zip(calls["direct"],calls["event"],strict=True)]
    for rule,w in (("half",F(1,2)),("static",v),("adaptive",None)):
        results=output if w is None else [api.mix(d[i],e[i],w) for i in range(n-b-4)]
        pred[rule]=[[0,0]]*b+results
        calls[rule]=mixed
    scores=all_costs(Targets(y),scale,b,n,pred,calls)
    same(scores["adaptive"]["loss"],proof["mean"],"score re-evaluation")
    scores["endpoint"]=scores[gate["endpoint"]]
    scores["gated"]=scores["adaptive" if gate["admitted"] else "endpoint"]
    return dict(rows=n-b-4,clipped=info["clipped"],scores=scores,proof=proof,
                checkpoints=ident(records),trajectory=ident(list(map(str,sequence))),
                changes=sum(1 for a,c in zip(sequence,sequence[1:]) if a!=c),
                initial=float(v),last=float(sequence[-1]),endpoint=gate["endpoint"],
                active=gate["admitted"],disclosures=len(records))


def compare(sources,rule,field):
    out={}
    for k in next(iter(sources.values()))["scores"]:
        if k==rule:
            continue
        differences=[F(s["scores"][rule][field])-F(s["scores"][k][field]) for s in sources.values()]
        value=sum(differences)/len(differences)
        wins=sum(q<0 for q in differences)
        out[k]=dict(wins=wins,ties=differences.count(0),mean=float(value),worst=float(max(differences)),
                    met=(wins>=16 and value<0))
    return out


def main(pinned,image,extension,root,work):
    init()
    same(digest(HERE/"lag_lock.json"),pinned,"A/B lock")
    lock=read("lag_lock.json")
    same(lock["code"],pins(),"programs")
    same(sorted(lock["inputs"]),sorted(NEW),"population")
    api=Kernels(image,extension)
    sources={k:evaluate(api,root,work,k,row) for k,row in lock["inputs"].items()}
    paid=compare(sources,"adaptive","bill")
    result=all(paid[k]["met"] for k in ("direct","event","endpoint","static"))
    return dict(lock=pinned,sources=sources,paid=paid,passed=result,
                uncharged=compare(sources,"adaptive","loss"),gated=compare(sources,"gated","bill"),
                calls=counts(api),positions=sum(v["rows"] for v in sources.values()))


if __name__=="__main__":
    print(json.dumps(main(sys.argv[1],*(Path(p).resolve() for p in sys.argv[2:])),sort_keys=True,indent=2))

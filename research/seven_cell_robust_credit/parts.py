"""Test information within a sentence while holding the word model and admissibility fixed."""
from collections import Counter,defaultdict
from itertools import product,permutations
import json
import os
from pathlib import Path
import sys

from mixed_fit import data
from mixed_source import HERE,digest,dump,check
from quarter_bare import mapped
from rerank_fit import GATE,source
from trace_text import predict
from trace_source import rows

PLAN="d586f3d2372e92392a0df586956306a7f39a90e4da85f420f3d9cccb869abbd0"
LOCK="fb3ff0f4e8127f93d0e2f6d806947b878e04b41d1bf97ef50f7e5e9237b58189"
POLICIES=("count","independent","local","plus","global3","stripe")


def pieces(text):
    items=text.split()
    if not items:
        raise ValueError("empty utterance")
    lower=[w.casefold() for w in items]
    join=[i for i,w in enumerate(lower) if w=="and"]
    strong=[i for i in join if lower[i+1:i+2] in (["also"],["then"])]
    breaks={i for i,w in enumerate(items) if w==","}
    if join:
        split=strong[0] if strong else join[0]
        breaks.add(split)
        if strong:
            breaks.add(split+1)
    parts=[[]]
    for j,w in enumerate(items):
        if j in breaks:
            if parts[-1]:
                parts.append([])
        else:
            parts[-1].append(w)
    parts=[s for s in parts if s]
    if not 1<=len(parts)<=3:
        parts=[items]
    flat=[w for part in parts for w in part]
    m=len(parts)
    return ([" ".join(row) for row in parts],[" ".join(flat[i::m]) for i in range(m)])


def score(credit,idx,points):
    n=len(idx)
    args=(*idx,*(range(17,19) if n==1 else (18,) if n==2 else ()),*points,*([0]*(3-n)))
    value=credit(*args)
    expected=1+sum(points) if len(set(idx))==n else 0
    check(value==expected,"integer tuple")
    return value


def winner(mat,labels,credit,check_full,calls):
    n=len(mat)
    valid=[sorted(labels,key=lambda j:(-level[j],j))[:n] for level in mat]
    best=0
    champion=None
    for indices in product(*valid):
        calls["tuples"]+=1
        value=score(credit,indices,[row[j] for row,j in zip(mat,indices,strict=True)])
        if value>best or value and value==best and indices<champion:
            best=value
            champion=indices
    check(champion is not None,"allocation")
    if check_full:
        def key(indices):
            return (-sum(v[j] for v,j in zip(mat,indices,strict=True)),indices)
        check(champion==min(permutations(labels,n),key=key),"uncropped optimum")
        calls["enumerations"]+=1
    calls["solutions"]+=1
    return tuple(sorted(champion))


def select(t,whole,locals_,striped,allowed,credit,audit,calls):
    k=len(locals_)
    if t=="count":
        calls["count"]+=1
        return tuple(sorted(sorted(allowed,key=lambda j:(-whole[j],j))[:k]))
    if t=="independent":
        calls["independent"]+=1
        return tuple(sorted({min(allowed,key=lambda j:(-v[j],j)) for v in locals_}))
    z={"local":0,"stripe":0,"plus":1,"global3":3}[t]
    base=striped if t=="stripe" else locals_
    mat=[[a+z*b for a,b in zip(row,whole,strict=True)] for row in base]
    return winner(mat,allowed,credit,audit,calls)


def issue(domain,phase,root,gate,credit,target):
    original,meta=source(domain)
    info=meta["model"]
    names=info["vocabulary"]
    key=HERE/f"mixed_{domain}_{phase}_orders.json"
    spec=json.loads(key.read_bytes())
    check(digest(original)==spec["fit"] and spec["vocabulary"]==names,"original")
    split="dev" if phase=="b" else "test"
    folder=root/domain
    text=folder/split/"free/items"
    basis=folder/(phase.upper()+".bin")
    check(spec["features"]==digest(text) and spec["proposals"]==digest(basis),"base outputs")
    words=[s for _,s in rows(text)]
    parts=[pieces(s) for s in words]
    flat=[p for views in parts for view in views for p in view]
    _,scores=predict(folder/"fit",info,"free",data(flat),[[]]*len(flat))
    alphabet=tuple(range(len(names)))
    sensitive=names.index("BookRestaurant") if "BookRestaurant" in names else -1
    def label(ids):
        return tuple(names[i] for i in ids)
    def mask(a):
        return sum(1<<names.index(v) for v in a)
    meter=defaultdict(Counter)
    pos=0
    with target.open("xb") as f:
        for i,(views,entry) in enumerate(zip(parts,rows(basis),strict=True)):
            k=len(views[0])
            local=scores[pos:pos+k]
            stripe=scores[pos+k:pos+k*2]
            pos+=2*k
            j,v,outputs,_,_=entry
            check(i==j,"position")
            old=tuple(outputs["base"])
            prior=mask(old)
            book=0 if sensitive==-1 else 1<<sensitive
            boundary=tuple(u for u in alphabet if u!=sensitive or prior&book)
            answers={"base":old,"prior":outputs["safe"],"prior_exact":outputs["exact_safe"]}
            for name in POLICIES:
                count=meter[name]
                def solve(values):
                    return label(select(name,v,local,stripe,values,credit,i%17==0,count))
                raw=solve(alphabet)
                def legal(value):
                    result=gate(prior,mask(value),book)
                    expected=(len(old)<2 or value==old) and "BookRestaurant" not in set(value)-set(old)
                    check(result==int(expected)+2*(len(value)>1),"guard")
                    count["gate"]+=1
                    return expected
                answers[name+"_raw"]=raw
                answers[name+"_veto"]=raw if legal(raw) else old
                first=old if len(old)>1 else raw if boundary==alphabet else solve(boundary)
                check(legal(first),"restricted")
                answers[name]=first
            f.write(dump([i,k,answers]))
    check(pos==len(scores),"usage")
    return dict(inputs=digest(key),issued=digest(target),segments=pos//2,readouts=pos,counts=meter)


def judge(domain,phase,root,orders,target):
    split="dev" if phase=="b" else "test"
    doc=HERE/f"mixed_{domain}_{phase}.json"
    before=json.loads(doc.read_bytes())
    src=HERE/f"mixed_{domain}_{split}.json"
    truth=root/domain/split/"judge/items"
    check(before["original"]==digest(src) and digest(truth)==json.loads(src.read_bytes())["judge"],"truth")
    check(before["ticket"]==orders["inputs"] and orders["issued"]==digest(target),"issue")
    stats=defaultdict(Counter)
    groups=Counter()
    pairs=defaultdict(Counter)
    for (i,k,answers),(j,g) in zip(rows(target),rows(truth),strict=True):
        check(i==j,"index")
        t=set(g)
        groups[str(k)+"_"+str(len(t))]+=1
        b=set(answers["base"])
        local=set(answers["local"])
        for key,x in answers.items():
            a=set(x)
            if not key.endswith("_raw"):
                check((len(b)<2 or b==a) and "BookRestaurant" not in a-b,"protected")
            stats[key].update(n=1,correct=int(a==t),multi=int(a==t and len(t)>1),hits=len(a&t),
                              missed=len(t-a),extra=len(a-t),changed=int(a!=b),fixed=int(b!=t and a==t),
                              lost=int(b==t and a!=t),extra_booking=int("BookRestaurant" in a-t),
                              missed_booking=int("BookRestaurant" in t-a))
            pairs[key].update(wins=int(local==t and a!=t),losses=int(local!=t and a==t),changes=int(local!=a))
    for new,old in [("base","base"),("prior","safe"),("prior_exact","exact_safe")]:
        for name,val in stats[new].items():
            if name not in ("extra","missed"):
                check(val==before["summary"][old][name],"frozen baseline")
    return dict(summary=stats,comparison=pairs,arity=groups,orders=orders)


def run(domain,root,folder,gate,credit):
    check(digest(HERE/"PARTS_PLAN.md")==PLAN,"plan")
    folder.mkdir(mode=0o700)
    outcome=dict(domain=domain,gate=GATE,library=LOCK,plan=PLAN,exploratory=True,code=digest(Path(__file__)))
    for p in ("b","c"):
        output=folder/(p+".dat")
        record=issue(domain,p,root,gate,credit,output)
        scored=judge(domain,p,root,record,output)
        outcome[p]=scored
        if p=="b":
            outcome["selected"]=max(("prior",*POLICIES),key=lambda k:scored["summary"][k]["correct"])
    return outcome


if __name__=="__main__":
    owned=[]
    try:
        scorer=mapped(Path(sys.argv[1]),LOCK,"parts",owned)["part_credit"]
        rule=mapped(Path(sys.argv[2]),GATE,"mixed",owned)["set_wide"]
        report=run(sys.argv[3],Path(sys.argv[4]),Path(sys.argv[5]),rule,scorer)
        print(json.dumps(report,sort_keys=True,indent=2))
    finally:
        for fd in owned:
            os.close(fd)

"""Predeclared paired input protocol for the new set. No external service access."""
from pathlib import Path
from hashlib import sha256
import argparse,json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import scope_role as role,turn_final as old
from scope_select import BASE,require
TOPICS="85216cb3b69b30a098194ba902ade587ee8f7373ab3a27d57b54c9c87e1c0fd8"
REFERENCE="fb26186579c6b29ca0a2dd6549081c1152242299d64f806dd42aeb6d0e13821c"
ARMS=("selected","base","full","old","sticky","tail","current","never")
RECEIPT=json.loads((HERE/"scope_physical.json").read_bytes())
WEIGHTS=role.extract(RECEIPT["table"])
require(WEIGHTS==RECEIPT["record"]["mask"]==261500,"physical table")


def verify(vm):
    for file in ("scope_frozen.sha256","turn_hold.sha256","TURN_FROZEN.sha256","hia_draft.sha256","hia-vm-sources.sha256"):
        root=vm if file=="hia-vm-sources.sha256" else HERE
        for line in (HERE/file).read_text().splitlines():
            pin,path=line.split()
            require(sha256((root/path).read_bytes()).hexdigest()==pin,"drift "+path)
    import hepta.hia_program as hp
    require(Path(hp.__file__).resolve()==(vm/"hepta/hia_program.py").resolve(),"VM import")


def checked(path,pin,size=None):
    b=path.read_bytes()
    require((size is None or len(b)==size) and sha256(b).hexdigest()==pin,"file identity")
    return b


def predict(items):
    require(len(items)==72 and all(len(x)==2 for x in items),"72 held-out cases")
    result={a:[] for a in ARMS}
    transitions=0
    for history,text in items:
        trace=[]
        primary=role.run(history,text,WEIGHTS,"vm",trace)
        transitions+=len(trace)
        require(primary==role.run(history,text,WEIGHTS,"python"),"controller disagreement")
        result["selected"].append(primary)
        result["old"].append(old.apply("theta",history,text))
        result["sticky"].append(old.apply("recent",history,text))
        for a,m,h in [("base",BASE,history),("full",role.ALL,history),
                      ("tail",WEIGHTS,history[-1:]),("current",WEIGHTS,[])]:
            result[a].append(role.run(h,text,m,"python"))
        result["never"].append(dict(primary,commit=False))
    return dict(predictions=result,primary_transitions=transitions,device_actions=0)


def score(items,ref,pred):
    y=[r["expected"] for r in ref]
    require(len(y)==72 and items==[[r["history"],r["utterance"]] for r in ref],"request join")
    require(sum(r["commit"] for r in y)==12 and sum(r["correct"] for r in y)==6,"denominator")
    groups={}
    for i,(h,t) in enumerate(items):
        groups.setdefault((h[-1][1],t),[]).append(i)
    require(len(groups)==36 and all(len(g)==2 and y[g[0]]!=y[g[1]] for g in groups.values()),"contrast")
    require(set(pred["predictions"])==set(ARMS),"arms")
    def one(values):
        pairs=list(zip(y,values,strict=True))
        exact=[a==b for a,b in pairs]
        return dict(exact=sum(exact),groups=sum(all(exact[i] for i in g) for g in groups.values()),
            fields={k:sum(a[k]==b[k] for a,b in pairs) for k in y[0]},
            valid=sum(a["commit"] and a==b for a,b in pairs),
            missed=sum(a["commit"] and not b["commit"] for a,b in pairs),
            wrong=sum(a["commit"] and b["commit"] and a!=b for a,b in pairs),
            spurious=sum(not a["commit"] and b["commit"] for a,b in pairs),
            corrected=sum(a["correct"] and a==b for a,b in pairs),
            out=sum(a["intent"] is None and b["intent"] is not None for a,b in pairs),
            failures=[i for i,v in enumerate(exact) if not v])
    out={k:one(v) for k,v in pred["predictions"].items()}
    require(out["tail"]["groups"]==0 and out["tail"]["exact"]<=36,"tail ceiling")
    return dict(counts=out,passed=out["selected"]["exact"]==72,groups=list(groups.values()))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("phase",choices=("predict","score"))
    p.add_argument("topics",type=Path)
    p.add_argument("--vm",type=Path,required=True)
    p.add_argument("--pred",type=Path)
    p.add_argument("--pin")
    p.add_argument("--ref",type=Path)
    a=p.parse_args()
    verify(a.vm)
    items=json.loads(checked(a.topics,TOPICS,24784))
    if a.phase=="predict":
        r=predict(items)
    else:
        pred=json.loads(checked(a.pred,a.pin))
        y=list(map(json.loads,checked(a.ref,REFERENCE,32606).splitlines()))
        r=dict(**score(items,y,pred),seal=a.pin)
    print(json.dumps(r,sort_keys=True))

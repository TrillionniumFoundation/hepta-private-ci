"""Joint 48-leaf calibration choice, cold single-task read, and sealed future outputs."""
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
import subprocess
import sys
import tempfile

from room_data import check,digest,encode
from site_data import HERE,read,write
from bikes_native import pin
from niche_native import Engine,P,parts,kt,gate,rounded
from niche_stream import State,marginal
from niche_capacity import shapes
from seoul_state import INF,Reducer,apply,deploy,nodes,key,shape,route

INPUTS = "7a9e4fb505c7897e8a74e52a7195da52e2d69a9ea5224477e23f5c66635c3f80"
SOURCES = ("seoul_alloc.py","seoul_state.py","seoul_data.py","seoul_assess.py",
           "niche_native.py","niche_stream.py","niche_capacity.py","bikes_native.py",
           "site_data.py","room_data.py","SEOUL_PROTOCOL.md","leaf_build.json",
           "niche_build.json","allocation_build.json")


def inputs():
    obj = read(HERE/"seoul_inputs.json")
    check(pin(obj)==INPUTS and len(obj["keys"])==8759 and len(obj["train"])==4320 and
          len(set(obj["keys"][:4320]))==96,"frozen inputs")
    return obj


def hosts(costs,weights=None):
    # Independent backward recursion. Given a remaining number of leaves, choose a whole suffix.
    @lru_cache(maxsize=None)
    def best(h,b):
        if h==24:
            return (0 if weights is None else F(1)),()
        options = []
        for j,group in enumerate(shapes(h)):
            left=b-len(group)
            if not 23-h<=left<=4*(23-h):
                continue
            score,path=best(h+1,left)
            if weights is None:
                value=score+sum(costs[k] for k in group)
            else:
                value=score*weights[h][j]
            options.append((value,(j,)+path))
        return min(options,key=lambda z:(z[0] if weights is None else -z[0],z[1]))
    return {i:best(0,i) for i in range(24,97)}


def frontier(costs,lib):
    r=Reducer(lib)
    active={0:(0,())}
    for h in range(24):
        future={}
        # Same length prefixes in lexicographic order, keep the first tie.
        for b,(value,path) in sorted(active.items(),key=lambda pair:pair[1][1]):
            for j in range(5):
                group=shape(h,j)
                check(group==shapes(h)[j],"shape identity")
                k=b+len(group)
                old=future.get(k,(INF,()))[0]
                best=r.add(value,sum(costs[v] for v in group),old)
                if best<old:
                    future[k]=(best,path+(j,))
        active=future
    check(active==hosts(costs),"all 73 constrained optima")
    return active,r.report()


def evidence_mass(words):
    table=[]
    for h in range(24):
        row=[]
        for j in range(5):
            weight=F(1,2 if j==0 else 8)
            for k in shape(h,j):
                weight*=marginal(*parts(words[k]))
            row.append(weight)
        table.append(row)
    return table


def restart(folder,phase,packet,features,y,offset,parent,niche,leaf):
    request=dict(state=packet,features=features,outcomes=y,offset=offset,parent=parent)
    src,dst=folder/(phase+".input"),folder/(phase+".output")
    write(src,request)
    subprocess.run([sys.executable,"-B",HERE/"seoul_state.py",src,niche,leaf,dst],
                   check=True,timeout=60)
    obj=read(dst)
    check(obj["source"]==pin(request),"readback")
    return obj


def soft(k,words,weights):
    a,b,c=route(k)
    return gate(weights[a],kt(words[a]),gate(weights[b],kt(words[b]),kt(words[c]),0),0)


def freeze(niche,leaf,lib):
    doc=inputs()
    x,t=doc["keys"],doc["train"]
    state=State(Engine(niche,leaf))
    costs=[0]*168
    for i in range(4320):
        path=route(x[i])
        f=state.forecast(path)
        if i>=2880:
            for k,v in zip(path,f[0][:3],strict=True):
                costs[k]+=(v-t[i]*P)**2
        state.settle(path,f,t[i])
    training=state.snapshot()
    words=training["words"]
    curve,checks=frontier(costs,lib)
    posterior=hosts(None,evidence_mass(words))
    plans=dict(prequential=curve[48][1],day=(1,)*24,map=posterior[48][1],hour=(0,)*24,full=(4,)*24)
    root=deploy(plans["prequential"],words)
    future=x[4320:]
    predictions={}
    controls={}
    calls={}
    for name,plan in plans.items():
        engine=Engine(niche,leaf)
        packet=deploy(plan,words)
        pred,after=apply(packet,future,None,engine)
        check(packet==after,"no update")
        calls[name]=engine.audit()
        table=[kt(words[key(plan,k)]) for k in range(96)]
        check(pred==[table[v] for v in future],"selector")
        predictions[name]=pred
        controls[name]=table
    with tempfile.TemporaryDirectory() as tmp:
        cold=restart(Path(tmp),"static",root,future,None,0,pin(root),niche,leaf)
        check(root==cold["state"] and cold["predictions"]==predictions["prequential"] and
              cold["calls"]==calls["prequential"],"cold equality")
    frequency=rounded((sum(t[2880:])+1)*P,1442)
    controls.update(soft=[soft(k,words,training["posterior"]) for k in range(96)],
                    frequency=[frequency]*96,half=[P//2]*96)
    for name in ("soft","frequency","half"):
        predictions[name]=[controls[name][v] for v in future]
    sources={s:digest((HERE/s).read_bytes()) for s in SOURCES}
    return dict(inputs=INPUTS,source=sources,n=len(future),training=training,costs=costs,
                selected_cost=curve[48][0],transitions=checks,plans=plans,calls=calls,cold=pin(cold),
                service=root,table=controls,predictions={k:pin(v) for k,v in predictions.items()})


if __name__=="__main__":
    sys.stdout.buffer.write(encode(freeze(*sys.argv[1:])))

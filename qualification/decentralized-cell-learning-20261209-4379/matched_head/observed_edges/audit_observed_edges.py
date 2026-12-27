"""Exact edge messages from already-probed candidates, no new grading or encoding."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import importlib.util
import json, lzma, sys

A = "ABCD"
PINS = {"dataset":"f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1",
        "slots":"53295b1c5c9d7b64e35b02f43106a77f603bb5d34372cea674369acdd6dd3591",
        "last":"7315f1d095fd6005f3532f8d479896a2a679ef6227ab2469e5d28a70b03126d5"}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def pinned(path, kind):
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == PINS[kind], kind)
    return raw


def dot(a, b):
    return sum((x*y for x,y in zip(a,b,strict=True)),F())


def subtract(a,b):
    return [x-y for x,y in zip(a,b,strict=True)]


def mm(a,b):
    return [[dot(v,col) for col in zip(*b,strict=True)] for v in a]


def minus(a,b):
    return [subtract(v,w) for v,w in zip(a,b,strict=True)]


def solve(a,b):
    n = len(a)
    need(n and len(b) == n and all(len(v)==n for v in a), "local dimension")
    p = [x+y for x,y in zip(a,b,strict=True)]
    for j in range(n):
        d = p[j][j]
        need(d>0,"SPD local pivot")
        p[j]=[z/d for z in p[j]]
        for i in range(n):
            if i!=j:
                p[i]=[x-p[i][j]*y for x,y in zip(p[i],p[j],strict=True)]
    sol = [r[n:] for r in p]
    need(mm(a,sol)==b, "local solve")
    return sol


def choose(v):
    choices = [A[i] for i,x in enumerate(v) if x==max(v)]
    return choices[0] if len(choices)==1 else None


def main(root, data):
    spath = root/"semantic_circuit/slots.py"
    pinned(spath,"slots")
    spec=importlib.util.spec_from_file_location("frozen_grammar",spath)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    grammer=m.Circuit("shared")
    rows=json.loads(pinned(data,"dataset"))["splits"]
    original=json.loads(lzma.decompress(pinned(root/"observed_action_stream/LAST_RESULT.json.xz","last")))
    dataset=rows["router_fit"]+rows["router_select"]
    ids=[r["episode"]["episode_id"] for r in dataset]
    need(len(ids)==len(set(ids))==16 and len(rows["router_fit"])==8,"dataset")
    need([r["task"] for r in original["extended"]]==ids[:8],"labels by ID")
    candidates=[]
    for d in dataset:
        obs=d["original_encoding_cost"]["observation"]
        candidates.append([Counter(grammer.entries(obs["contract"],obs["actions"][a]["replacement"])) for a in A])
    keys=sorted({k for phis in candidates[:8] for p in phis for k in p},key=repr)
    n=len(keys)
    need(n==20, "fit-only vocabulary")
    groups=sorted({j for j,z in keys},key=repr)
    chunks=[[h for h,(k,z) in enumerate(keys) if k==j] for j in groups]
    design=[[[p[k] for k in keys] for p in phis] for phis in candidates]
    c=[[F(2*int(i==j)) for i in range(n)] for j in range(n)]
    h=[F() for i in range(n)]
    records=[]
    energy=F()
    for idx, row in enumerate(original["extended"]):
        steps, probes=row["steps"],row["probes"]
        order=steps[:2*len(probes):2]
        need(steps[1:2*len(probes):2]==["E"]*len(probes) and steps[2*len(probes):] in ([],["F"])
             and len(steps)<=6 and len(order)==len(set(order))==len(probes)>0, "probe order")
        need(all(a in A for a in order) and all(p and all(type(t) is bool for t in p) for p in probes),"probes")
        y=[int(all(p)) for p in probes]
        need(y==[0]*(len(probes)-1)+[1] and order[-1]==row["observed_positive"],"observed tags")
        x=[design[idx][A.index(a)] for a in order]
        g=[[F() for i in range(n)] for j in range(n)]
        r=[F() for _ in range(n)]
        for i in range(len(x)):
            for j in range(i):
                u=subtract(x[i],x[j])
                v=y[i]-y[j]
                energy+=F(v*v,len(x))
                for t,a in enumerate(u):
                    r[t]+=F(a*v,len(x))
                    for l,b in enumerate(u):
                        g[t][l]+=F(a*b,len(x))
        c=[[s+t for s,t in zip(a,b,strict=True)] for a,b in zip(c,g,strict=True)]
        h=[a+b for a,b in zip(h,r,strict=True)]
        trace=sum(g[t][t] for t in range(n))
        need(len(order)!=1 or (not any(r) and not trace), "singleton")
        records.append({"id":ids[idx],"observed":order, "public_all":y,"trace":trace,"rhs":r})


    def block(i,j):
        return [[c[t][l] for l in chunks[j]] for t in chunks[i]]
    def rhs(i):
        return [[h[t]] for t in chunks[i]]
    edges=[(i,j) for i in range(len(groups)) for j in range(i) if any(any(r) for r in block(i,j))]
    need(len(edges)==1,"one active edge; stop otherwise")
    leaf, center=edges[0]
    a,b,d=block(leaf,leaf),block(leaf,center),block(center,center)
    bt=block(center,leaf)
    # One multi-RHS leaf solve. Reuse isolated local solves for the edge cut.
    trans=solve(a,[r+s for r,s in zip(b,rhs(leaf),strict=True)])
    t,f=[row[:-1] for row in trans],[[row[-1]] for row in trans]
    upg,uph=mm(bt,t),mm(bt,f)
    schur,hy=minus(d,upg),minus(rhs(center),uph)
    wy=solve(schur,hy)
    wx=minus(f,mm(t,wy))
    isolated={i:solve(block(i,i),rhs(i)) for i in range(len(groups)) if i not in (leaf,center)}
    exact=isolated|{leaf:wx,center:wy}
    cut=isolated|{leaf:f,center:solve(d,rhs(center))}
    def pack(parts):
        w=[None]*n
        for i,s in parts.items():
            for t,v in zip(chunks[i],s,strict=True):w[t]=v[0]
        need(all(isinstance(v,F) for v in w), "all exact")
        return w
    optimal,approx=pack(exact),pack(cut)
    def inspect(w):
        cw=[dot(row,w) for row in c]
        res=subtract(cw,h)
        scores=[[dot(x,w) for x in batch] for batch in design[8:]]
        choices=[choose(s) for s in scores]
        return {"weights":w,"residual":res,"residual_sq":dot(res,res),
                "objective":(dot(w,cw)-2*dot(h,w)+energy)/2,
                "scores":scores,"choices":choices,"strict_choices":sum(a is not None for a in choices)}
    full,drop=inspect(optimal),inspect(approx)
    delta=subtract(approx,optimal)
    gap=drop["objective"]-full["objective"]
    need(full["residual_sq"]==0 and drop["residual_sq"]>0,"edge evidence")
    need(gap==dot(delta,drop["residual"])/2 and 0<gap<=drop["residual_sq"]/4,"gap theorem")
    need(all(not drop["residual"][t] for k in isolated for t in chunks[k]),"cut other blocks")
    msg={"leaf":leaf,"center":center,"leaf_to_center_cross":b,"leaf_local":a,
         "center_local":d,"up_G_subtract":upg,"up_h_subtract":uph,"schur":schur,
         "center_to_leaf_weight":wy,"leaf_to_center_packed_scalars":len(wy)*(len(wy)+3)//2,
         "center_to_leaf_scalars":len(wy)}
    return {"schema":"hepta.observed-role-edge.v1","pins":PINS,"ids":ids,"fit_observed":records,
            "keys":list(map(repr,keys)),"groups":list(map(repr,groups)),"chunks":chunks,
            "normal_matrix":c,"rhs":h,"centered_label_energy":energy,"edges":edges,"message":msg,
            "exact":full,"cut":drop,"cut_excess":gap,"bound":drop["residual_sq"]/4,
            "singletons":sum(len(r["observed"])==1 for r in records),
            "fit_probes_reused":sum(len(r["observed"]) for r in records),
            "local_exact_eliminations":len(isolated)+3,"new_users":0,"encodings":0,
            "new_grades":0,"new_teacher_calls":0,"native_forwards":0,
            "new_counterfactual_readout_scores":64,
            "source_sha256":sha256(Path(__file__).read_bytes()).hexdigest()}


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2])),default=str,indent=2,sort_keys=True))

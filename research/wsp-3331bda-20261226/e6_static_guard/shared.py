"""Static E6 portfolio. All branches use deployed actions, including zero-probability failures."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'e6_dominance'))
from scene import first,target,clock
from task import (np,MODEL,BASE,CTX,Trace,F,check,tag,serial,singleton,codec,worlds,
                  events,FAIL,NONE,orbit,channel,action,json,digest,present,Counter)
from native import encoded,CLEAN,reload_actor,certify
from fractions import Fraction
from hashlib import sha256

GAP=2.**-15
TRAIN=2012179127
TEST=2012179129

def record(file,data,mode):
    raw=(json.dumps(data,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n').encode()
    if len(raw)>84500:
        raise ValueError((file,len(raw)))
    if mode=='verify':
        assert (HERE/file).read_bytes()==raw
    elif mode!='dev':
        with (HERE/file).open('xb') as f:
            f.write(raw)
    return tag(data)

def load(name):
    return json.loads((HERE/name).read_text())

def sample(seed,n):
    items=worlds.sample(seed,n,'static')
    return {k:[next(orbit(p,is_stress)) for p in items] for k,is_stress in (('plain',False),('stress',True))}

def common(delta):
    d=np.zeros((4,49))
    d[:3,-1]=-float(delta)
    return d

def bounds(p,nodes):
    unanimous={}
    useful={}
    for path,(s,pred,a,label,ch,fee) in nodes.items():
        w=F(1)
        for i,(_,event) in enumerate(path):
            if event==NONE:
                continue
            f=F(p['failure_probability'])
            eps=F(1,20)
            if event==FAIL:
                w*=max(F(0),f-eps)
            else:
                P=channel(p['reliability'][i])
                w*=max(F(0),1-f-eps)*max(F(0),min(P[0][event],P[1][event])-eps)
        statefee=F(s['charges'])
        if not ch:
            unanimous[path]=(label,statefee,len(path)+1)
        else:
            labels={unanimous[h][0] for h in ch}
            fee0=min(unanimous[h][1] for h in ch)
            n=min(unanimous[h][2] for h in ch)
            unanimous[path]=(next(iter(labels)) if len(labels)==1 else -1,fee0,n)
            assert fee0>=statefee
            if unanimous[path][0]==label:
                useful[path]=(w*(fee0-statefee),w*(n-len(path)-1))
    return useful

def survey(p,nodes):
    useful=bounds(p,nodes)
    tab={}
    for h,(s,pred,a,label,ch,fee) in nodes.items():
        q=pred['q']
        mask=CTX.legal(p,s)
        assert label in (4,5) and q[label]>0
        moves=[q[i] for i in (1,2,3) if mask[i]]
        other=max([q[i] for i in range(6) if i!=a and mask[i] and
                  (i<4 if ch else i not in (1,2,3))],default=-np.inf)
        terminal=max([q[i] for i in (0,4,5) if mask[i] and i!=label],default=-np.inf)
        risk=max(moves,default=-np.inf)-q[label]
        if ch:
            assert risk>=0.
        tab[h]=(float(risk),float(q[a]-other),float(q[label]-terminal),ch)
    return tab,useful

def try_bias(grid,tab,useful,tol=GAP):
    out=[]
    for delta in grid:
        stack=[()]
        choices=[]
        while stack:
            k=stack.pop()
            v,margin,gap,children=tab[k]
            if v<delta-tol:
                if gap<tol or (children and k not in useful):
                    break
                if children:
                    choices.append(k)
            elif v>delta+tol and children and margin>=tol:
                stack.extend(children)
            else:
                break
        else:
            if choices:
                z=sum(useful[k][0] for k in choices)
                calls=sum(useful[k][1] for k in choices)
                if z>0 and calls>0:
                    out.append((delta,z+calls/100,choices))
    return out

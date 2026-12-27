"""Exhaust all attainable loss knots on the design mixture; integer values throughout."""
import sys,os,hashlib,json,time
from fractions import Fraction as F
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'e6_static_guard'))
from shared import CTX,BASE,MODEL,sample,events,tag,np,load,digest
from edits import probabilities,OWN
from task import next_state
S=1<<24
U=S*S
DEN=[100*U*S**k for k in range(7)]
KAPPA=[d//100 for d in DEN]
DEV=407173541
FIT=407173543
TESTING=407173547
assert __debug__ and sys.dont_write_bytecode

def raw(z):
    return (json.dumps(z,allow_nan=False,separators=(',',':'),sort_keys=True)+'\n').encode()
def sha(z):return hashlib.sha256(z).hexdigest()
def save(name,record):
    b=raw(record)
    with (HERE/name).open('xb') as f:f.write(b)
    print(name,len(b),sha(b),flush=True)

def weights(r):
    assert sum(r)==1 and min(r)>=0
    vals=[x*S for x in r]
    w=[int(x) for x in vals]
    order=sorted(range(len(r)),key=lambda i:w[i]-vals[i])
    for i in order[:S-sum(w)]:w[i]+=1
    assert sum(w)==S and all(abs(x-y)<1 for x,y in zip(vals,w))
    return tuple(w)

def graph(p,with_state=False):
    oracle=CTX.Oracle(p,OWN,MODEL['confusion'])
    graph=[]
    records=[]
    def visit(s):
        h=6-s['tick']
        c=round(F(s['charges'])*S)
        a=round(F(oracle.posterior(s))*S)
        assert 0<=a<=S and 0<=c<=2*S
        legal=CTX.legal(p,s)
        assert legal[0] and legal[4] and legal[5]
        options=[]
        for move in (1,2,3):
            if not legal[move]:continue
            es=tuple(events(p,s,move))
            pr=weights(probabilities(p,oracle,s)) if len(es)>1 else (S,)
            assert len(es)==len(pr)
            if len(es)>1:assert es==(-1,0,1)
            kids=tuple(visit(next_state(p,s,move,e)) for e in es)
            options.append((move,tuple(zip(kids,pr,strict=True))))
        idx=len(graph)
        graph.append((h,c,a,tuple(options)))
        if with_state:records.append(s)
        return idx
    idx=visit(CTX.initial(p))
    assert idx==len(graph)-1
    return graph,records

def ends(p,c,e):
    wrong=max(0,c+S-e)
    right=max(0,c-S-e)
    stop=-c*S-5*S*max(0,c-e)
    lo=(S-2*p-c)*S-5*(p*wrong+(S-p)*right)
    hi=(2*p-S-c)*S-5*((S-p)*wrong+p*right)
    return stop,lo,hi

def best(g,e,allow,details=False):
    # Value includes this call. A continuation inherits the child's call charge.
    values=[]
    selected=[]
    for h,c,a,choices in g:
        stop,lo,hi=ends(a,c,e)
        mult=100*S**h
        cost=KAPPA[h]
        anchor=stop*mult-cost
        vals={4:lo*mult-cost,5:hi*mult-cost}
        if allow:vals[0]=anchor
        for m,edges in choices:
            vals[m]=sum(values[i]*w for i,w in edges)-cost
        act=min(vals,key=lambda k:(-vals[k],k))
        values.append(vals[act])
        if details:selected.append((act,anchor,vals))
    return values[-1],selected

def bulk(g,thresholds):
    # Simultaneously solve the two action sets using just the better submission.
    pre=[(KAPPA[h],100*S**h,c,max(a,S-a),[v for m,v in edges]) for h,c,a,edges in g]
    out=[]
    for e in thresholds:
        free=[]
        force=[]
        for cost,mult,c,p,moves in pre:
            submit=((2*p-S-c)*S-5*((S-p)*max(0,c+S-e)+p*max(0,c-S-e)))*mult
            x=max(submit,(-c-5*max(0,c-e))*S*mult)
            y=submit
            for edges in moves:
                if len(edges)==1:
                    j=edges[0][0]
                    a=free[j]*S
                    b=force[j]*S
                else:
                    (i,u),(j,v),(k,w)=edges
                    a=u*free[i]+v*free[j]+w*free[k]
                    b=u*force[i]+v*force[j]+w*force[k]
                if a>x:x=a
                if b>y:y=b
            free.append(x-cost)
            force.append(y-cost)
        out.append((free[-1],force[-1]))
    return out

def design(dev):
    items=sample(DEV if dev else FIT,2 if dev else 64)
    panels=items['plain']+items['stress']
    graphs=[graph(p)[0] for p in panels]
    knots=sorted({c+delta for g in graphs for h,c,a,m in g for delta in (-S,0,S)})
    n=len(graphs)
    print('graphs',n,'states',sum(map(len,graphs)),'knots',len(knots),flush=True)
    den=n*DEN[6]
    scores=[[-e*(den//(4*S))]*2 for e in knots]
    for g in graphs:
        for z,(u,v) in zip(scores,bulk(g,knots),strict=True):
            z[0]+=u
            z[1]+=v
    heads=[]
    for j in range(2):
        order=sorted(range(len(knots)),key=lambda k:(-scores[k][j],knots[k]))
        idx=order[0]
        e=knots[idx]
        total=0
        stop=0
        for g in graphs:
            v,t=best(g,e,j==0,True)
            total+=v
            stop+=int(t[-1][0]==0)
        assert total-e*(den//(4*S))==scores[idx][j]
        heads.append(dict(allow=j==0,eta=e,threshold=e/S,numerator=str(scores[idx][j]),J=scores[idx][j]/den,
           maximizers=sum(z[j]==scores[idx][j] for z in scores),
           gap=(scores[idx][j]-scores[order[1]][j])/den,root_abstentions=stop))
    assert heads[0]['J']>=heads[1]['J'] and heads[0]['J']>=-.01
    result=dict(arms=heads,denominator=str(den),n=n,panels=tag(panels),states=sum(map(len,graphs)),
        knots=len(knots),grid=sha(raw([knots,scores])),unit=S,dev=dev,seed=DEV if dev else FIT,
        source=digest(HERE/'exact.py'),protocol=digest(HERE/'PROTOCOL.zh.md'))
    print(heads,flush=True)
    if not dev:save('design.json',result)
    return result

if __name__=='__main__':
    assert sys.argv[1:] in (['dev'],['design'])
    design(sys.argv[1]=='dev')

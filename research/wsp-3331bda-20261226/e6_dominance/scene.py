"""Full parent policy and deterministic early stops. Never load independent scores here."""
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction as F
import sys,os,json
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'e6_schedule'))
from task import CTX,MODEL,BASE,NONE,FAIL,E6,Trace,present,check,events,next_state,action,inputs,np,worlds,context
from native import BASE_WORDS,solve,certify,MARGIN,RADIUS
from edits import OWN,probabilities
import bounds as b
from time import process_time_ns as clock
assert 'nominal_raw' not in MODEL and __debug__
DEV=773019151
TEST=773019152
N=2048
OBS=('original','immediate','mean','fosd','nominal','tv01','tv05')
COMPILED={'direct_'+k:(k,'direct') for k in ['fosd','nominal','tv01','tv05']}
COMPILED.update(bp_tv01=('tv01','bp'),bias_tv01=('tv01','bias'))
ARMS=OBS+tuple(COMPILED)
def pack(x):
    return (json.dumps(x,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
def digest(x):
    return sha256(pack(x)).hexdigest()
def dump(stops):
    return sorted(stops)
def read_public(seed,n):
    return worlds.sample(seed,n,'conditional-stop')
def first(p):
    """Keys identify physical histories (including all OBS=FAIL branches)."""
    out={}
    def visit(s,path,fee):
        pred=BASE.predict(p,s);a=action(p,s,pred)
        label=4+int(pred['belief']>.5)
        assert pred['q'][label]>0
        ch=[]
        if a in (4,5):assert a==label
        else:
            assert a in (1,2,3)
            for event in events(p,s,a):
                sub=next_state(p,s,a,event)
                key=path+((a,event),)
                diff=F(sub['charges']-s['charges'])
                assert diff>=0
                visit(sub,key,fee+diff)
                ch.append(key)
        out[path]=(s,pred,a,label,ch,fee)
    visit(CTX.initial(p),(),F(0))
    return out
def integrate(p,nodes,law):
    oracle=CTX.Oracle(p,law,MODEL['confusion'])
    original={};stop={};edges={};reach={():F(1)}
    for k,(s,pred,a,label,ch,fee) in nodes.items():
        p1=F(oracle.posterior(s));hit=p1 if label==5 else 1-p1
        assert 0<hit<1
        stop[k]=b.dist([((1-fee,len(k)+1),hit),((-1-fee,len(k)+1),1-hit)])
        if not ch:original[k]=stop[k]
        else:
            probs=[F(1)] if len(ch)==1 else probabilities(p,oracle,s)
            edges[k]=tuple(zip(ch,probs,strict=True))
            original[k]=b.mix((w,original[sub]) for sub,w in edges[k])
    for k in reversed(nodes):
        for sub,w in edges.get(k,()):reach[sub]=reach[k]*w
    return original,stop,edges,reach

def estimate(stops,table):
    original,stop,edges,reach=table
    if not stops:return original[()]
    def visit(k):
        if k in stops:return stop[k]
        if k not in edges:return original[k]
        return b.mix((w,visit(q)) for q,w in edges[k])
    return visit(())

def plan(nodes,table,statistics):
    original,stop,edges,reach=table
    best={}
    result={}
    audit={}
    for k,(_,_,a,label,ch,_) in nodes.items():
        if not ch:
            best[k]={kind:(F(0),()) for kind in OBS}
            continue
        info=b.check(original[k],stop[k])
        audit[k]=info
        g,h,z=info['lower']
        advantage=info['mean']+info['calls']/100
        assert info['calls']>=1
        candidate=dict(original=F(0),immediate=F(1),mean=advantage if info['mean']>0 else F(0),
                       fosd=g if info['fosd'] else F(0),nominal=g,tv01=h,tv05=z)
        statistics['prefixes']+=1
        statistics['positive_prefixes']+=int(reach[k]>0)
        best[k]={}
        for kind in OBS:
            keep=F(0);keys=()
            for child,w in edges[k]:
                v,q=best[child][kind]
                keep+=w*v
                if w:keys+=q
            statistics['permit_'+kind]+=int(candidate[kind]>0 and reach[k]>0)
            if candidate[kind]>keep or kind=='immediate':
                best[k][kind]=(candidate[kind],(k,))
            else:best[k][kind]=(keep,keys)
    for kind,(v,keys) in best[()].items():
        if kind not in ('immediate','mean'):
            assert v>=0 and b.utility(estimate(keys,table))-b.utility(original[()])>=v
        result[kind]=keys
    return result,audit
def target(nodes,stops):
    rows=[]
    def visit(k):
        state,pred,a,label,ch,fee=nodes[k]
        if not ch or k in stops:
            rows.append(Trace(k,F(label-4),F(state['charges'])))
        else:
            for nxt in ch:visit(nxt)
    visit(())
    return tuple(rows)
def system(p,nodes,stops,mode):
    """No surrogate on the terminal scores. Bias and full-row problems share the same constraints."""
    tree=target(nodes,stops)
    states,actions,labels=check(p,tree)
    actions.update({k:4+int(y) for k,y in labels.items()})
    rows=[];rhs=[]
    for k,a in actions.items():
        s,pred,_,label,_,_=nodes[k]
        assert s==states[k]
        q=pred['q'];h=inputs(p,s,pred)
        basis=np.zeros((6,3));basis[1:4]=np.eye(3)
        for j,ok in enumerate(CTX.legal(p,s)):
            if not ok or a==j:continue
            rhs.append(MARGIN-(q[a]-q[j]))
            rows.append(np.outer(basis[a]-basis[j],h).ravel())
    A=np.stack(rows);y=np.array(rhs)
    if mode=='bias':A=A[:,48::49]
    length=np.linalg.norm(A,axis=1)
    use=length>0
    if np.any((~use)&(y>0)):return tree,None
    return tree,(A[use]/length[use,None],y[use]/length[use])

def compile_q(p,nodes,stops,mode):
    tree,problem=system(p,nodes,stops,mode)
    if problem is None:return False,dict(reason='immutable margin')
    A,y=problem
    start=clock()
    try:
        x,note=solve(A,y,'direct' if mode=='bias' else mode)
    except (RuntimeError,np.linalg.LinAlgError):
        return False,dict(reason='solver')
    elapsed=clock()-start
    cap=float(RADIUS)*(1-2**-33)
    norm=np.linalg.norm(x)
    assert np.isfinite(x).all()
    x*=min(1.,cap/max(norm,1.e-30))
    d=np.zeros((4,49))
    if mode=='bias':d[:3,-1]=x
    else:d[:3]=x.reshape(3,49)
    ok,rec=certify(p,tree,d)
    if ok:
        assert rec['restored'] and rec['words']<=(3 if mode=='bias' else 147)
        assert rec['gap']>=MARGIN/8 and F(rec['cost'])<=RADIUS**2
    return ok,dict(**rec,solver=note,cpu_ns=elapsed)

def prepare(p):
    t=clock()
    nodes=first(p)
    table=integrate(p,nodes,OWN)
    stats=Counter()
    plans,audit=plan(nodes,table,stats)
    assert present(p)==target(nodes,())
    stats['parents']=len(nodes)
    stats['planning_cpu_ns']=clock()-t
    notes={}
    for key,(side,mode) in COMPILED.items():
        proposal=plans[side]
        if proposal:
            t=clock()
            ok,rec=compile_q(p,nodes,proposal,mode)
            rec.update(passed=ok,all_ns=clock()-t)
            notes[key]=rec
        else:ok=False
        plans[key]=proposal if ok else ()
    gate={k:[str(f) for f in audit[k]['lower']] for k in plans['tv01']}
    compact={k:dump(v) for k,v in plans.items()}
    return dict(world=digest(p),plans=compact,checks=notes,stats=stats,certificate=digest(sorted(gate.items())))

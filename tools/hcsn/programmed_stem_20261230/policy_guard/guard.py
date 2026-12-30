"""Exact constrained threshold-tree solver. State bits represent latent scenarios, not labels observed online."""
import sys,json
from functools import lru_cache
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PARENT=ROOT.parent/'policy_teacher'
sys.path.insert(0,str(PARENT))
from world import pack,digest,dump,threshold,check
N=112
ALL=(1<<N)-1
CLEAN=65535
STRIDE=sum(1<<(16*j) for j in range(7))
CLASS=[STRIDE<<x for x in range(16)]
LEFT=[[((1<<(t+1))-1)*STRIDE ^ (65535<<(16*(h+1))) for t in range(15)] for h in range(6)]
def read(p):return json.loads(p.read_bytes())
def base(i,name='adaptive'):
    return read(PARENT/('G%d.json'%i))['policies'][name]['words']
def one(s):
    x=((s&-s).bit_length()-1)%16
    return x if s and s&CLASS[x]==s else None
def command(t,used):
    if t in used:
        u=next(i for i in range(15) if i not in used)
        return 256+(t<<4)+u
    return t+(min(used,default=15)<<4)
def halt(s,h):
    x=one(s)
    code=255+16384
    if x is None:return code
    # A singleton compatible with any no-flip scenario never needs a correction.
    return code+8192+(x<<9)+(0 if s&CLEAN else 32768)
def run(words,ask):
    s=ALL
    node=1
    used=set()
    path=[]
    for h in range(7):
        w=words[node]
        if w&16384:
            if w!=halt(s,h):raise ValueError('invalid terminal')
            return dict(node=node,pred=((w>>9)&15 if w&8192 else None),calls=h,path=path)
        if h==6 or w>>9 or one(s) is not None:raise ValueError('illegal continuation')
        repeat=bool(w&256)
        t=(w>>(4*repeat))&15
        if t==15 or (t in used)!=repeat:raise ValueError('inadmissible query')
        y=ask(t)
        assert type(y)==int and y in (0,1)
        s&=LEFT[h][t] if y else (ALL^LEFT[h][t])
        if not s:raise ValueError('unsupported stream')
        node=2*node+y
        used.add(t)
        path.append((t,y))
def table(words):
    z=[run(words,threshold(i%16,i//16)) for i in range(N)]
    assert all(v['pred'] in (None,i%16) for i,v in enumerate(z))
    return z
def atoms(rows):
    by={}
    for i,r in enumerate(rows):by[r['node']]=by.get(r['node'],0)|(1<<i)
    return by
def accepted(rows):
    return sum(1<<i for i,v in enumerate(rows) if v['pred'] is not None)
def saved_profile(parent,child):
    ok=accepted(child)
    old=accepted(parent)
    delta=[a['calls']-b['calls'] for a,b in zip(parent,child)]
    return dict(loss=(old&~ok).bit_count(),gain=(ok&~old).bit_count(),slower=sum(n<0 for n in delta),
       saved=sum(delta),saved_old=sum(q for i,q in enumerate(delta) if old&ok&(1<<i)),
       saved_rejected=sum(q for i,q in enumerate(delta) if not (old|ok)&(1<<i)),
       changed=sum(a['path']!=b['path'] for a,b in zip(parent,child)),
       reordered=sum(any(u[0]!=v[0] for u,v in zip(a['path'],b['path'])) for a,b in zip(parent,child)))
def objective(hist,rows):
    groups=atoms(rows)
    counts=dict(hist)
    # Prior-free deterministic ranking, one pseudocount per scenario and equal shares within a terminal.
    return [1+round(1024*counts.get(v['node'],0)/groups[v['node']].bit_count()) for v in rows]
def logged_bounds(hist,parent,child):
    by=atoms(parent)
    limits={}
    for k,n in hist:
        values=[(parent[i]['calls']-child[i]['calls'],int(child[i]['pred'] is not None)-int(parent[i]['pred'] is not None))
                for i in range(N) if by[k]>>i&1]
        for j,name in enumerate(('calls_saved','cert_gain')):
            v=[u[j] for u in values]
            lo,hi=limits.get(name,[0,0])
            limits[name]=[lo+n*min(v),hi+n*max(v)]
    return limits
def solve(old,weights=None,lock=0,mode='universal',hist=None,mincost=False,endpoint=None):
    """Lex max clean, total certification, then min weighted calls. Costs and retained labels are hard constraints."""
    rows=table(old)
    ok=accepted(rows)
    protected=ok
    if mode=='archive':
        by=atoms(rows)
        protected=ok&sum(by[i] for i,n in hist if n)
    if mode=='independent':
        protected=sum(k for k in CLASS if k&ok)
    deadline=[]
    for h in range(7):
        d=sum(1<<i for i,z in enumerate(rows) if z['calls']<=h)
        deadline.append(sum(k for k in CLASS if k&d) if mode=='independent' else d)
    if mode=='static-free':
        protected=0
        deadline=[0]*6+[ALL]
    top=ALL
    floors=[0]*7
    if endpoint is not None:
        final=table(endpoint)
        top=accepted(final)
        floors=[sum(1<<i for i,z in enumerate(final) if z["calls"]>h) for h in range(7)]
    if sum((protected&k)==k for k in CLASS)>9:
        return None,dict(reason='seven disjoint strings per guaranteed class')
    if weights is None:weights=[1]*N
    # Path-specific actions above the editable suffix are reconstructed by disjoint supports.
    fixed={}
    def prefix(s,h,node):
        if h>=lock:return
        w=old[node]
        t=(w>>(4*bool(w&256)))&15
        if w&16384:t=-1
        fixed[h,s]=t
        if t>=0:
            for y in (0,1):
                nxt=s&LEFT[h][t] if y else s&~LEFT[h][t]
                if nxt:prefix(nxt,h+1,2*node+y)
    prefix(ALL,0,1)
    states=[0]*7
    @lru_cache(None)
    def mass(s):
        if not s:return 0
        return weights[(s&-s).bit_length()-1]+mass(s&(s-1))
    @lru_cache(None)
    def best(h,s):
        states[h]+=1
        # Empty branches have no cost and can never become reachable under the stated channel.
        if not s:return (0,0,0,-1)
        if one(s)!=None:
            if s&(~top|floors[h]):return None
            return (0,0,0,-1) if mincost else (-(s&CLEAN).bit_count(),-s.bit_count(),0,-1)
        required=s&protected
        halt_option=None if required or s&floors[h] else (0,0,0,-1)
        if h==6 or s&deadline[h] or fixed.get((h,s))==-1:return halt_option
        if h>=3:
            a=required
            labels=(a|(a>>16)|(a>>32)|(a>>48)|(a>>64)|(a>>80)|(a>>96))&CLEAN
            if labels.bit_count()>(1<<(6-h)):return None
        if h<lock:
            todo=[fixed[h,s]]
            optimum=None
        else:
            todo=range(15)
            optimum=halt_option
        for t in todo:
            l=s&LEFT[h][t]
            r=s^l
            a=best(h+1,l)
            if a is None:continue
            b=best(h+1,r)
            if b is None:continue
            v=a[0]+b[0],a[1]+b[1],a[2]+b[2]+mass(s),t
            if optimum is None or v<optimum:optimum=v
        return optimum
    bound=best(0,ALL)
    if bound is None:return None,dict(reason='no feasible tree',states=states)
    words=[0]*128
    def emit(s,h,node,used):
        t=best(h,s)[3]
        if t==-1:
            words[node]=halt(s,h)
            return
        words[node]=command(t,used)
        z=s&LEFT[h][t]
        if z:emit(z,h+1,2*node+1,used|{t})
        if s^z:emit(s^z,h+1,2*node,used|{t})
    emit(ALL,0,1,set())
    sub=table(words)
    outcome=accepted(sub)
    assert not protected&~outcome
    if endpoint is not None:
        v=saved_profile(sub,final)
        assert not v["loss"] and not v["slower"]
    assert all(not (deadline[v['calls']-1]>>i&1) for i,v in enumerate(sub) if v['calls'])
    assert bound[2]==sum(w*z['calls'] for w,z in zip(weights,sub))
    if not mincost:assert (-bound[0],-bound[1])==((outcome&CLEAN).bit_count(),outcome.bit_count())
    best.cache_clear()
    mass.cache_clear()
    return words,dict(states=states,objective=list(bound[:3]),protected=protected.bit_count(),
                      changed=saved_profile(rows,sub))

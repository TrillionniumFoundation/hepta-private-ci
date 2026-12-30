"""Generate legal subproblems on the host. All nonterminal decisions and command materialization run in HIA."""
import sys
from pathlib import Path
from native import TAG,INF,LIMIT,MAX,ensure
HERE=Path(__file__).resolve().parent
GUARD=HERE.parent/'policy_guard'
sys.path.insert(0,str(GUARD))
from protocol import table,feature_fault,accepted,saved_profile,command,halt,read,base,objective,CLEAN
def profiles(words,dual):
    z=table(words)
    return z+[feature_fault(words,x,t) for t in range(15) for x in range(16)] if dual else z
def encode(c,n,p):
    assert 0<=c<=16 and c<=n<=MAX and 0<=p<LIMIT
    return TAG+(c<<42)+(n<<32)+p
def decode(word):
    assert TAG<=word<2*TAG
    return (word>>42)&63,(word>>32)&1023,word&0xffffffff
def independent(cost,terminal,children):
    """Plain integer comparison used only to check the actual HIA result."""
    options={}
    if terminal:
        c,n,p=decode(terminal)
        options[0]=(-c,-n,p)
    for q in range(15):
        l,r=children[2*q:2*q+2]
        if l and r:
            c,n,p=decode(l)
            a,b,d=decode(r)
            options[q+1]=(-c-a,-n-b,p+d+cost)
    if not options:return 0,16,0,0,INF
    index=min(options,key=options.get)
    item=options[index]
    a,b,c=item
    return encode(-a,-b,c),index,len(options),sum(v==item for v in options.values()),((16+a)*(MAX+1)+MAX+b)*LIMIT+c
def solve(kernel,old,dual=False,locked=0,weights=None,endpoint=None,also=None):
    earlier=profiles(old,dual)
    n=len(earlier)
    whole=(1<<n)-1
    protected=accepted(earlier)
    limit=[v['calls'] for v in earlier]
    if also is not None:
        other=profiles(also,dual)
        protected|=accepted(other)
        limit=[min(v['calls'],u) for v,u in zip(other,limit)]
    ceiling=[sum(1<<i for i,z in enumerate(limit) if z<=h) for h in range(7)]
    top=whole
    floor=[0]*7
    if endpoint is not None:
        final=profiles(endpoint,dual)
        top=accepted(final)
        floor=[sum(1<<i for i,z in enumerate(final) if z['calls']>h) for h in range(7)]
    step=sum(1<<(16*j) for j in range(n//16))
    group=[step<<j for j in range(16)]
    masks=[[step*((1<<(t+1))-1)^(CLEAN<<(16*(h+1))) for t in range(15)] for h in range(6)]
    extra=[CLEAN<<(16*(t+7)) if dual else 0 for t in range(15)]
    def split(h,s,used,t):
        return s&(masks[h][t]^(0 if (used>>t)&1 else extra[t]))
    def singleton(s):
        if not s:return None
        x=((s&-s).bit_length()-1)%16
        return x if group[x]&s==s else None
    def charge(s):
        if weights is None:return s.bit_count()
        return sum(v for i,v in enumerate(weights) if s>>i&1)
    stats=dict(calls=0,comparisons=0,ties=0,retained=protected.bit_count(),states=[0]*7)
    prior={}
    def fix(h,s,used,i):
        if h>=locked or not s:return
        w=old[i]
        t=-1 if w&16384 else ((w>>4 if w&256 else w)&15)
        prior[h,s]=t
        if t>=0:
            l=split(h,s,used,t)
            fix(h+1,l,used|(1<<t),2*i+1)
            fix(h+1,s^l,used|(1<<t),2*i)
    fix(0,whole,0,1)
    lookup=[{} for _ in range(6)]
    def plan(h,s,used):
        if not s:return TAG,0
        if h<6:
            key=(s,used) if dual else s
            if key in lookup[h]:return lookup[h][key]
        stats['states'][h]+=1
        if singleton(s)!=None:
            if s&(~top|floor[h]):return 0,16
            return encode((s&CLEAN).bit_count(),s.bit_count(),0),0
        req=protected&s
        terminal=0 if req or s&floor[h] else TAG
        if h==6 or s&ceiling[h] or prior.get((h,s))==-1:
            return (terminal,0) if terminal else (0,16)
        if h>=3:
            r=req | (req>>176)
            r|=r>>96
            r|=r>>48
            r|=r>>32
            r|=r>>16
            if (r&CLEAN).bit_count()>1<<(6-h):return 0,16
        children=[0]*30
        if h<locked:
            allowed=[prior[h,s]]
            terminal=0
        else:allowed=range(15)
        for t in allowed:
            nxt=used|(1<<t)
            l=split(h,s,used,t)
            a=plan(h+1,l,nxt)[0]
            if a:
                children[2*t]=a
                children[2*t+1]=plan(h+1,s^l,nxt)[0]
        w=charge(s)
        v=kernel.choose(w,terminal,children)
        ensure(v==independent(w,terminal,children))
        stats['calls']+=1
        stats['comparisons']+=v[2]
        stats['ties']+=int(v[3]>1)
        lookup[h][key]=v[:2]
        return v[:2]
    answer=plan(0,whole,0)
    if not answer[0]:return None,stats
    stats['value']=list(decode(answer[0]))
    tokens=[0]*128
    def emit(h,s,used,node):
        if not s:return
        key=(s,used) if dual else s
        # Terminal leaves have no selected split. On nonterminal states use the very choice returned by HIA.
        action=lookup[h].get(key,(TAG,0))[1] if h<6 else 0
        if action==0:
            x=singleton(s)
            tokens[node]=(2<<20)+(32 if x==None else x+16*int(not s&CLEAN))
            return
        assert 0<action<=15
        t=action-1
        tokens[node]=(1<<20)+(used<<4)+t
        yes=split(h,s,used,t)
        emit(h+1,yes,used|(1<<t),2*node+1)
        emit(h+1,s^yes,used|(1<<t),2*node)
    emit(0,whole,0,1)
    receipt=kernel.rewrite(old,old,tokens,2048)
    fresh=receipt['weights']
    assert receipt['restore']==old
    for i,b in enumerate(tokens):
        if not b:assert not fresh[i]
        elif b>>20==2:
            code=b&63
            raw=16639 if code==32 else 16639+8192+512*(code%16)+32768*(code//16)
            assert fresh[i]==raw
        else:
            raw=command(b&15,{q for q in range(15) if b>>(q+4)&1})
            assert fresh[i]==raw
    assert receipt['fee']==sum((u^v).bit_count() for u,v in zip(old,fresh))
    assert receipt['changed']==sum(u!=v for u,v in zip(old,fresh))
    assert kernel.rewrite(fresh,fresh,old,receipt['fee'],True)['weights']==old
    current=profiles(fresh,dual)
    assert not protected&~accepted(current)
    assert all(v['calls']<=d for v,d in zip(current,limit))
    if endpoint is not None:
        assert not accepted(current)&~top
        assert all(v['calls']>=u['calls'] for v,u in zip(current,final))
    total=sum(v['calls']*(weights[i] if weights else 1) for i,v in enumerate(current))
    assert stats['value']==[(accepted(current)&CLEAN).bit_count(),accepted(current).bit_count(),total]
    stats['delta']=saved_profile(earlier,current)
    stats['slot_delta']=saved_profile(earlier[:112],current[:112])
    stats['fee']=receipt['fee']
    stats['columns']=receipt['changed']
    stats['tokens']=tokens
    for d in lookup:d.clear()
    return fresh,stats

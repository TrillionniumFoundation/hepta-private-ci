"""Fixed-size, exact posterior checkpoints for 0..64 completed generations.
Boundary codes use 52 bits. Adding up to ten active observed bits fits signed int64.
Only authentic reachable states of av_posterior_gate.PosteriorSelector are in scope.
"""
from pathlib import Path
from itertools import permutations
from hashlib import sha256
from random import Random
import os,sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
if __name__=='__main__':os.environ['AV_PERIOD_DEPS']=str(Path(sys.argv[1]).resolve())
from av_posterior_gate import PosteriorSelector,g
from av_period_gate import D,read_mask,pair_rows,pack,need
P=tuple(permutations(range(7)))
RANK={p:i for i,p in enumerate(P)}
SHORT=(1<<33)-1
WIDTH=(1<<33)-2
LONG=SHORT+32*WIDTH
AFTER=[LONG]
for n in range(33,65):AFTER.append(AFTER[-1]+(1<<(n-31))-2)
H=AFTER[-1]
UPPER=H*2*len(P)
LOWER=(33*(1<<32)+29*(15*(1<<27)+29*(1<<25)))*2*len(P)
need(1<<51<LOWER<=UPPER<1<<52,'52-bit optimality')


def supports(x,n):
    return sum(1<<(d-1) for d in range(1,D+1)
               if d>=n or not ((x^(x>>d))&((1<<(n-d))-1)))


def periodic(tail,d,n):
    x=0
    for i in range(0,n,d):x|=tail<<i
    return x&((1<<n)-1)


def temporal(s):
    n,u,a,h=s.round,s.past,s.age,s.misses
    mask=read_mask(s.hia_rows())
    need(s.rule=='posterior' and 0<=n<=64 and 0<=u<(1<<a) and 0<=a<=D,'horizon')
    if not h:
        need(a==min(n,D),'unshifted age')
        if n<=D:
            need(supports(u,n)==mask,'short support')
            return (1<<n)-1+u
        d=mask.bit_length()
        tail=u&((1<<d)-1)
        x=periodic(tail,d,n)
        need((x&((1<<D)-1))==u and supports(x,n)==mask,'long support')
        return SHORT+(n-33)*WIDTH+(1<<d)-2+tail
    need(h==1 and 33<=n<=64 and 1<=a<=n-32 and supports(u,a)==mask,'reset age')
    return AFTER[n-33]+(1<<a)-2+u


def split(t):
    need(type(t) is int and 0<=t<H,'temporal rank')
    if t<SHORT:
        n=(t+1).bit_length()-1
        return n,0,n,t+1-(1<<n)
    if t<LONG:
        k,z=divmod(t-SHORT,WIDTH)
        n=k+33
        d=(z+2).bit_length()-1
        x=periodic(z+2-(1<<d),d,n)
        need(supports(x,n).bit_length()==d,'noncanonical extension')
        return n,0,n,x
    j=next(i for i in range(32) if t<AFTER[i+1])
    z=t-AFTER[j]+2
    a=z.bit_length()-1
    return j+33,1,a,z-(1<<a)


def rank(s,limit=None):
    """limit=None is boundary-only. Otherwise reserve space for 0..limit active bits."""
    b=2*(len(P)*temporal(s)+RANK[s.parent])+int(s.mode=='bandit')
    if limit is None:
        need(s._running is None,'not a boundary')
        return b
    need(type(limit) is int and 0<=limit<=10,'prefix size')
    tag=0
    if s._running is not None:
        need(s.round<64 and s._running.calls<=limit,'active prefix')
        tag=1
        for i,j,y in s._running.history:tag=2*tag+int(y)
    return (b<<(limit+1))+tag


def unrank(word,engine=None,limit=None):
    need(limit is None or type(limit) is int and 0<=limit<=10,'prefix size')
    need(type(word) is int and 0<=word<UPPER*(1 if limit is None else 1<<(limit+1)),'word')
    b,tag=(word,0) if limit is None else divmod(word,1<<(limit+1))
    value,private=divmod(b,2)
    t,index=divmod(value,len(P))
    n,h,length,x=split(t)
    s=PosteriorSelector(P[index],'bandit' if private else 'truth',engine=engine)
    s.round,s.misses,s.age,s.past=n,h,min(length,D),x&((1<<D)-1)
    s._rows=pair_rows(supports(x,length))
    if tag:
        need(n<64,'already terminal')
        s.begin()
        for bit in bin(tag)[3:]:s.observe(int(bit))
    need(rank(s,limit)==word,'canonical encoding')
    return s


def copy_test(s,limit=None):
    v=rank(s,limit)
    r=unrank(v,s.engine,limit)
    need(pack(s.snapshot())==pack(r.snapshot()) and
         (r._running is None or (r.plan==s.plan and r.next_query()==s.next_query())),'roundtrip')
    return r,v


def synthetic():
    rng=Random(19356671)
    tests=0
    for d in range(1,33):
        for rep in range(12):
            motif=[rng.randrange(2) for _ in range(d)] if rep else [1]+[0]*(d-1)
            x=0
            for n in range(1,65):
                x=(x<<1)|motif[(n-1)%d]
                bitset=supports(x,n)
                q=bitset.bit_length()
                if n<=32:t=(1<<n)-1+x
                else:t=SHORT+(n-33)*WIDTH+(1<<q)-2+(x&((1<<q)-1))
                need(split(t)==(n,0,n,x),'temporal roundtrip')
                tests+=1
    active=boundaries=resets=0
    engine=g.IntegerCheck()
    for i in range(32):
        s=PosteriorSelector(rng.choice(P),'bandit' if i%2 else 'truth',engine=engine)
        for t in range(65):
            s,w=copy_test(s)
            boundaries+=1
            if t==64:break
            s.begin()
            shift=(t%7 in (0,1,2)) if i<16 else bool(rng.randrange(2))
            target=s.parent if shift else s.parent[1:]+s.parent[:1]
            flip=rng.randrange(29) if s.mode=='bandit' else 0
            k=0
            while True:
                if k<=10:
                    s,_=copy_test(s,10)
                    active+=1
                q=s.next_query()
                if q is None:break
                a,b=q
                k+=1
                s.observe((target[a]==b)^(k==flip))
            item=s.finish()
            need(item['child']==target,'trial')
            resets+=item['reset']
    bad=0
    for code in (-1,False,UPPER,1<<63,0.0):
        try:unrank(code,engine)
        except ValueError:bad+=1
    need(bad==5,'invalid words')
    return dict(history_checks=tests,boundary_replays=boundaries,active_replays=active,
        rejected=bad,resets=resets,temporal_capacity=H,reachable_at_least=LOWER,
        code_limit=UPPER,minimum_boundary_width=52,including_four_bits_width=(UPPER*32-1).bit_length(),
        including_ten_bits_width=(UPPER*2048-1).bit_length(),application=False)


def evidence(file):
    # Only after all eight lanes have finished, replay each observed strategy path.
    import av_app_cases as env
    from local_edit import rows_for
    loaded=json.loads(file.read_bytes())
    engine=g.h.CarryAssembly()
    out=[]
    for i,(k,mode) in enumerate(env.names()):
        initial,trials=env.schedule(k,mode)
        model=PosteriorSelector(initial,mode,engine=engine)
        words=[]
        prefixes=[]
        observed=[]
        for n in range(65):
            model,w=copy_test(model)
            words.append(w)
            if n==64:break
            truth,clock=trials[n]
            before=model.parent
            arm=model.begin()
            seen=[]
            while (q:=model.next_query()) is not None:
                j,p=q
                obs=int((truth[j]==p)^(len(seen)+1==clock[arm]))
                model.observe(obs)
                seen.append([j,p,obs])
                if len(seen)==4:
                    model,w=copy_test(model,4)
                    prefixes.append(w)
            r=model.finish()
            need(model.parent==truth,'decoded child')
            observed.append(dict(arm=arm,cost=len(seen),observed_flip=r['observed_flip'],
               queries=sha256(bytes(x for row in seen for x in row)).hexdigest(),
               old=env.pin(rows_for(before)),child=env.pin(rows_for(model.parent)),
               row_changes=sum(a!=b for a,b in zip(before,model.parent)),vote_writes=r['writes'],
               gate=env.pin(model.hia_rows())))
        need(env.pin(observed)==loaded['reference']['experiments'][i]['observed']['posterior']['stable'],
             'application stream')
        need(len(prefixes)==64 and len(words)==65,'coverage')
        out.append(dict(family=env.FAMILIES[k],mode=mode,boundaries=len(words),resumed=len(prefixes),
            word_digest=sha256(b''.join(w.to_bytes(8,'big',signed=True) for w in words)).hexdigest(),
            prefix_digest=sha256(b''.join(w.to_bytes(8,'big',signed=True) for w in prefixes)).hexdigest(),
            last=words[-1],stream=env.pin(observed),queries=sum(r['cost'] for r in observed)))
    if 'checkpoint_digests' in loaded:
        need([r['word_digest'] for r in out]==loaded['checkpoint_digests'],'physical words')
    return dict(lanes=out,hias=engine.calls,boundaries=sum(r['boundaries'] for r in out),
       queries=sum(x['queries'] for x in out),application_replayed=False)


if __name__=='__main__':
    data=synthetic() if len(sys.argv)==2 else evidence(Path(sys.argv[2]))
    print(json.dumps(data,indent=1,sort_keys=True))

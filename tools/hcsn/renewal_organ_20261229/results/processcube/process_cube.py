"""Complete finite-cube audit. No execution of the original search. Two pinned summaries only."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import permutations,product
import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import process_guard as guard
import process_overlap as overlap

TRAIN='efd85681e49eeded8de16c3b5e2a78df3b25e1416a036a829311f44c5b057dce'
PROBE='8d51c22aebd35f2367db795470a81dbf29f821fc1f780cecca1e6246827438ba'
def load(path,pin):
    b=path.read_bytes()
    if sha256(b).hexdigest()!=pin:raise ValueError('fingerprint')
    return json.loads(b)

BITS=('memory','pronoun','role','change','backfill')
ROLES=('delay','refer','alternate','change','prior','inert')
METRICS=('post','endpoint','start','location','same_type','trajectory','all_events','changed_post','change_event')
NATURAL=(*METRICS,'gain','loss','stable_post','stable_event','absent','unknown')
raw=range(64)
cube=range(32)
def effective(m):return (m>>1&30)+int(m&3==3)
def canonical(q):return ((q&30)<<1)+3*(q&1)
A=[canonical(q)for q in cube]

def mobius(y):
    t=list(y)
    n=len(t)
    for i in range(n.bit_length()-1):
        for m in range(n):
            if m>>i&1:t[m]-=t[m^(1<<i)]
    assert all(y[m]==sum(t[v]for v in range(n)if v&m==v)for m in range(n))
    deg=max([0]+[i.bit_count()for i,a in enumerate(t)if a])
    return dict(degree=deg,nonconstant=sum(a!=0 for a in t[1:]),
                terms=[[i,a]for i,a in enumerate(t)if a])

def sym(y):
    """All signed Hamming-cube isometries preserving the scalar or ordered vector."""
    n=len(y)
    shifts=[a for a in range(n) if y[0]==y[a]]
    hits=[]
    for perm in permutations(range(n.bit_length()-1)):
        for s in shifts:
            if any(y[1<<j]!=y[s^(1<<i)]for j,i in enumerate(perm)):continue
            def action(m):
                return s^sum(1<<i for j,i in enumerate(perm)if m>>j&1)
            if all(y[m]==y[action(m)]for m in range(n)):hits.append((s,perm))
    return dict(total=len(hits),translated=sum(bool(s)for s,_ in hits),
                sample=hits[:2])

def pareto(masks,score):
    points={m:score(m) for m in masks}
    def dominates(x,y):return x!=y and all(a>=b for a,b in zip(x,y,strict=True))
    return [m for m,x in points.items()if not any(dominates(y,x) for y in points.values())]

def increments(y,bits):
    n=len(y)
    out={}
    for j,name in enumerate(bits):
        ds=[y[q|1<<j]-y[q]for q in range(n)if not(q>>j&1)]
        out[name]=dict(low=min(ds),high=max(ds),pos=sum(v>0 for v in ds),
                       zero=ds.count(0),neg=sum(v<0 for v in ds))
    return out
def trend(pairs,merit,post):
    out=Counter()
    for i,j in pairs:
        if merit[i]==merit[j]:
            out['ties']+=1
            out['ties_post_diff']+=post[i]!=post[j]
        else:
            if merit[i]>merit[j]:i,j=j,i
            out['better_probe']+=1
            out['up' if post[j]>post[i] else 'down' if post[j]<post[i] else 'flat']+=1
    return out

def profile(train,probes):
    T=train['masks']
    S=probes['trials']
    assert len(T)==len(S)==64 and train['labels']==9904 and train['inputs']==1439
    assert train['self']==probes['winner']['sha'] and probes['labels']==0 and probes['contrasts']==480
    assert len(set(z['sha']for z in S))==64
    assert probes['rollback']==S[0]['sha'] and probes['winner']==S[63]
    for i,(t,s)in enumerate(zip(T,S,strict=True)):
        assert i==t['mask']==s['mask'] and not s['lost']
        q=effective(i)
        flags=[q>>j&1 for j in range(5)]
        err=[80*(1-z)for z in flags]+[0]
        assert [s['errors'][k]for k in ROLES]==err
        assert t['cost']==s['cost']==sum(err)+i.bit_count()
        assert t['n']==train['labels'] and t['gain']-t['loss']==t['post']-T[0]['post']
        assert sum(v for k,v in t.items()if k.startswith('typed_'))==t['n']
        assert t['post']==t['typed_-_-']+t['typed_?_?']+t['location']
        t['absent']=t['typed_-_-']
        t['unknown']=t['typed_?_?']
        t['stable_post']=t['post']-t['changed_post']
        t['stable_event']=t['all_events']-t['change_event']
        t['errors']=sum(err)
        t['bits']=i.bit_count()
    assert len({tuple(t[k]for k in NATURAL)for t in T})==32
    for m in raw:
        base=T[canonical(effective(m))]
        assert all(T[m][k]==v for k,v in base.items()if k not in ('mask','cost','bits'))
    return T,S

def envelope(lines):
    """Closed optimal intervals for a*weight+b over weight>=0."""
    out=[]
    for m,(a,b) in lines.items():
        lo=Fraction()
        hi=None
        ok=True
        for c,d in lines.values():
            if a==c:
                if b<d:ok=False
            elif a>c:lo=max(lo,Fraction(d-b,a-c))
            else:
                r=Fraction(d-b,a-c)
                hi=min(hi,r)if hi is not None else r
        if ok and (hi is None or lo<=hi):out.append([m,str(lo),str(hi)if hi is not None else 'inf'])
    return sorted(out,key=lambda r:Fraction(r[1]))
def degreport(y):
    r=mobius(y)
    q=mobius([y[m] for m in A])
    return dict(raw_order=r['degree'],effective_order=q['degree'],
                raw_nonconstant=r['nonconstant'],effective_nonconstant=q['nonconstant'])
def extrema(vals,indices):
    v=max(vals[i]for i in indices)
    return [v,[i for i in indices if vals[i]==v]]

def run(trainpath,probepath):
    if not __debug__:raise RuntimeError('run without -O')
    train,probes=load(trainpath,TRAIN),load(probepath,PROBE)
    T,S=profile(train,probes)
    post=[t['post'] for t in T]
    err=[t['errors']for t in T]
    cost=[t['cost']for t in T]
    ev=[tuple(s['errors'][r]for r in ROLES)for s in S]
    transforms={k:[t[k]for t in T]for k in (*NATURAL,'errors','cost')}
    transforms['error_vector']=ev
    syms={k:dict(raw=sym(y),effective=sym([y[m]for m in A]))
          for k,y in transforms.items()if k in ('post','cost','errors','error_vector')}
    deg={k:degreport(y)for k,y in transforms.items()if k!='error_vector'}
    # C = E + raw flip count, exactly. E ignores the otherwise silent r/k toggles.
    assert mobius(cost)['terms']==[[0,400],[1,1],[2,1],[3,-80],[4,-79],[8,-79],[16,-79],[32,-79]]
    assert deg['post']['effective_order']==4 and deg['post']['raw_order']==5
    postq=[post[m]for m in A]
    signs=increments(postq,BITS)
    assert all(signs[i]['low']>0 for i in ('role','change'))
    assert all(signs[i]['high']<0 for i in ('memory','backfill'))
    assert signs['pronoun']['high']==0
    # Minimality witness: every proper vertex is needed to interpolate 11111 at degree <=4.
    # δ_m has full coefficient (-1)^(5-|m|). A suitable ±δ_31 cancels it.
    for v in range(31):
        y=[int(i==v)-(-1)**(5-v.bit_count())*int(i==31) for i in cube]
        assert mobius(y)['degree']<=4 and abs(y[31])==1 and y[v]==1
    cover=[(A[q],A[q|1<<j])for q in cube for j in range(5)if not(q>>j&1)]
    allup=[(i,j)for i,j in product(A,A)if i!=j and i|j==j]
    rawedge=[(m,m|1<<j)for m in raw for j in range(6)if not(m>>j&1)]
    strict=[(i,j)for i,j in rawedge if cost[j]<cost[i]]
    antitone=trend(cover,[-e for e in err],post)
    assert antitone==dict(better_probe=80,up=32,down=44,flat=4)
    greedy=[0]
    while True:
        n=[j for i,j in strict if i==greedy[-1]]
        if not n:break
        greedy.append(min(n,key=lambda m:(cost[m],m)))
    assert greedy==probes['greedy']
    paths=Counter()
    for order in permutations(range(5)):
        q=0
        rises,falls=0,0
        for j in order:
            r=q|1<<j
            rises+=postq[r]>postq[q]
            falls+=postq[r]<postq[q]
            q=r
        paths[f'{rises}+/{falls}-/{5-rises-falls}=']+=1
    paid=dict(self_effort=pareto(raw,lambda m:(-err[m],-m.bit_count())),
          probe_roles_effort=pareto(raw,lambda m:tuple(-x for x in ev[m])+(-m.bit_count(),)),
          natural_metrics=pareto(A,lambda m:tuple(T[m][k]for k in METRICS)),
          post_vs_probe_cost=pareto(raw,lambda m:(post[m],-cost[m])),
          post_vs_probe_misses=pareto(A,lambda m:(post[m],-err[m])),
          post_vs_flips=pareto(raw,lambda m:(post[m],-m.bit_count())),
          gain_vs_loss=pareto(A,lambda m:(T[m]['gain'],-T[m]['loss'])),
          stable_vs_changed=pareto(A,lambda m:(T[m]['stable_post'],T[m]['changed_post'])),
          post_endpoint_trajectory=pareto(A,lambda m:(post[m],T[m]['endpoint'],T[m]['trajectory'])),
          post_vs_location=pareto(A,lambda m:(post[m],T[m]['location'])))
    results=[]
    for m in A:
        x=T[m]
        delta={k:x[k]-T[0][k] for k in (*NATURAL,'post')}
        assert not m or delta['stable_post']<0
        low,high=overlap.disagreement(T[0],x)
        assert x['gain']+x['loss']<=low<=high<=x['n']
        def robust(loss):
            u=x['gain']-loss*x['loss']
            # With b arbitrary replaced labeled rows, at most b gains can turn into losses.
            return dict(score=u,nonnegative_radius=None if u<0 else u//(1+loss)if m else x['n'])
        results.append(dict(mask=m,probe_misses=err[m],cost=cost[m],
                            delta=delta,disagreements_from_type_marginals=[low,high],
                            seed_change_bounds=[low,high] if m else [0,0],
                            uniform=robust(1),double_loss=robust(2)))
    fronts=dict(post_minus_probe_cost=envelope({m:(-cost[m],post[m])for m in A}),
            changed_over_stable=envelope({m:(T[m]['changed_post'],T[m]['stable_post'])for m in A}),
            gain_minus_lambda_loss=envelope({m:(-T[m]['loss'],T[m]['gain'])for m in A}))
    assert probes['seed']==S[0] and probes['greedy_final']==S[60]
    return dict(training=TRAIN,probes=PROBE,inputs=train['inputs'],labels=train['labels'],
            candidate_probes=probes['contrasts'],classes=len(A),raw=64,
            canonical_masks=A,greedy=greedy,chain_counts=paths,orders=deg,
            peak={k:extrema(transforms[k],A)for k in (*METRICS,'stable_post','stable_event')},
            geometry=syms,pareto=paid,upper_envelopes=fronts,post_polynomial=mobius(post),
            edges=dict(effective=antitone,raw_cost_descents=trend(strict,[-x for x in cost],post),
               strict_effective_subset=trend(allup,[-e for e in err],post),
               all_equal_or_comparable_cost=trend([(i,j)for i in A for j in A if i<j],[-x for x in cost],post)),
            signed_marginals=signs,natural_change=results,
            validation=dict(interpolation_witnesses=31,overlap=overlap.exhaustive(),guard=guard.design()),
            scripts={k:sha256((HERE/k).read_bytes()).hexdigest()for k in (
                'process_guard.py','process_overlap.py','process_cube.py')})
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))

"""Minimal additional read-only queries to reconstruct trajectories after deleting historical exposures.
No historical result is assumed available when it was not called by the behavior policy."""
from peers import *
from fractions import Fraction
def trans(pair,a):
    fetch={a};success=pair[a][0] is not None
    if not success:fetch.add(1-a)
    winner=a if success or pair[1-a][0] is None else 1-a
    return winner,fetch
def exact(P):
    T=len(P)
    logged=[];a=0
    for pair in P:
        a,obs=trans(pair,a);logged.append(obs)
    # DP counts all prefixes reaching state a having removed exactly d episodes.
    paths=Counter({(0,0):1})
    total=Counter({(0,0,0):1})
    need={};when=[]
    for t,pair in enumerate(P):
        nxt=Counter();future=Counter()
        for (a,d),freq in paths.items():
            w,obs=trans(pair,a)
            for arm in obs-logged[t]:
                need[t,arm]=min(d,need.get((t,arm),T+1))
            nxt[w,d]+=freq
            nxt[a,d+1]+=freq
        for (a,d,c),freq in total.items():
            w,obs=trans(pair,a)
            future[w,d,c+len(obs-logged[t])]+=freq
            future[a,d+1,c]+=freq
        paths=nxt;total=future
        assert sum(paths.values())==2**(t+1)
    dist=Counter()
    for (a,d,c),freq in total.items():dist[d,c]+=freq
    for d in range(T+1):assert sum(v for (b,k),v in dist.items()if b==d)==math.comb(T,d)
    assert not any(d==0 for d in need.values())
    return logged,need,dist
def brute(P,log):
    dist=Counter();need={}
    for z in range(1<<len(P)):
        a=0;cost=0;deleted=z.bit_count()
        for i,p in enumerate(P):
            if z>>i&1:continue
            a,J=trans(p,a)
            for k in J-log[i]:
                need[i,k]=min(deleted,need.get((i,k),99));cost+=1
        dist[deleted,cost]+=1
    return need,dist
def run():
    inv,c=load_inventory()
    gold=dict(panel(inv,c,'test')+panel(inv,c,'test_future'))
    pairs=sorted(set(r[:2] for r in gold))
    need=Counter();dist=Counter();baseline=0;hist=Counter()
    for i,key in enumerate(pairs):
        P=[gold[key+('2024-05-'+str(day),)] for day in range(16,30)]
        log,lookup,total=exact(P)
        b=brute(P,log)
        assert b==(lookup,total)
        baseline+=sum(map(len,log));need.update(lookup.values());dist.update(total);hist[len(lookup)]+=1
    n=len(pairs);T=14
    sealed=json.loads((D/'peers_result.json').read_text())
    assert baseline==sealed['summary']['all']['calls']
    assert sum(k*c for (d,k),c in dist.items()if d==1)==sum(z['missing_logged'] for z in sealed['withdrawal'])
    curves={}
    for j in range(T+1):
        nm=n*math.comb(T,j)
        miss=sum(c for (d,k),c in dist.items()if d==j and k>0)
        extra=sum(k*c for (d,k),c in dist.items()if d==j)
        curves[j]={'required_union':sum(v for k,v in need.items() if k<=j),
                   'missing_masks':miss,'all_masks':nm,'expected_calls_per_67_routes':extra/math.comb(T,j)}
    out=dict(coverage=curves,active_calls=baseline,exhaustive=2*n*T,per_route=hist,
        total_checked=n*(1<<T),min_revoke_count=need)
    print(baseline,out['exhaustive'],out['total_checked'],need,hist,[curves[k]for k in [1,2,7,14]])
    (D/'replay.json').write_text(json.dumps(out,indent=1,sort_keys=True)+'\n')
if __name__=='__main__':run()

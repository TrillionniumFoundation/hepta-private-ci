"""Held-out integration and mixed-tail audit. Imported after decisions have been bound."""
from scene import (ARMS,HERE,F,pack,digest,first,estimate,integrate,OWN,b,MODEL,context,np,json,
                   Counter,defaultdict,sha256,E6)
import gzip,math

Q=1<<96
def independent():
    path=next(q for q in HERE.parents if (q/'research/wsp_root_policy_edit_20261222_a467').is_dir())
    raw=(path/'research/wsp_root_policy_edit_20261222_a467/confirmation_models/e6.json.gz').read_bytes()
    assert sha256(raw).hexdigest()==E6
    return context.load_independent(json.loads(gzip.decompress(raw))['nominal_raw'],31)
def round_pmf(d):
    masses=Counter()
    for k,p in d:
        assert -3<=k[0]<=3 and 1<=k[1]<=7
        masses[k]=(p.numerator*Q)//p.denominator
    delta=Q-sum(masses.values())
    assert 0<=delta<len(d)<=54
    masses[d[0][0]]+=delta
    assert sum(masses.values())==Q
    return masses
def summary(m,n):
    d=b.dist((k,F(z,Q*n)) for k,z in m.items())
    assert all(abs(r)<=3 for (r,_),_ in d)
    return dict(mean=float(b.mean(d)),calls=float(b.calls(d)),cvar=float(b.tail(d)),
        J=float(b.utility(d)),hit=float(b.expect(d,lambda r,j:F(int(r>0)))))
def encode(d):return [[str(x),n,str(p)] for (x,n),p in d]

def proof(old,new,t0,t1,keys,rad):
    e=F(0);maximum=F(0);actual=F(0)
    for k in keys:
        a0,c0=t0[0][k],t0[1][k]
        a1,c1=t1[0][k],t1[1][k]
        assert set(dict(a0))==set(dict(a1)) and set(dict(c0))==set(dict(c1))
        delta=max(b.tv(a0,a1),b.tv(c0,c1))
        g=b.terms(a0,c0,(rad,))[rad][0]
        maximum=max(maximum,delta)
        assert g>0
        e+=g*t1[3][k]
        if delta<=rad:assert b.terms(a1,c1,(F(0),))[F(0)][0]>=g
    if maximum<=rad:assert b.utility(new)-b.utility(old)>=e
    return maximum,e
def audit(rows,plans):
    n=len(rows);blocks=16
    assert n%blocks==0 and n==len(plans)
    law=independent()
    hist={label:{arm:[Counter() for _ in range(blocks)] for arm in ARMS} for label in ('own','independent')}
    signs={label:defaultdict(Counter) for label in hist}
    check=defaultdict(Counter)
    witnesses={}
    pairs={'fosd':F(0),'nominal':F(0),'tv01':F(1,100),'tv05':F(1,20)}
    lo={k:[] for k in pairs}
    for i,(p,record) in enumerate(zip(rows,plans,strict=True)):
        assert digest(p)==record['world']
        nodes=first(p)
        original=integrate(p,nodes,OWN)
        shifted=integrate(p,nodes,law)
        plans0={arm:tuple(tuple(map(tuple,z)) for z in v) for arm,v in record['plans'].items()}
        v0={}
        for label,tab in [('own',original),('independent',shifted)]:
            entries={}
            for k in set(plans0.values()):
                d=estimate(k,tab)
                # All paths submit a binary label. Net return retains sign of correctness.
                assert all(r!=0 and abs(r)<=2 for (r,_),_ in d)
                assert all(0<=nodes[key][-1]<1 for key in nodes)
                entries[k]=(d,b.utility(d),round_pmf(d))
            for arm,k in plans0.items():
                a,v,m=entries[k];diff=v-entries[()][1]
                hist[label][arm][i*blocks//n].update(m)
                signs[label][arm]['up' if diff>0 else 'down' if diff<0 else 'same']+=1
                if arm not in ('original','immediate','mean') and label=='own':
                    assert (diff>0 if k else not diff)
            v0[label]=entries
        for arm,rad in pairs.items():
            keys=plans0[arm]
            if not keys:
                lo[arm].append(0.)
                continue
            stats=check[arm]
            low=sum(original[3][k]*b.terms(original[0][k],original[1][k],(rad,))[rad][0] for k in keys)
            assert low>0 and v0['own'][keys][1]-v0['own'][()][1]>=low
            lo[arm].append(float(low))
            a=v0['independent']
            maximum,bound=proof(a[()][0],a[keys][0],original,shifted,keys,rad)
            delta=a[keys][1]-a[()][1]
            stats['active']+=1
            stats['within']+=int(maximum<=rad)
            stats['max_tv']=max(stats['max_tv'],float(maximum))
            stats['outside_negative']+=int(delta<0 and maximum>rad)
            stats['worst_change']=min(stats['worst_change'],float(delta))
            for tag,condition in [('first',True),('loss',delta<0),('new',any(not b.fosd(original[0][k],original[1][k]) for k in keys))]:
                title=arm+'_'+tag
                if not condition or title in witnesses:continue
                witnesses[title]=dict(index=i,world=digest(p),stops=keys,own_gain=str(v0['own'][keys][1]-v0['own'][()][1]),
                      own_lower=str(low),independent_gain=str(delta),max_tv=str(maximum),rad=str(rad),
                      own_pmf=[encode(v0['own'][k][0]) for k in [(),keys]],
                      independent_pmf=[encode(a[k][0]) for k in [(),keys]])
    outputs={}
    for label,arms in hist.items():
        byarm={}
        for arm,values in arms.items():
            total=sum(values,Counter())
            assert sum(total.values())==Q*n
            v=summary(total,n)
            leave=[summary(total-u,n-n//blocks)['J'] for u in values]
            v.update(leave=leave,paired=signs[label][arm])
            byarm[arm]=v
        base=byarm['original']
        for arm,v in byarm.items():
            v['delta']=v['J']-base['J']
            v['delta_omit']=[x-y for x,y in zip(v['leave'],base['leave'])]
            if label=='own' and arm in pairs:assert v['delta']+1.e-13>=sum(lo[arm])/n
        for v in byarm.values():del v['leave']
        outputs[label]=byarm
    return dict(coverage=check,results=outputs,blocks=blocks,own_policy_lower={k:math.fsum(v)/n for k,v in lo.items()},
         quantization=dict(Q=Q,per_policy_J_bound=str(F(54*37,Q)),before_display=True)),witnesses

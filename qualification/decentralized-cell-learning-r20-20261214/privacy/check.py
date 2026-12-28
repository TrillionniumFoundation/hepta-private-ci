"""Exact finite audits of add/drop neighbours and the voting protocol; public fixtures only."""
from evidence import *
from run import reference,exact,N,FAMILY
import sys
if not __debug__:raise RuntimeError('enable assertions')

def adjacent(p,q,a):
    assert 0<=p<=1 and 0<=q<=1
    for x,y in [(p,q),(1-p,1-q)]:
        assert a*y<=x and a*x<=y

def exhaustive():
    # For an inactive slot, adding one vote can only change that slot from 0 to -1 or +1.
    vectors=list(product((-1,0,1),repeat=SLOTS))
    edges=[]
    for x in vectors:
        for i in range(SLOTS):
            if x[i]==0:
                for z in (-1,1):edges.append((x,x[:i]+(z,)+x[i+1:]))
    assert len(vectors)==81 and len(edges)==216
    for d in DEN:
        a=odds(d)
        for z in (-1,1):adjacent(prob(z,a),F(1,2),a)
        # Enumerate all randomized local public bit strings independently.
        local={}
        for v in vectors:
            total=F(0)
            for b in product((0,1),repeat=SLOTS):
                p=math.prod(prob(x,a) if y else 1-prob(x,a) for x,y in zip(v,b))
                total+=p*(int(sum(b)>2)+F(sum(b)==2,2))
            assert total==local_probability(v,a)
            local[v]=total
        for x,y in edges:
            adjacent(local[x],local[y],a)
            adjacent(prob(sum(x),a),prob(sum(y),a),a)
        for periods in [1,2,4,8,16,32,64]:
            plan=Schedule(d,periods)
            b,level=plan.a,plan.level
            assert b**periods==a and level*periods==ALPHA
            h=threshold(b,level)
            assert tail(h,b)<=level<tail(h-1,b)
            for s in range(-4,5):
                assert prob(s,b)==(tail(1-s,b)+tail(-s,b))/2
                p=power(s,b,level)
                if s<=0:assert p<=level
                else:
                    assert p>=tail(h-s,b)
                    prev=power(s-1,b,level)
                    assert b*p==prev or b*(1-prev)==1-p
                if s<4:
                    adjacent(p,power(s+1,b,level),b)
                    adjacent(tail(h-s,b),tail(h-s-1,b),b)
    return len(edges)

def schedule():
    import evidence
    seen=[]
    orig=evidence.coin
    try:
        def fake(p):
            seen.append(p)
            return 0
        evidence.coin=fake
        f=Schedule(64,2)
        v=(-1,1,1,1)
        assert f.publish(0,v)==0
        f.exit(1)
        assert f.publish(0,v)==0 and f.publish(1,v)==0
        assert seen==[power(z,f.a,f.level) for z in (2,1)]
        try:f.publish(2,v)
        except ValueError:pass
        else:raise AssertionError('budget exhausted')
        assert len(seen)==2
    finally:evidence.coin=orig

def archive():
    pub=Public()
    c,j=load()
    validate(c)
    reference(pub,c,j)
    u=json.loads((D/'results.json').read_bytes())
    assert u['family']==FAMILY and u['n']==N and u['votes']==[-1,1,1,1]==pub.votes(c).tolist()
    assert pub.rules.tolist()==u['rules'] and pub.test(pub.rules).tolist()==u['pay']
    assert json.loads(json.dumps(curve()))==json.loads((D/'evidence.json').read_bytes())
    for d,row in u['protocols'].items():
        for drop,v in row['trials'].items():
            a=c.copy()
            if int(drop)>=0:a[int(drop)]=0
            expected=exact(pub.votes(a),int(d),pub.test(pub.rules))
            assert expected=={k:v[k] for k in expected}
    if '--replay' in sys.argv:
        from run import run
        assert json.loads(json.dumps(run()))==u

if __name__=='__main__':
    archive()
    schedule()
    print('checked',exhaustive(),'add/drop vote edges, all randomized bit strings, 21 budgets, exit and replay')

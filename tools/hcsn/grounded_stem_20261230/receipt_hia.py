"""HIA V9 decision based on directly edited prototypes, with integer distance bounds."""
import math
from functools import lru_cache
import hia_draft as d
from hepta import hia_program as vm

Q=64
RAD=85*Q*Q
GAP=3*Q*Q
TOKENS='0123456789D?'
N=16
def ensure(cond,msg):
    if not cond:
        raise ValueError(msg)

def valid(table):
    ensure(len(table)==11 and all(len(p)==N and
           all(type(a) is int and 0<=a<=10 for a in p) for p in table),'prototypes')

def reference(x,table):
    valid(table)
    ensure(len(x)==N and all(type(a) is int and 0<=a<=11*Q for a in x),'features')
    dist=[sum((a-Q*b)**2 for a,b in zip(x,p,strict=True)) for p in table]
    i,j=sorted(range(len(dist)),key=dist.__getitem__)[:2]
    return (i if dist[i]<=RAD and dist[j]-dist[i]>=GAP else 11,dist[i],dist[j]-dist[i])

def radius(x,table,y):
    """Largest uniform integer perturbation certified by the exact box constraints, or -1."""
    i,cost,gap=reference(x,table)
    if i==11:
        return -1
    ensure(y==i,'predicted index')
    delta=[a-Q*b for a,b in zip(x,table[i],strict=True)]
    upper=2*11*Q
    for j,p in enumerate(table):
        if j==i:
            continue
        norm=sum(abs(a-b) for a,b in zip(p,table[i],strict=True))
        ensure(norm>0,'no tie')
        other=sum((a-Q*b)**2 for a,b in zip(x,p,strict=True))
        upper=min(upper,(other-cost-GAP)//(2*Q*norm))
    def ok(t):
        return sum((abs(a)+t)**2 for a in delta)<=RAD
    lo,hi=0,upper+1
    while lo+1<hi:
        k=(lo+hi)//2
        if ok(k):
            lo=k
        else:
            hi=k
    return lo

@lru_cache(8)
def compile_glyph(table):
    valid(table)
    params=[d._typed('feature'+str(j)) for j in range(N)]
    args=[v['name'] for v in params]
    b=d._Builder()
    good=b.all(*(b.range_ok(x,11*Q) for x in args))
    entry=dict(id='entry',params=params,ops=b.ops,term={'op':'branch','cond':good,
            'then':dict(target='go',args=args),'else':dict(target='bad',args=[])})
    b=d._Builder('t')
    k,sel=b.k,b.mux
    sub=lambda x,y:b.emit('int.sub.checked',x,y)
    lt=lambda x,y:b.emit('compare.lt',x,y)
    mul=lambda x,y:b.emit('int.mul.checked',x,y)
    fields=['x'+str(j) for j in range(N)]
    best=runner=k(1+N*(11*Q)**2)
    token=k(11)
    for i,p in enumerate(table):
        cost=k(0)
        for x,m in zip(fields,p,strict=True):
            delta=sub(x,k(Q*m))
            cost=b.add(cost,mul(delta,delta))
        new=lt(cost,best)
        runner=sel(new,best,sel(lt(cost,runner),cost,runner))
        best=sel(new,cost,best)
        token=sel(new,k(i),token)
    gap=sub(runner,best)
    accept=b.all(b.emit('compare.ge',k(RAD),best),b.emit('compare.ge',gap,k(GAP)))
    y=sel(accept,token,k(11))
    body=dict(id='go',params=list(map(d._typed,fields)),ops=b.ops,
              term=dict(op='ret',values=[y,best,gap]))
    bad=dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))
    fn=dict(name='glyph',params=params,returns=['i64']*3,effects=['trap'],entry='entry',
            blocks=[entry,body,bad])
    return vm.verify_program(dict(schema=vm.SCHEMA_V9,module='optic',exports=['glyph'],functions=[fn]))

def run(x,table):
    result=d._execute(compile_glyph(table),'glyph',list(x))
    y=tuple(result['values'])
    ensure(y==reference(x,table),'HIA drift')
    return y,result['steps']

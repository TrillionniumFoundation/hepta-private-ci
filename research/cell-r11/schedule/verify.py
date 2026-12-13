"""Delay selection on instantaneous signal edges only. Explicitly model initial records."""
import json,importlib.util,hashlib,itertools,random,tempfile,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
# Modes 1=current tick, 2=delayable within an explicit contract, 3=previous tick.
def plan(n,edges):
    if not 1<=n<=7 or any(not(0<=u<n and 0<=v<n and 1<=m<=3 and 0<=c<=65535) for u,v,m,c in edges):
        raise ValueError('bad contract')
    ready=[0]*n;flex=[[]for _ in range(n)]
    for u,v,m,c in edges:
        if m==1:ready[v]|=1<<u
        if m==2:flex[v].append((u,c))
    dp={0:(0,())}
    for mask in range(1<<n):
        if mask not in dp:continue
        value,seq=dp[mask]
        for v in range(n):
            if (mask>>v)&1 or ready[v]&~mask:continue
            nv=value+sum(c for u,c in flex[v] if not (mask>>u)&1)
            dest=mask|1<<v
            cand=nv,seq+(v,)
            if dest not in dp or cand<dp[dest]:dp[dest]=cand
    return dp.get((1<<n)-1)
def ref(n,edges):
    best=None
    for order in itertools.permutations(range(n)):
        rank=[order.index(k)for k in range(n)]
        if any(rank[u]>=rank[v] for u,v,m,c in edges if m==1):continue
        cost=sum(c for u,v,m,c in edges if m==2 and rank[u]>=rank[v])
        if best is None or cost<best[0]:best=cost,order
    return best
def route(c,s,a,both,src,dst,mode,t,seen,epoch,producer):
    delayed=s(c('eq',mode,3),1,s(c('lt',src,dst),0,1))
    required=a('sub',t,delayed)
    allowed=both(c('eq',epoch,producer),c('eq',required,seen))
    hard_bad=both(c('eq',mode,1),c('ge',src,dst))
    return s(hard_bad,-1,s(allowed,delayed,-1))
def oracle(src,dst,mode,t,seen,epoch,producer):
    if producer!=epoch or mode==1 and src>=dst:return -1
    lag=int(mode==3 or src>=dst)
    return lag if t-seen==lag else -1
def testnative(tmp):
    path=HERE.parents[1]/'cell-r10/hia/kernel.py'
    assert hashlib.sha256(path.read_bytes()).hexdigest()=='17429e36a2ee4b43a617f55054ea5e1664e72113bda6f1e656f1c6f33662d426'
    spec=importlib.util.spec_from_file_location('kernel',path)
    k=importlib.util.module_from_spec(spec);spec.loader.exec_module(k)
    k.kernels.clear()
    k.port('route_age',dict(src=(0,6),dst=(0,6),mode=(1,3),t=(1,2**31-1),seen=(0,2**31-1),
                             epoch=(1,2**31-1),producer=(1,2**31-1)),False,route,oracle)
    op=k.build(tmp,tmp)['route_age']
    good=0
    for args in itertools.product(range(7),range(7),(1,2,3),(1,2,3,4,2**31-1),(0,1,2,3,4,2**31-2,2**31-1),(1,2,2**31-1),(1,2,2**31-1)):
        assert op(*args)==oracle(*args)
        good+=1
    return good
def test():
    valid=0
    for modes in itertools.product(range(4),repeat=9):
        edges=[(i//3,i%3,m,(i*5)%7)for i,m in enumerate(modes)if m]
        out=plan(3,edges)
        assert out==ref(3,edges)
        valid+=int(out is not None)
    rng=random.Random(20261213)
    for j in range(128):
        n=4+j%4
        es=[]
        for u,v in itertools.product(range(n),repeat=2):
            if rng.random()<.31:
                m=rng.choice([1,2,2,2,3]);es.append((u,v,m,rng.randint(0,65535)))
        assert plan(n,es)==ref(n,es)
    # Synthetic contract. A emits a proposal. Execution is a separate host effect.
    names='PMSDAVL'
    def make(m,item):
        return [(names.index(x),names.index(y),m,z)for x,y,z in item]
    hard=make(1,[('P','M',0),('P','S',0),('M','D',0),('S','D',0),('D','A',0),('A','V',0),('V','L',0)])
    flex=make(2,[('M','S',3),('S','M',2),('D','P',1),('V','D',2)])
    prior=make(3,[('L','P',0),('L','D',0),('L','M',0)])
    out=plan(7,hard+flex+prior)
    assert out==ref(7,hard+flex+prior)
    assert plan(7,hard+[(x,y,1,c) for x,y,m,c in flex]) is None
    cost,seq=out
    return dict(cases=4**9,feasible=valid,other=128,example_order=''.join(names[i]for i in seq),cost=cost,
                delayed=[names[u]+names[v]for u,v,m,c in flex+prior if m==3 or seq.index(u)>=seq.index(v)])
if __name__=='__main__':
    report=test()
    with tempfile.TemporaryDirectory()as root:
        tmp=Path(root)
        report['native_checks']=testnative(tmp)
        (tmp/'proof.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
        for name in ('proof.json','native.json','route_age.hepta'):
            data=(tmp/name).read_bytes()
            if '--generate' in sys.argv:(HERE/name).write_bytes(data)
            assert (HERE/name).read_bytes()==data
    print(report)

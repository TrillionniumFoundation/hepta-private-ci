"""Exhaustive verification through five vertices with independent path replay."""
import sys,json,copy
from pathlib import Path
from itertools import combinations
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_branch as m

def realize(n,edges):
    """An acyclic prior and one compatible global edit; one active write per case."""
    D={(3*i,'switch'):3*i+1 for i in range(n)}
    E={(3*i,'switch'):3*i+2 for i in range(n)}
    cases=[]
    for i in range(n):
        prev=[j for j in range(i) if (j,i) in edges]
        line=prev+[i];path=['switch']
        for j,k in zip(line,line[1:]):
            r=('bridge',k)
            D[3*j+1,r]=3*k
            path.extend((r,'switch'))
        k=(3*i,'switch')
        cases.append((3*line[0],tuple(path),{k:E[k]}))
    rows=[m.requirements(D,e,x,r) for x,r,e in cases]
    return D,cases,rows

def partitions(n):
    def go(v,limit):
        if len(v)==n:yield v;return
        for new in range(limit+1):
            yield from go(v+(new,),max(limit,new+1))
    return tuple(go((),0))

def exact(D,cases,colors):
    assignments={}
    for i,(_,_,e) in enumerate(cases):assignments.setdefault(colors[i],{}).update(e)
    for i,(src,path,e) in enumerate(cases):
        x=y=src
        for p in path:
            x=e.get((x,p),D.get((x,p)))
            y=assignments[colors[i]].get((y,p),D.get((y,p)))
            if x!=y:return False
            if x is None:break
    return True

def exhaustive():
    stats=dict(graphs=0,partitions=0,tree_proofs=0)
    for n in range(6):
        pairs=list(combinations(range(n),2))
        choices=partitions(n)
        for mask in range(1<<len(pairs)):
            edges={p for j,p in enumerate(pairs) if (mask>>j)&1}
            D,cases,rows=realize(n,edges)
            cert=m.solve(rows)
            m.verify(rows,json.loads(json.dumps(cert)))
            m.check(cert['edges']==len(edges),'edge count')
            best=n
            for colors in choices:
                valid=all(colors[i]!=colors[j] for i,j in edges)
                m.check(valid==exact(D,cases,colors),'partial assignment replay')
                if valid:best=min(best,len(set(colors)))
                stats['partitions']+=1
            m.check(best==cert['upper']==cert['lower'] and cert['optimal'],'minimum')
            stats['graphs']+=1
            stats['tree_proofs']+=int(cert['excluded'] is not None)
    return stats

def disprove(rows,cert):
    try:m.verify(rows,cert)
    except ValueError:return True
    raise ValueError('bad certificate accepted')

def special():
    cycle={(0,1),(1,2),(2,3),(3,4),(0,4)}
    D,cases,odd=realize(5,cycle)
    tiny=m.solve(odd,node_limit=0)
    m.check((tiny['lower'],tiny['upper'])==(2,3) and not tiny['optimal'],'not automatically exact')
    m.verify(odd,tiny)
    exact=m.solve(odd);m.verify(odd,exact)
    m.check(exact['lower']==3 and exact['excluded'],'odd cycle')
    forged=copy.deepcopy(exact)
    forged['excluded']['preorder'].pop()
    disprove(odd,forged)
    forged=copy.deepcopy(exact);forged['colors']=[0]*5
    disprove(odd,forged)
    forged=copy.deepcopy(exact);forged['clique']=[0,2]
    disprove(odd,forged)
    complete=realize(5,set(combinations(range(5),2)))[2]
    high=m.solve(complete);m.verify(complete,high)
    m.check(high['lower']==5 and len(m.graph(complete)[1])==2,'one-key bottleneck')
    edges=set(cycle)
    for i,j in cycle:
        edges.update(((i,j+5),(j,i+5)))
    edges.update((i+5,10) for i in range(5))
    test=realize(11,edges)[2]
    larger=m.solve(test)
    m.verify(test,larger)
    m.check(len(larger['clique'])==2 and larger['lower']==larger['upper']==4,'triangle-free')
    D={(0,'x'):1,(1,'y'):3,(2,'y'):3}
    a,reads=m.walk(D,{},0,('x','y'))
    b,moved=m.walk(D,{(0,'x'):2},0,('x','y'))
    m.check(a[-1]==b[-1] and a!=b and m.solve([reads,moved])['lower']==2,'rejoin')
    x,miss=m.walk(D,{},1,('absent','ignored'))
    m.check(x[-1] is None and miss=={(1,'absent'):None},'first gap')
    m.check(m.solve([miss,{(1,'absent'):4}])['lower']==2,'gap protected')
    m.check(m.solve([{}, {(1,'absent'):4}])['lower']==1,'unobserved')
    m.check(m.partition([miss,{(1,'absent'):4}],[0,1])['faithful'],'domains')
    # Incompatible unused writes can be ignored only for unconstrained trace-only projection.
    writes=[{(20,'unused'):9},{(20,'unused'):8}]
    weak=[m.requirements(D,e,0,('x',),False) for e in writes]
    strong=[m.requirements(D,e,0,('x',),True) for e in writes]
    m.check(m.solve(weak)['upper']==1 and m.solve(strong)['lower']==2,'projection')
    return dict(odd_cycle=exact,limited=tiny,complete=high,triangle_free=larger,
                rejected_forgeries=3,gap=True,rejoined_endpoint=True,unused=True)

if __name__=='__main__':
    print(json.dumps(dict(tiny=exhaustive(),checks=special()),sort_keys=True,separators=(',',':')))

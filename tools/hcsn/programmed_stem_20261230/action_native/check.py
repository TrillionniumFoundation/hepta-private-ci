"""Verify coverage counts, extrema and two integer moments without using the enumerator."""
from fractions import Fraction as Q
from pathlib import Path
import hashlib,json,math,sys
D=Path(__file__).resolve().parent
I=D.parent/'action_integer'
def check(x):
    if not x:raise ValueError('coverage invariant')
def h(b):return hashlib.sha256(b).hexdigest()
def intersect(w,limits,bias):
    n=math.prod(u+1 for u in limits)
    mean=bias+sum(Q(v*u,2) for v,u in zip(w,limits,strict=True))
    var=sum(Q(v*v*u*(u+2),12) for v,u in zip(w,limits,strict=True))
    low=bias+sum(min(v,0)*u for v,u in zip(w,limits,strict=True))
    high=bias+sum(max(v,0)*u for v,u in zip(w,limits,strict=True))
    return dict(items=n,sum=n*mean,sum2=n*(mean**2+var),low=low,high=high)
def combine(group):
    return {k:fun(x[k] for x in group) for k,fun in [('items',sum),('sum',sum),('sum2',sum),('low',min),('high',max)]}
def expected(block,spec):
    if block[0]=='w':
        row=spec[int(block[1])]
        return intersect(row['weights'],row['limits'],12289)
    w=spec[-1]['weights']
    caps=spec[-1]['limits']
    if block[0]=='p':
        ix=([0,1,2,3,4,5,6],[7,8,9,10,11,12,13])[int(block[1])]
        return intersect([w[i] for i in ix],[caps[i] for i in ix],12289)
    pairs=list(zip(w,caps))
    weights,limits=zip(*[(v,u) for v,u in pairs if u>1])
    bools=[v for v,u in pairs if u==1]
    def shift(m):return 12289+sum(v*((m>>j)&1) for j,v in enumerate(bools))
    return combine([intersect(weights,limits,shift(m)) for m in range(*map(int,block[1:].split('-')))])
def verify(c,result,all_cases):
    sources=json.loads((I/'CHECK.json').read_bytes())
    spec=json.loads((I/'bindings.json').read_bytes())
    check(h((I/'bindings.json').read_bytes())==sources['files']['bindings'])
    obj=json.loads(c.read_bytes())
    ledger=json.loads(result.read_bytes())
    rows=obj['receipts']
    src=[h((D/t).read_bytes()) for t in ('probe.py','DEPENDENCIES.json','enumerate.c','all.py')]
    check(obj['profile']==ledger['profile']==h(json.dumps([rows]+src,sort_keys=True,separators=(',',':')).encode()))
    for k in ('',*'abcdefxy'):
        known=sources['split_files' if k else 'files']
        for arm in ('base','shared'):
            row=rows[k+arm]
            check(row['core']==row['source']==known[k+arm] and row['workload']==known[k+'workload'])
    check(len(rows)==18 and sum(q['cases'] for q in rows.values())==2808)
    names=['p0','p1','w0','m0-1']
    if all_cases:names=['p0','p1']+['w'+str(i) for i in range(6)]+[f'm{i}-{i+32}' for i in range(0,1024,32)]
    blocks=ledger['blocks']
    check(set(names)==set(blocks))
    for k,v in blocks.items():check(expected(k,spec)==v)
    n=sum(v['items'] for k,v in blocks.items() if k[0]!='p')
    if all_cases:
        check(n==3936178176)
        z=spec[-1]
        check(intersect(z['weights'],z['limits'],12289)==combine([v for k,v in blocks.items() if k[0]=='m']))
    return dict(profile=obj['profile'],programs=len(rows),blocks=len(names),complete=all_cases,full_events=n,
                split_android=sum(blocks[k]['items'] for k in ('p0','p1')))
if __name__=='__main__':
    root=Path(sys.argv[1])
    check(sys.argv[2] in ('all','pilot'))
    print(json.dumps(verify(root/'compiler.json',root/'complete.json',sys.argv[2]=='all'),sort_keys=True))

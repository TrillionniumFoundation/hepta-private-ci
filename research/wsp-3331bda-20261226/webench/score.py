"""Replay pinned public grading functions after validating the public-input seal."""
import os
for name in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[name]='1'
import ast,sys,json,math,types
from fractions import Fraction
from pathlib import Path
from collections import Counter
import numpy as np
from ledger import HERE,SUFFIX,tests,sha,pack,seal,counted
from twins import arrays,compile_inputs,digest
SEAL='a785bcb9464da055a282828c29d9a11d7a030227f4c203a068656f6b9bcf37fe'
PINS=[('3a3f98b9c5eab0e125bb450d87cba45a32ef7fd76cc6a8982f49f760e6c0ff14',
       '848210f58665e431f51668732009e03f2d1e2387261f270d44cf7a1f45c1d3ee'),
      ('08f9713543205820a7165168f8ec69ac081b6861dddf7470dcd281f54155fe34',
       '1ea73eb1789b44a07364641da182e294a7f38a79af33305fdb748d6edb7aa6a1')]
def audited(src,identity,namespace):
    # Only the 4 reviewed files at these exact digests. No imports from the data tree.
    if not __debug__ or sha(src)!=identity:raise ValueError('unpinned evaluator')
    tree=ast.parse(src)
    tree.body=[n for n in tree.body if not isinstance(n,(ast.Import,ast.ImportFrom))]
    exec(compile(tree,identity,'exec'),namespace)
    return namespace
def official(p,v,a):
    s=(p/'tests/session.json').read_bytes();m=json.loads(s)
    assert sha((p/SUFFIX).read_bytes())==m['public_arrays_sha256']
    assert m['adapter']=='native' and m['instance'] in ['inst'+str(i) for i in range(8)]
    path=p/'tests/package/tests'
    loc=path/'runtime/webench5'
    t,f=PINS[v]
    family=audited((loc/'family.py').read_bytes(),f,dict(np=np,Fraction=Fraction))
    klass=audited((loc/'task.py').read_bytes(),t,dict(np=np,F=types.SimpleNamespace(**family)))['Task']
    raw=(path/'private'/(m['instance']+'.json')).read_bytes()
    d=json.loads(raw)
    # Supply the attributes used by grade() and diagnostics() without package imports.
    obj=klass.__new__(klass)
    obj.arrays=a; obj.damaged=sorted(map(int,d['damaged_units']))
    obj.original={k:np.array(d['original_'+k],float) for k in ['W1','b1']}
    obj.X=np.array(d['hidden_K'],float)/8
    assert obj.X.shape==(2048,a['W1'].shape[1]) and np.isfinite(obj.X).all()
    assert diff(a,obj.original)==obj.damaged and len(obj.damaged)==a['num_damaged'].item()
    return obj,sha(raw),sha(s)
def diff(a,b):
    return np.flatnonzero((a['W1']!=b['W1']).any(1)|(a['b1']!=b['b1'])).tolist()
def bag(a,v):
    return Counter((np.sign(s),tuple(Fraction(float(x))*Fraction(abs(float(s))) for x in w))
        for s,w in zip(v,np.column_stack([a['W1'],a['b1']]),strict=True))
def verify(obj,y):
    assert not obj.check(y)
    ok,m=obj.grade(y)
    assert m['valid'] and 'diagnostics_error' not in m
    out=obj.arrays['W2'][0]
    changed=diff(obj.arrays,y)
    # Alternate layout to cross-check the decision; numerical verdict comes from grade.
    def run(z):return out@np.maximum(z['W1']@obj.X.T+z['b1'][:,None],0)
    errors=np.abs(run(y)-run(obj.original))
    outside=len(set(changed)-set(obj.damaged))
    assert m['wrong_inputs']==int(sum(errors>1.e-6)) and m['undamaged_units_changed']==outside
    assert ok==(outside==0 and max(errors)<=1.e-6)
    return dict(ok=bool(ok),wrong=m['wrong_inputs'],outside=outside,maximum=m['maximum_error'],
       original_bytes=all(y[k].tobytes()==obj.original[k].tobytes() for k in y),
       original_numbers=not diff(obj.original,y),bag=bag(y,out)==bag(obj.original,out),
       gap=m.get('submission_invariance_gap_on_hidden_images'))
def record(p,q):
    raw=(p/SUFFIX).read_bytes()
    m,program=compile_inputs(raw)
    a=arrays(raw)
    version=int(q['version'][:2]);v=int(version>=5)
    obj,label,session=official(p,v,a)
    assert m['signature']['unique']
    picks=dict(zip(['norm','size'],m['controls'],strict=True))
    picks['direct']=m['answer']['direct']['rows']
    loc={k:len(set(ids)&set(obj.damaged)) for k,ids in picks.items()}
    program['none']={k:a[k] for k in ('W1','b1')}
    grades={k:verify(obj,b) for k,b in program.items()}
    ways=math.prod(math.factorial(c) for c in Counter(np.sign(a['W2'][0,obj.damaged])).values())
    return dict(variant=version,inputs=m['inputs'],evaluation=label,session=session,counted=counted(q),
      location=loc,slots=len(obj.damaged),permutations=ways,grades=grades)
def summary(rows):
    n=len(rows)
    res=dict(n=n,unique=len({r['inputs'] for r in rows}),hidden=n*2048,damaged=sum(r['slots'] for r in rows),
       min_permutations=min(r['permutations'] for r in rows),max_permutations=max(r['permutations'] for r in rows))
    res['location']={k:dict(exact=sum(r['location'][k]==r['slots'] for r in rows),
       correct=sum(r['location'][k] for r in rows)) for k in rows[0]['location']}
    res['grades']={}
    for arm in sorted(rows[0]['grades']):
        g=[r['grades'][arm] for r in rows]
        res['grades'][arm]={k:sum(x[k] for x in g) for k in ('ok','wrong','outside','original_bytes','original_numbers','bag')}
        res['grades'][arm].update(maxerr=max(x['maximum'] for x in g),
             maxgap=max((x['gap'] for x in g if x['gap'] is not None),default=None))
    return res
def score(root):
    if not __debug__:raise RuntimeError('checks required')
    raw=(HERE/'sealed.json').read_bytes()
    assert sha(raw)==SEAL and pack(seal(root))==raw
    rows=[record(p,q) for p,q in tests(root)]
    unique={}
    for r in rows:
        old=unique.setdefault(r['inputs'],r)
        for k in ['evaluation','location','slots','permutations']:assert old[k]==r[k]
        for k,v in r['grades'].items():
            assert all(v[a]==old['grades'][k][a] for a in v if a!='gap')
    groups=dict(all=rows,distinct=list(unique.values()),counted=[r for r in rows if r['counted']],
                initial=[r for r in rows if r['variant']<=4],revised=[r for r in rows if r['variant']>4])
    return dict(seal=SEAL,source=sha(Path(__file__).read_bytes()),records=sha(pack(rows)),pins=PINS,
        groups={k:summary(v) for k,v in groups.items()})
if __name__=='__main__':
    a=score(Path(sys.argv[1]))
    out=HERE/'report.json';raw=pack(a)
    if out.exists():assert out.read_bytes()==raw
    else:
        with out.open('xb') as f:f.write(raw)
    print(sha(raw));print(json.dumps(a['groups']['all']))

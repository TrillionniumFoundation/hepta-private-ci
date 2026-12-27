"""Check a fixed proposal from two rounded 7-vectors. No optimizer or score calls."""
from core import (np,F,g,S,BASE,TEST,TEST_SEED,LAWS,build,worlds,edit,plan,hash_trees,
                  meta,sys,json,HERE,digest,schedule,compiled)
from benchmark import fixed_margin,outward
from resolution import rounded,event,witness as contrary
from focus import deepen
from unittest.mock import patch

assert digest(HERE/'complete.json')=='fb0ccc69df723413adf6d3cdcaa04016d1ea65af339f61b059db58e8e609c15e'
CODES=((136,150,275,492,781,186,598),(166,156,138,442,251,646,981))


def cells(bits,codes):
    if type(bits)!=int or bits not in (9,10) or len(codes)!=2:
        raise ValueError('require two signatures')
    n=1<<bits
    for code in codes:
        if len(code)!=7 or any(type(i)!=int or not 0<i<n-1 for i in code):
            raise ValueError('invalid code')
    return (np.asarray(codes,dtype=np.int64)[:,:,None]+np.array([0,1]))/n


def check_events(lib,public,rows,ids,boxes):
    cases={}
    for j in ids:
        r=rows[j]
        cases[j]=(schedule(public[r.world]),json.loads(r.key),-r.sign)
    proofs={}
    for law,cell in zip(LAWS,boxes,strict=True):
        coef=rounded(cell.tobytes())
        pending={j:k for j,k in cases.items() if event(lib,coef,k)[0]<=0}
        if pending:
            examples=contrary(lib,cell,pending)
            if examples:
                return dict(accepted=False,reason='opposed',law=law,examples=examples)
    for law,cell in zip(LAWS,boxes,strict=True):
        proofs[law]={}
        for j,case in cases.items():
            fact=deepen(lib,case,cell)
            if not fact['proved']:
                return dict(accepted=False,reason='unproved',law=law,row=j)
            assert fact['minimum']>0
            proofs[law][j]=fact
    value=sum(2*rows[j].weight*min(proofs[k][j]['minimum'] for k in LAWS)/S
              for j in ids)/len(public)
    assert value>0
    return dict(accepted=True,unit=1/S,certificates=proofs,lower=outward(value),
                lower_exact=[value.numerator,value.denominator])


def accept(lib,data,delta,bits,codes):
    panel,rows,trees,baseline=data
    if not baseline:
        return dict(accepted=False,reason='unproved baseline')
    try:
        boxes=cells(bits,codes)
    except (ValueError,TypeError):
        return dict(accepted=False,reason='signatures')
    try:
        actor,receipt=edit(np.asarray(delta,dtype=float))
    except (ValueError,TypeError,OverflowError,AssertionError):
        return dict(accepted=False,reason='proposal')
    proposed=[plan(p,actor) for p in panel]
    if any(t.keys()!=u.keys() for t,u in zip(trees,proposed,strict=True)):
        return dict(accepted=False,reason='chronology')
    ids=[]
    for j,r in enumerate(rows):
        after=proposed[r.world][r.key]
        if after==r.original:
            continue
        if {after,r.original}!={4,5} or r.weight<=0:
            return dict(accepted=False,reason='action change',row=j)
        ids.append(j)
    if not ids:
        return dict(accepted=False,reason='no strict gain')
    result=check_events(lib,panel,rows,ids,boxes)
    if not result['accepted']:
        return result
    # Unlike the linear proof, compare all six action scores for each reached node.
    proof=fixed_margin(lib,panel,actor,proposed,receipt)
    if proof is None:
        return dict(accepted=False,reason='uncertain action')
    return dict(**result,rows=ids,worlds=sorted({rows[j].world for j in ids}),
                plans=hash_trees(panel,proposed),readback=receipt,actions=proof)


def run():
    finalist,=json.loads((HERE/'complete.json').read_bytes())['winners']
    calibration=json.loads((HERE/'benchmark.json').read_bytes())['panels']['1.0']['fit']
    a=finalist['direct']['delta']
    b=finalist['gradient']['delta']
    coarse=tuple(tuple(j//2 for j in row) for row in CODES)
    checks=dict(direct=(a,10,CODES),gradient=(b,10,CODES),
                missing=(a,10,CODES[:1]),shape=(a[:48],10,CODES),
                over=([1.]*49,10,CODES),zero=([0.]*49,10,CODES),
                transfer=(calibration['direct']['delta'],10,CODES),coarse=(a,9,coarse))
    assert 'nominal_raw' not in BASE and 'nominal_raw' not in g.BASE.artifact
    decode=g.codec.decode
    def safe(x):
        result=decode(x)
        if 'nominal_raw' in result:
            raise RuntimeError('private evaluation fields unavailable')
        return result
    with (patch.object(g.codec,'decode',safe),patch.object(g,'E6',None),
          patch.object(g.ex,'E6',None),patch.object(g,'eval_init',None),
          patch.object(g,'NOMINAL',None,create=True),patch.object(g.CTX,'Oracle',None),
          compiled(trap=True) as lib):
        panel=worlds(TEST_SEED,TEST,1.)
        # Empty signature bank. Do not derive any label from the caller's candidate IDs.
        rows,trees=build(lib,panel,{},{})
        assert all(not row.evidence for row in rows)
        baseline=fixed_margin(lib,panel,g.BASE,trees)
        assert baseline is not None
        print('baseline',baseline,file=sys.stderr,flush=True)
        results={}
        for name,args in checks.items():
            item=accept(lib,(panel,rows,trees,baseline),*args)
            print(name,item.get('reason',item.get('lower')),file=sys.stderr,flush=True)
            results[name]=item
    return dict(**meta('RELEASE.md','release.py','complete.json','benchmark.json',
                       'benchmark.py','resolution.py','focus.py','holdout.json','resolution.json'),
                baseline=baseline,codes=CODES,seed=TEST_SEED,n=TEST,items=results)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))

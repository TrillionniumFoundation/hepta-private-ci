"""Readout ceilings and constructive weights. All claims below checked by integer arithmetic."""
from pathlib import Path
from fractions import Fraction as F
import json,hashlib,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_frontier as f
import r5_tight as t
import r4_exact as r
import r5_ewma as e
R_H=[29017881,998569510,1430490,0,0,0,0,9308267]
R_E=[34013622,998091599,1908401,0,0,32138901,0,6795745]
A_H=[33591575,1000000000,1354572,0,0,0,0,13786359]
A_E=[34670962,1000000000,0,0,0,34810608,768357,7280132]
S=10**9
def prove():
    if not __debug__:raise ValueError('enable assertions')
    alpha=json.loads((HERE/'r4_affine.json').read_bytes())[0][1][0][0]
    out={}
    for label,a,w in [('hcsn',None,R_H),('ewma',alpha,R_E)]:
        X=t.compute(a,8)
        L,U,O=f.features(X)
        v=f.vote(L,w);y=f.grade(X,v)
        b=f.bound(U,O,w,100)
        assert y['quality'][0]['net'][0]>=S//20
        assert max(row['conditional'][1]for row in y['quality'])<=S//100
        assert min(row['net'][0]for row in y['quality'][1:])>0
        # Score in live coordinates. Packed bits mean reverse relative to prior.
        assert e.edits(v)=={((j//272//4,j//272%4),(j//16%17,j%16))
                           for j,u in enumerate(f.project(L,w))if u>0}
        out[label]=dict(weights=w,receipt=y,minimum_lower=min(q['net'][0]for q in y['quality'][1:]),
            minimum_upper=f.out((b,b))[1],bound_exact=str(b),u8_hex=v.hex())
        print(label,out[label]['minimum_lower'],out[label]['minimum_upper'],file=sys.stderr,flush=True)
    assert out['ewma']['minimum_lower']>out['hcsn']['minimum_upper']
    for label,a in [('hcsn_abs',None),('ewma_abs',alpha)]:
        X=t.compute(a,10)
        L,U,O=f.features(X)
        if not a:
            v=f.vote(L,A_H);y=f.grade(X,v)
            assert y['quality'][0]['absolute'][0]>=810000000
            assert max(row['conditional'][1] for row in y['quality'])<=S//100
            assert min(row['net'][0]for row in y['quality'][1:])>0
            out[label]=dict(weights=A_H,receipt=y,absolute_lower=y['quality'][1]['absolute'][0],u8_hex=v.hex())
        else:
            # For EWMA competitors we need only the absolute static floor
            # and conditional damage inequality, with no dynamic floors.
            assert min(A_E)>=0 and A_E[1]>0 and A_E[2:4]==[0,0]
            b=F(sum(max(z,0)for z in f.project(U,A_E)),r.DEN)
            b+=sum(F(x*v,r.DEN*100)for x,(_,v)in zip(A_E[4:],O))
            b+=A_E[0]*(F(O[0][1],r.DEN)-F(81,100))
            b=b/A_E[1]+F(O[1][1],r.DEN)
            out[label]=dict(weights=A_E,bound_exact=str(b),absolute_upper=f.out((b,b))[1])
        print(label,out[label].get('absolute_lower',out[label].get('absolute_upper')),file=sys.stderr,flush=True)
    assert out['hcsn_abs']['absolute_lower']>out['ewma_abs']['absolute_upper']
    return out
if __name__=='__main__':print(json.dumps(prove(),indent=1,sort_keys=True))

"""Exact reset-count variance is affine in the double-clock mean at resonance."""
from .run import validate
from ..clock import *
from ..replay import distances,fit,metrics
from label_audit.audit import raw_data

def evaluate(path):
    check=validate()
    raw,y,s=raw_data(path/'inputs')
    x=raw.astype(float)/50.-1.
    bank=path/'pulse_scan/run001/bank.npz'
    compact=path/'pulse_scan/compact/COMPACT.npz'
    expected=json.loads((base/'pulse_scan/COMPACT_RESULT.json').read_bytes())
    assert sha(bank)==expected['bank'] and sha(compact)==expected['weights']
    A=np.load(bank);B=np.load(compact)
    out=dict(manifest=check,models={},matched=0)
    for key in ('123','456','789'):
        proto=A[key+'_proto'].reshape(140,16)
        for support,pick in [('whole',np.arange(140)),('sparse',B[key+'_Exact_greedy_pick'].astype(int))]:
            d=distances(x,proto,pick)
            b=wall(reset(2.-6.*d))
            a=back(b)
            h=count(a,2.)
            # Direct conditioning on the first hit, followed by a fresh copy.
            m=1./(e-eta)
            v=hit(a,2.)*(1+2.*eta*m)/(1.-eta**2*hit(a,2.))-m*m
            assert np.all(v>0.)
            row={}
            for label,Z in [('N2',h),('variance',v)]:
                w,c=fit(Z,y,s)
                score=Z@w+c
                row[label]=metrics(score,y,s)
                if label=='N2':reference=score
                else:
                    row['max_score_error']=mx(score-reference)
                    assert row['N2']['digest']==row[label]['digest']
                    out['matched']+=len(y)
            out['models'][key+'_'+support]=row
            print(key,support,row['variance']['correct'],flush=True)
    return out

if __name__=='__main__':
    out=evaluate(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:json.dump(out,f,indent=2,allow_nan=False)

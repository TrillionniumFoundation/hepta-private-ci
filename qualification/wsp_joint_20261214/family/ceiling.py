"""A post-hoc upper envelope for switching among already trained adapters.
No learned controller. For every row we allow the oracle to choose its own
mixture, even after seeing the outcome. This only gives an outer bound.
"""
import json
from pathlib import Path
import sys
from hashlib import sha256
from itertools import product
import numpy as np
from scipy.special import softmax


def envelope(s,p,eps=1e-8):
    ids=s['A_ix']
    v=s['V'][ids%4]*(15/16)
    # Cost of entering is the observed spread plus a decision fee.
    c=s['A_cost'][:,None,None]+.10
    adv=np.zeros((len(p),len(ids),2,3))
    for j,side in enumerate([1,-1],1):
        terms=(side*s['M']-c+v[:,:2,None]).clip(-4,4)
        adv[:,:,:,j]=(p[:,:,None,:]*terms).sum(-1)-v[:,1:]
    # Necessary condition to be an argmax of some convex mixture. A different
    # supporting checkpoint may be used in each pair, a deliberate relaxation.
    viable=np.zeros((len(s['A_t']),2,3),bool)
    viable[:,:,0]=True
    viable[ids]=((adv[...,None]-adv[...,None,:]).max(0)>=-eps).all(-1)
    assert viable.any(-1).all()
    pay=s['A_pay']
    paths=list(product([0,1,-1],repeat=4))
    paths=[t for t in paths if sum(map(abs,t))<=2]
    stats={'possibilities_for_rights_1_2':viable[ids].sum(axis=0).tolist(),
           'forced_trades_rights_1_2':(~viable[ids,:,0]).sum(0).tolist()}
    count=[]
    for h in range(len(pay)//4):
        options=[]
        for path in paths:
            rights=2
            for t,a in enumerate(path):
                if a and rights==0: break
                if rights and not viable[h*4+t,rights-1,[0,1,-1].index(a)]: break
                rights-=abs(a)
            else:
                options.append(path)
        count.append(options)
    stats.update(hours=len(count),ambiguous_hours=sum(len(a)>1 for a in count),
                 min_trades=sum(min(sum(map(abs,t)) for t in a) for a in count),
                 max_trades=sum(max(sum(map(abs,t)) for t in a) for a in count))
    results=[]
    for lag,fee in product(range(3),[.1,.5]):
        cash=low=high=0.
        holes=0
        for h,ps in enumerate(count):
            x=np.array(ps)
            gross,cost=pay[4*h:4*h+4,lag].T
            paid=np.where(x==0,0.,x*gross-cost-fee)
            complete=np.isfinite(paid).all(axis=1)
            holes+=int(not complete.any())
            if complete.any(): cash+=paid[complete].sum(1).max()
            lo=hi=0.
            for t in reversed(range(4)):
                lo=np.nan_to_num(np.clip(paid[:,t]+(15/16)*lo,-4,4),nan=-4.)
                hi=np.nan_to_num(np.clip(paid[:,t]+(15/16)*hi,-4,4),nan=4.)
            low+=lo.min()
            high+=hi.max()
        results.append(dict(lag_ms=[1,250,1000][lag],fee_bp=fee,
                            unavoidable_incomplete_hours=holes,cash_upper_if_complete=cash if not holes else None,
                            hourly_ndu_lower=low,hourly_ndu_upper=high))
    return dict(**stats,scenarios=results)


def evaluate(path,receipt):
    def read(k,digest):
        f=path/(k+'.npz')
        if sha256(f.read_bytes()).hexdigest()!=digest: raise ValueError('bad '+k)
        return dict(np.load(f))
    f=read('family','420926740d97320b01af9b02713d4919fe38481dec8a45776e65c6d3456108f4')
    s=read('sample','d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a')
    q=read('score','10ac20ccccf628489bb0b76af4475fd05d4d57915f4cabd297300ff4a78529ff')
    meta=json.loads(f['meta'].item())
    assert meta['root']==receipt['family'] and meta['n']==receipt['n']==114
    assert receipt['source']=='94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
    assert receipt['inverse']
    np.testing.assert_array_equal(f['ix'],s['A_ix']+32)
    np.testing.assert_array_equal(q['pay'][32:],s['A_pay'])
    np.testing.assert_allclose(q['cost'][f['ix']],s['A_cost']+.1,rtol=0,atol=1e-11)
    age=s['A_t'][s['A_ix']]-q['ts'][f['ix']]
    assert age.min()>=0 and age.max()<=5000 and f['t'].max()<q['ts'][f['ix']].min()
    x=f['score'][:114,177:].astype(float)
    np.testing.assert_array_equal(x[-1],s['A_z'])
    y=q['y'][f['ix']]
    known=np.where(y>=0)[0]
    prior=np.bincount(f['y'],minlength=7)+.5
    prior/=prior.sum()
    result=dict(n=len(x),rows=len(y),labels=len(known),early=len(f['y']),days=len(np.unique(q['day'][f['ix']])))
    raw=softmax(x,axis=-1)
    for mode,p in [('raw',raw),('affine_sensitivity',raw*s['alpha']+s['beta'])]:
        np.testing.assert_allclose(p.sum(-1),1.,atol=1e-12,rtol=0)
        logs=-np.log(p)
        loss=logs[:,known,y[known]].mean(1)
        # At unknown rows, adversary can pick the true class that most favors the oracle.
        gap=logs.min(0)+np.log(prior)
        missing=gap[y<0].min(-1)
        best_possible=float((gap[known,y[known]].sum()+missing.sum())/len(y))
        key='price'
        j=receipt[key]['medoid']
        k=receipt[key]['farthest']
        d=p.argmax(-1)
        case=dict(source_nll=float(loss[-1]),medoid_index=int(j),medoid_nll=float(loss[j]),
                  farthest_nll=float(loss[k]),best_single_nll=float(loss.min()),
                  prior_nll=float(-np.log(prior[y[known]]).mean()),
                  oracle_switch_nll=float(logs.min(0)[known,y[known]].mean()),
                  oracle_minus_prior_all_rows_worst=best_possible,
                  varying_argmax_rows=int((np.ptp(d,axis=0)>0).sum()),
                  min_hits=int((d[:,known]==y[known]).sum(-1).min()),
                  max_hits=int((d[:,known]==y[known]).sum(-1).max()))
        result[mode]=dict(**case,control=envelope(s,p))
    return result


if __name__=='__main__':
    print(json.dumps(evaluate(Path(sys.argv[1]),json.loads(Path(sys.argv[2]).read_text())),indent=2,allow_nan=False))

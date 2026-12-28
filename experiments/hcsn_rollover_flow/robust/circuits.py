"""Interval endpoints for signed cardinality gates and sufficient score margins."""
import json, sys
from fractions import Fraction as Q
from pathlib import Path

import numpy as np
from flow.paired import SEEDS, load


def gate(q, k):
    u=(np.array(q)**2 / .00028)**8
    p=u/(1+u)
    return .09/(1+np.exp(-6*(sum(p)-k+.5)))


def bounds():
    def power(r):
        q=(r**2/Q('0.00028'))**8
        return q/(1+q)
    error=max(power(Q('.0105')), 1-power(Q('.0268')))
    margin=Q(1,2)-256*error
    assert error<Q(6,10000) and margin>Q(1,3)
    # exp(6*margin) > 1+2+2^2/2 > 4 is sufficient for both write intervals.
    total=0
    for d in range(1,257):
        # Every number h of true literals is possible before handling dependencies.
        h=np.arange(d+1)
        lower=h*(1-float(error))
        upper=h+(d-h)*float(error)
        assert np.all(lower>h-.5+1/3)
        assert np.all(upper<h+.5-1/3)
        total+=d+1
    assert gate([.0105]*256,1)<.018
    assert gate([.0268]*256,256)>.05
    return dict(max_error=float(error),min_gap=float(margin),count_classes=total)


def coverage(root, folder):
    out=[]
    for task in ('av','har'):
        x,y,who,n,t=load(root,task,13)
        raw=np.load(Path(folder)/(task+'_scores.npz'),allow_pickle=False)
        for mode in ['direct','cold','warm']:
            z=np.vstack([raw['hx_'+mode+'_'+str(s)] for s in SEEDS])
            correct=(z.argmax(1)==np.tile(y[t:].argmax(1),len(SEEDS)))
            classes=y.shape[1]
            ordered=np.sort(z,axis=1)
            gap=ordered[:,-1]-ordered[:,-2]
            factor=max(1.25*(classes-1),4)
            for tau in [.01,.001,.0001,.00001]:
                covered=gap>=tau*np.log(factor)
                logits=(z-z.max(axis=1,keepdims=True))/tau
                a=np.exp(logits)
                kicks=.09*np.sort(a/a.sum(axis=1,keepdims=True),axis=1)
                inside=(kicks[:,-1]>=.05)&(kicks[:,-2]<=.018)
                assert np.all(inside[covered])
                out.append(dict(task=task,fit=mode,n=len(z),tau=tau,minimum_gap=float(gap.min()),
                    guarantee=int(covered.sum()),actual_intervals=int(inside.sum()),
                    correct=int(correct.sum()),correct_guaranteed=int(sum(correct&covered))))
    return out


if __name__=='__main__':
    result={'bounds':bounds()}
    if len(sys.argv)>1:
        result['coverage']=coverage(*sys.argv[1:])
    print(json.dumps(result,indent=2))

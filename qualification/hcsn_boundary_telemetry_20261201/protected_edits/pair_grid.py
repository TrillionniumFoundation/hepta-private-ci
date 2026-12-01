"""Two-coordinate follow-up to exact finite-grid protected edits.

Declared after seeing primary seeds 10559/11887/13877. Additional seeds
16033/17807 were selected before this program's outcomes. No held-out result
enters move selection. Pair moves begin at the same single-coordinate optimum.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits

from quantized_edits import (FEATURE_HEADROOM, WEIGHT_HEADROOM, STRICT_GAP, FRACTION,
    Bank, CHANGED, EDIT_RIDGE, inequalities, inverse_hit, metrics, quantize, ridge,
    sha, solve_integer_grid, split, target_matrix)

SEEDS=(10559,11887,13877,16033,17807)
MAX_PAIR_MOVES=200
MAX_TOTAL_MOVES=10000
GAIN_TOL=1e-10


def refine_pairs(x,residual,ka,old_scores,w0,scale,initial):
    d=x.shape[1]
    g,h=inequalities(ka,old_scores)
    h=h-STRICT_GAP
    hsmall=x.T@x+EDIT_RIDGE*np.eye(d)
    full_h=np.kron(np.eye(2),hsmall)
    linear=(x.T@residual).T.ravel()
    steps=np.repeat(scale[CHANGED],d)
    base=np.rint(w0[:,CHANGED].T.ravel()/steps).astype(np.int64)
    moves=np.rint(initial.T.ravel()/steps).astype(np.int64)
    gs=g*steps
    pos=gs>1e-14
    neg=gs < -1e-14
    safe=np.where(pos|neg,gs,1.)
    accepted=[]
    pair_count=0
    stopped='budget'

    for iteration in range(MAX_TOTAL_MOVES):
        v=moves*steps
        gradient=full_h@v-linear
        slack=h-g@v
        assert slack.min()>=-1e-8
        ratios=slack[:,None]/safe
        upper=np.min(np.where(pos,ratios,np.inf),axis=0)
        lower=np.max(np.where(neg,ratios,-np.inf),axis=0)
        upper=np.minimum(upper,7-base-moves)
        lower=np.maximum(lower,-7-base-moves)
        hi=np.floor(upper+1e-10).astype(np.int64)
        lo=np.ceil(lower-1e-10).astype(np.int64)
        assert np.all(lo<=0) and np.all(hi>=0)
        single=np.clip(np.rint(-gradient/(np.diag(full_h)*steps)),lo,hi).astype(np.int64)
        displacement=single*steps
        gain=-gradient*displacement-.5*np.diag(full_h)*displacement**2
        best=int(gain.argmax())
        if gain[best]>GAIN_TOL:
            moves[best]+=single[best]
            accepted.append(dict(kind='single',gain=float(gain[best])))
            continue
        if pair_count>=MAX_PAIR_MOVES:
            stopped='pair_budget'
            break

        # A pair may contain an individually infeasible direction: the other
        # coordinate can compensate it. Filter only grid range at this stage.
        indices=np.repeat(np.arange(2*d),2)
        signs=np.tile(np.array([-1,1]),2*d)
        valid=(base[indices]+moves[indices]+signs>=-7)&(base[indices]+moves[indices]+signs<=7)
        indices,signs=indices[valid],signs[valid]
        step=steps[indices]*signs
        cost=gradient[indices]*step+.5*np.diag(full_h)[indices]*step**2
        first,second=np.triu_indices(len(indices),1)
        pair_gain=-(cost[first]+cost[second]+full_h[indices[first],indices[second]]*step[first]*step[second])
        wanted=(indices[first]!=indices[second])&(pair_gain>GAIN_TOL)
        first,second,pair_gain=first[wanted],second[wanted],pair_gain[wanted]
        order=np.argsort(-pair_gain,kind='stable')
        selected=None
        examined=0
        for begin in range(0,len(order),1024):
            check=order[begin:begin+1024]
            a,b=first[check],second[check]
            changes=gs[:,indices[a]]*signs[a]+gs[:,indices[b]]*signs[b]
            good=np.max(changes-slack[:,None],axis=0)<=1e-10
            examined+=len(check)
            if good.any():
                selected=int(check[np.flatnonzero(good)[0]])
                break
        if selected is None:
            stopped='single_and_unit_pair_stationary'
            break
        a,b=first[selected],second[selected]
        moves[indices[a]]+=signs[a]
        moves[indices[b]]+=signs[b]
        pair_count+=1
        accepted.append(dict(kind='pair',gain=float(pair_gain[selected]),checked=int(examined),
                             distinct_output_columns=bool(indices[a]//d!=indices[b]//d)))

    delta=(moves*steps).reshape(2,d).T
    def objective(u):
        return .5*(np.sum((x@u-residual)**2)+EDIT_RIDGE*np.sum(u**2))
    old,new=objective(initial),objective(delta)
    assert new<=old+1e-8
    assert abs((old-new)-sum(r['gain'] for r in accepted))<1e-7*max(1.,old)
    assert np.max(g@delta.T.ravel()-h)<1e-8
    return delta,dict(extra_moves=len(accepted),pair_moves=pair_count,
        additional_single_moves=sum(r['kind']=='single' for r in accepted),stop_reason=stopped,
        unit_pair_local_optimum=stopped=='single_and_unit_pair_stationary',
        initial_objective=float(old),final_objective=float(new),objective_improvement=float(old-new),
        accepted_moves=accepted,nonzero_integer_coordinates=int(np.count_nonzero(moves)),
        max_constraint_excess=float(np.max(g@delta.T.ravel()-h)))


def case(seed,ds,prices):
    before=perf_counter()
    x,y=ds.data/16.,ds.target
    rng=np.random.default_rng(seed)
    p,e,ai,t=split(y,rng)
    bank=Bank(prices,rng,x[p])
    kp,ke,ka,kt=[bank.keys(x[i]) for i in (p,e,ai[:128],t)]
    w=ridge(kp,inverse_hit(target_matrix(y[p])),1.)
    fs=np.maximum(abs(kp).max(0)*FEATURE_HEADROOM,1e-12)/7
    fs[-1]=1/7
    ws=np.maximum(abs(w).max(0)*WEIGHT_HEADROOM,1e-12)/7
    ke,_=quantize(ke,fs,4);ka,_=quantize(ka,fs,4);kt,_=quantize(kt,fs,4)
    wq,_=quantize(w,ws,4)
    pa,pt=ka@wq,kt@wq
    residual=inverse_hit(target_matrix(11-y[e])[:,CHANGED])-ke@wq[:,CHANGED]
    new_y=np.where(np.isin(y[t],CHANGED),11-y[t],y[t])
    setup_s=perf_counter()-before
    before=perf_counter()
    initial,sdiag=solve_integer_grid(ke,residual,ka,pa,wq,ws,4)
    single_s=perf_counter()-before
    before=perf_counter()
    improved,pdiag=refine_pairs(ke,residual,ka,pa,wq,ws,initial)
    pair_s=perf_counter()-before
    rows=[]
    for method,delta,diag in (('single',initial,sdiag),('single_then_pair',improved,pdiag)):
        proposed=wq.copy();proposed[:,CHANGED]+=delta
        deployed,clipped=quantize(proposed,ws,4)
        assert clipped==0 and np.max(abs(deployed-proposed))<1e-12
        measured=metrics(deployed,ka,kt,pa,pt,y[t],new_y)
        assert measured['anchor_retained']==128 and measured['minimum_original_margin_fraction']>=FRACTION-1e-7
        rows.append(dict(method=method,**diag,**measured))
    return dict(seed=seed,development_seed=seed in SEEDS[:3],
        parent_split_sha256=sha(p.astype('<i8')),edit_split_sha256=sha(e.astype('<i8')),
        anchor_split_sha256=sha(ai[:128].astype('<i8')),test_split_sha256=sha(t.astype('<i8')),
        setup_seconds=setup_s,single_seconds=single_s,pair_extra_seconds=pair_s,
        pair_total_training_seconds=setup_s+single_s+pair_s,records=rows)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,default=Path(__file__).with_name('pair_grid_results.json'))
    p.add_argument('--price-dir',type=Path,default=Path(__file__).resolve().parents[2]/'hcsn_stopped_voltage_20261201'/'deep-native-direct')
    a=p.parse_args()
    sys.path.insert(0,str(a.price_dir.resolve()))
    from native_graph import prices
    ds=load_digits();runs=[]
    with threadpool_limits(limits=1):
        for seed in SEEDS:
            r=case(seed,ds,prices);runs.append(r)
            print(json.dumps(dict(seed=seed,single=r['records'][0]['changed_test_accuracy'],
                paired=r['records'][1]['changed_test_accuracy'],pair_moves=r['records'][1]['pair_moves'],
                objective_improvement=r['records'][1]['objective_improvement'],
                extra_seconds=r['pair_extra_seconds'])),flush=True)
    a.output.write_text(json.dumps(dict(seeds=SEEDS,max_pair_moves=MAX_PAIR_MOVES,
        max_total_moves=MAX_TOTAL_MOVES,gain_tolerance=GAIN_TOL,
        chronology='Designed after primary quantization outcomes of first three seeds. Last two seeds chosen before pair outcomes. Same finite corpus, no independent population claim.',
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),runs=runs),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()

"""Quantization-aware decision edits on the unchanged protected-edit data splits.

Quantization is an explicit fixed-scale numerical deployment model, not an INT4
kernel benchmark. Calibration uses parent training keys/weights only. Every
deployed winner is recomputed after rounding; an infeasible robust program is
reported as infeasible and returns the unchanged quantized parent.
"""
import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import scipy
from scipy.optimize import LinearConstraint, linprog, minimize
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits

from decision_edit import FRACTION, OTHERS, inequalities, qp
from edit_sensitivity import Bank, CHANGED, EDIT_RIDGE, inverse_hit, ridge, split, target_matrix

SEEDS = (10559, 11887, 13877)
FEATURE_HEADROOM = 1.125
WEIGHT_HEADROOM = 2.0
STRICT_GAP = 1e-6


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def quantize(a, scale, bits):
    limit = 2 ** (bits - 1) - 1
    raw = np.rint(a / scale)
    clipped = np.clip(raw, -limit, limit)
    return clipped * scale, int(np.count_nonzero(raw != clipped))


def rivals(scores):
    winner = int(scores.argmax())
    if winner in CHANGED:
        return winner, [next(c for c in CHANGED if c != winner), OTHERS[int(scores[OTHERS].argmax())]]
    return winner, CHANGED


def quantization_guard(anchor_keys, old_scores, weight_scale, support):
    """Exact stored anchor features; uncertainty is only edited-weight rounding.

    The unused coordinates and output columns are already on the deployment grid.
    Each updated coordinate has rounding error at most its column step / 2.
    """
    bounds = []
    norms = np.abs(anchor_keys[:, support]).sum(axis=1)
    for key_norm, scores in zip(norms, old_scores):
        winner, rs = rivals(scores)
        for rival in rs:
            steps = (weight_scale[winner] if winner in CHANGED else 0.)
            steps += weight_scale[rival] if rival in CHANGED else 0.
            bounds.append(.5 * key_norm * steps)
    return np.array(bounds)


def solve_box_qp(x, residual, ka, old_scores, weight_base, weight_scale, bits, support, guarded):
    """Strictly convex quadratic edit, linear margins and fixed quantizer bounds."""
    k = x[:, support]
    ak = ka[:, support]
    d = len(support)
    g, h = inequalities(ak, old_scores)
    guard = quantization_guard(ka, old_scores, weight_scale, support) if guarded else np.zeros(len(h))
    h = h - guard - STRICT_GAP
    limit = 2 ** (bits - 1) - 1
    base = weight_base[np.ix_(support, CHANGED)]
    radius = limit * weight_scale[CHANGED]
    lo = (-radius - base).T.ravel()
    hi = (radius - base).T.ravel()
    # A feasibility solve prevents a numerical optimizer from hiding an empty
    # robust region. No slacks are introduced into the protection constraints.
    feasible = linprog(np.zeros(2*d), A_ub=g, b_ub=h, bounds=list(zip(lo, hi)), method='highs')
    info = dict(robust=bool(guarded), support_size=d, feasibility_status=int(feasible.status),
                feasibility_message=str(feasible.message), feasible=bool(feasible.success),
                max_rounding_bound=float(guard.max()), mean_rounding_bound=float(guard.mean()))
    if not feasible.success:
        return np.zeros((x.shape[1], 2)), dict(info, applied=False, fallback='unchanged_quantized_parent')
    hess = k.T @ k + EDIT_RIDGE * np.eye(d)
    linear = k.T @ residual
    normalizer = max(1., float(np.sum(residual**2)))

    def objective(v):
        u = v.reshape(2, d).T
        err = k @ u - residual
        value = .5*(np.sum(err**2)+EDIT_RIDGE*np.sum(u**2)) / normalizer
        gradient = (hess @ u - linear).T.ravel() / normalizer
        return value, gradient

    fit = minimize(objective, feasible.x, jac=True, method='SLSQP',
                   bounds=list(zip(lo, hi)), constraints=LinearConstraint(g, -np.inf, h),
                   options=dict(maxiter=1500, ftol=1e-11, disp=False))
    excess = float(np.max(g @ fit.x - h))
    box_excess = float(max(np.max(lo-fit.x), np.max(fit.x-hi)))
    if not fit.success or excess > 1e-7 or box_excess > 1e-8:
        return np.zeros((x.shape[1], 2)), dict(info, applied=False, fallback='solver_not_verified',
            solver_success=bool(fit.success), solver_message=str(fit.message),
            max_constraint_excess=excess, box_excess=box_excess, iterations=int(fit.nit))
    delta = np.zeros((x.shape[1], 2))
    delta[support] = fit.x.reshape(2,d).T
    return delta, dict(info, applied=True, solver_success=True, iterations=int(fit.nit),
                       max_constraint_excess=excess, box_excess=box_excess,
                       objective=float(fit.fun*normalizer))


def solve_integer_grid(x, residual, ka, old_scores, weight_base, weight_scale, bits):
    """Exact feasible integer-coordinate descent; no global optimality claim.

    This follow-up addresses conservatism of independent rounding boxes. The
    deployed weights themselves are optimized on their fixed quantization grid.
    Each coordinate move exactly minimizes the quadratic over its feasible
    integer interval. The best strictly improving coordinate is then applied.
    """
    d=x.shape[1]
    g,h=inequalities(ka,old_scores)
    h=h-STRICT_GAP
    # A tie in the quantized parent is reported; it cannot provide a positive
    # initial margin for this strict-feasibility algorithm.
    if np.min(h)<0:
        return np.zeros((d,2)),dict(applied=False,fallback='parent_margin_below_strict_gap')
    hess=x.T@x+EDIT_RIDGE*np.eye(d)
    linear=(x.T@residual).T.ravel()
    steps=np.repeat(weight_scale[CHANGED],d)
    base=weight_base[:,CHANGED].T.ravel()
    qmax=2**(bits-1)-1
    base_integer=np.rint(base/steps).astype(np.int64)
    moves=np.zeros(2*d,dtype=np.int64)
    diagonal=np.tile(np.diag(hess),2)
    gradient=-linear.copy()
    losses=[]
    for iteration in range(5000):
        current=moves*steps
        slack=h-g@current
        assert slack.min()>-1e-8
        gain=np.zeros(2*d)
        proposals=np.zeros(2*d,dtype=np.int64)
        for j in range(2*d):
            col=g[:,j]
            lo=int(-qmax-base_integer[j]-moves[j])
            hi=int(qmax-base_integer[j]-moves[j])
            pos=col>1e-14
            neg=col< -1e-14
            if pos.any():
                hi=min(hi,int(np.floor(np.min(slack[pos]/(col[pos]*steps[j]))+1e-10)))
            if neg.any():
                lo=max(lo,int(np.ceil(np.max(slack[neg]/(col[neg]*steps[j]))-1e-10)))
            assert lo<=0<=hi
            count=int(np.clip(np.rint(-gradient[j]/(diagonal[j]*steps[j])),lo,hi))
            displacement=count*steps[j]
            proposals[j]=count
            gain[j]=-gradient[j]*displacement-.5*diagonal[j]*displacement**2
        j=int(gain.argmax())
        if gain[j]<1e-10:
            break
        step=proposals[j]*steps[j]
        moves[j]+=proposals[j]
        offset=(j//d)*d
        gradient[offset:offset+d]+=hess[:,j%d]*step
        losses.append(float(gain[j]))
    delta=(moves*steps).reshape(2,d).T
    excess=float(np.max(g@delta.T.ravel()-h))
    assert excess<1e-8
    err=x@delta-residual
    return delta,dict(applied=bool(np.any(moves)),iterations=len(losses),coordinate_stationary=bool(iteration<4999),
        max_constraint_excess=excess,objective=float(.5*(np.sum(err**2)+EDIT_RIDGE*np.sum(delta**2))),
        objective_decrease=float(sum(losses)),nonzero_integer_coordinates=int(np.count_nonzero(moves)),
        smallest_accepted_gain=float(min(losses)) if losses else None)


def metrics(weights, anchor_keys, test_keys, parent_anchor, parent_test, test_y, edit_y):
    a, t = anchor_keys @ weights, test_keys @ weights
    pa, pt = a.argmax(1), t.argmax(1)
    changed = np.isin(test_y, CHANGED)
    winner = parent_anchor.argmax(1)
    margins = a[np.arange(len(a)), winner, None] - a
    original_margins = parent_anchor[np.arange(len(a)), winner, None] - parent_anchor
    selected = original_margins > 0
    margin_fraction = float(np.min(margins[selected]/original_margins[selected]))
    margins[np.arange(len(a)), winner] = np.inf
    return dict(anchor_retained=int(np.sum(pa==winner)), anchor_count=len(pa),
                anchor_violations=np.flatnonzero(pa!=winner).tolist(),
                min_deployed_anchor_margin=float(margins.min()),
                minimum_original_margin_fraction=margin_fraction,
                changed_test_accuracy=float(np.mean(pt[changed]==edit_y[changed])),
                old_test_accuracy=float(np.mean(pt[~changed]==test_y[~changed])),
                old_test_prediction_retention=float(np.mean(pt[~changed]==parent_test.argmax(1)[~changed])),
                anchor_predictions=pa.tolist())


def case(seed, data, prices):
    x,y = data.data/16., data.target
    rng = np.random.default_rng(seed)
    p,e,ai,t = split(y,rng)
    before = perf_counter()
    bank = Bank(prices,rng,x[p])
    kp,ke,ka,kt = [bank.keys(x[i]) for i in (p,e,ai[:128],t)]
    w = ridge(kp,inverse_hit(target_matrix(y[p])),1.)
    original_anchor,original_test = ka @ w, kt @ w
    new_y = np.where(np.isin(y[t],CHANGED),11-y[t],y[t])
    goal = inverse_hit(target_matrix(11-y[e])[:,CHANGED])
    old_delta,old_diag = qp(ke,goal-ke@w[:,CHANGED],ka,original_anchor)
    old_edited = w.copy();old_edited[:,CHANGED] += old_delta
    setup_s = perf_counter()-before
    runs = []
    for bits in (8,4):
        qmax = 2**(bits-1)-1
        # The scales are determined before any edit; test/anchor maxima cannot
        # enlarge the deployment range. Exact bias 1 is represented separately.
        feature_scale = np.maximum(np.max(abs(kp),axis=0)*FEATURE_HEADROOM,1e-12)/qmax
        feature_scale[-1] = 1./qmax
        weight_scale = np.maximum(np.max(abs(w),axis=0)*WEIGHT_HEADROOM,1e-12)/qmax
        kpe,ncp=quantize(kp,feature_scale,bits)
        kee,nce=quantize(ke,feature_scale,bits)
        kae,nca=quantize(ka,feature_scale,bits)
        kte,nct=quantize(kt,feature_scale,bits)
        wq,ncw=quantize(w,weight_scale,bits)
        pa,pt=kae@wq,kte@wq
        base_records=[]
        for name,weights in (('quantized_parent',wq),('legacy_float64_qp_then_quantize',old_edited)):
            wdeploy,clipped=quantize(weights,weight_scale,bits)
            base_records.append(dict(method=name,weight_clipped=clipped,
                **metrics(wdeploy,kae,kte,pa,pt,y[t],new_y)))
        residual=goal-kee@wq[:,CHANGED]
        free = ridge(kee,residual,EDIT_RIDGE)
        # Sparse support is chosen using edit-training residuals only, before
        # inspecting anchor feasibility or held-out effects. The alternatives
        # are all reported; there is no test-driven winner selection.
        priority=np.argsort(-np.linalg.norm(free,axis=1),kind='stable')
        for size in (97,24,8):
            support=np.sort(priority[:size])
            for guarded in (False,True):
                began=perf_counter()
                delta,diag=solve_box_qp(kee,residual,kae,pa,wq,weight_scale,bits,support,guarded)
                continuous=wq.copy();continuous[:,CHANGED]+=delta
                wdeploy,clipped=quantize(continuous,weight_scale,bits)
                measured=metrics(wdeploy,kae,kte,pa,pt,y[t],new_y)
                continuous_measured=metrics(continuous,kae,kte,pa,pt,y[t],new_y)
                if diag['applied']:
                    assert clipped==0, 'a verified bounded QP must not saturate the weight quantizer'
                    assert continuous_measured['anchor_retained']==len(kae)
                if guarded and diag['applied']:
                    assert measured['anchor_retained']==len(kae), 'roundoff guard failed actual deployment'
                    assert measured['minimum_original_margin_fraction']>=FRACTION-1e-7
                    # Independent per-margin check of the proved interval bound.
                    err=wdeploy-continuous
                    observed=[]
                    for key,scores in zip(kae,pa):
                        winner,rs=rivals(scores)
                        observed.extend(abs(key@(err[:,winner]-err[:,r])) for r in rs)
                    theoretical=quantization_guard(kae,pa,weight_scale,support)
                    assert np.max(np.array(observed)-theoretical)<1e-10
                    diag['max_observed_to_bound_ratio']=float(np.max(np.array(observed)/np.maximum(theoretical,1e-30)))
                base_records.append(dict(method='robust_qp' if guarded else 'deployment_qp',
                    weight_clipped=clipped,seconds=perf_counter()-began,
                    deployed_changed_coordinates=int(np.count_nonzero(wdeploy!=wq)),
                    continuous_anchor_retained=continuous_measured['anchor_retained'],
                    support=support.tolist(),**diag,**measured))
                if size==97 and not guarded and diag['applied']:
                    mixed=wq.copy()
                    mixed[:,CHANGED]=continuous[:,CHANGED].astype(np.float32).astype(np.float64)
                    mixed_result=metrics(mixed,kae,kte,pa,pt,y[t],new_y)
                    float_error=np.zeros_like(continuous)
                    float_error[:,CHANGED]=(2.**-24)*abs(continuous[:,CHANGED])+2.**-150
                    mixed_guard=[]
                    for key,scores in zip(kae,pa):
                        winner,rs=rivals(scores)
                        for rival in rs:
                            gap=key@(continuous[:,winner]-continuous[:,rival])
                            bound=abs(key)@(float_error[:,winner]+float_error[:,rival])
                            mixed_guard.append(gap-bound)
                    # Rounding a few editable projection columns at FP32 leaves
                    # the source bank/other columns at the advertised low bits.
                    # This is explicitly mixed precision, not all-INT4/INT8.
                    assert mixed_result['anchor_retained']==len(kae)
                    assert min(mixed_guard)>0, 'FP32 representation-rounding bound must protect each winner'
                    base_records.append(dict(method='mixed_precision_projection_fp32',
                        edited_weight_dtype='float32',other_weight_bits=bits,feature_bits=bits,
                        learned_projection_count=int(len(CHANGED)*len(wq)),
                        minimum_fp32_rounding_guard_slack=float(min(mixed_guard)),
                        deployed_changed_coordinates=int(np.count_nonzero(mixed!=wq)),
                        **mixed_result))
        began=perf_counter()
        delta,diag=solve_integer_grid(kee,residual,kae,pa,wq,weight_scale,bits)
        grid_weights=wq.copy();grid_weights[:,CHANGED]+=delta
        deployed,clipped=quantize(grid_weights,weight_scale,bits)
        measured=metrics(deployed,kae,kte,pa,pt,y[t],new_y)
        assert clipped==0 and np.max(abs(deployed-grid_weights))<1e-12
        assert measured['anchor_retained']==len(kae)
        assert measured['minimum_original_margin_fraction']>=FRACTION-1e-7
        base_records.append(dict(method='integer_grid_coordinate_qp',weight_clipped=clipped,
            deployed_changed_coordinates=int(np.count_nonzero(deployed!=wq)),
            seconds=perf_counter()-began,**diag,**measured))
        runs.append(dict(bits=bits,feature_scale=feature_scale.tolist(),weight_scale=weight_scale.tolist(),
            calibration_parent_rows=len(p),feature_clipped=dict(parent=ncp,edit=nce,anchor=nca,test=nct),
            parent_weights_clipped=ncw,
            parent_quantization_anchor_disagreement=int(np.sum(pa.argmax(1)!=original_anchor.argmax(1))),
            parent_quantization_test_disagreement=int(np.sum(pt.argmax(1)!=original_test.argmax(1))),
            parent_anchor_predictions=pa.argmax(1).tolist(),records=base_records))
    fp16=[]
    for name,weights in (('parent',w),('legacy_float64_qp',old_edited)):
        # Separate representation rounding from hardware accumulation. These
        # are quantized values evaluated in float64, with no GPU timing claim.
        w16=weights.astype(np.float16).astype(np.float64)
        k16a=ka.astype(np.float16).astype(np.float64)
        k16t=kt.astype(np.float16).astype(np.float64)
        fp16.append(dict(method=name,**metrics(w16,k16a,k16t,original_anchor,original_test,y[t],new_y)))
    return dict(seed=seed,parent_split_sha256=sha(p.astype('<i8')),edit_split_sha256=sha(e.astype('<i8')),
        anchor_split_sha256=sha(ai[:128].astype('<i8')),test_split_sha256=sha(t.astype('<i8')),
        setup_seconds=setup_s,legacy_qp=old_diag,runs=runs,fp16_representation_probe=fp16)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--price-dir',type=Path,default=Path(__file__).resolve().parents[2]/'hcsn_stopped_voltage_20261201'/'deep-native-direct')
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('quantized_results.json'))
    parser.add_argument('--seeds',type=int,nargs='+',default=SEEDS)
    args=parser.parse_args()
    sys.path.insert(0,str(args.price_dir.resolve()))
    from native_graph import prices
    data=load_digits()
    start=perf_counter()
    runs=[]
    with threadpool_limits(limits=1):
        for seed in args.seeds:
            run=case(seed,data,prices)
            runs.append(run)
            print(json.dumps(dict(seed=seed,summary=[dict(bits=r['bits'],parent_conversion=r['parent_quantization_anchor_disagreement'],
                edits=[{k:v for k,v in row.items() if k in ('method','support_size','feasible','applied','anchor_retained','changed_test_accuracy','seconds')}
                for row in r['records']]) for r in run['runs']]),allow_nan=False),flush=True)
    report=dict(protocol='quantization_margin_qp_v1_with_lattice_followup',seeds=args.seeds,
        chronology='Primary float/quantized/robust QP protocol fixed before fits. Integer-grid follow-up designed after observing seed 10559 box infeasibility; seeds 11887 and 13877 unobserved at that point. All are descriptive reused-corpus splits.',
        source_file_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        python=sys.version,numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),
        dataset_raw_float64_sha256=sha(data.data.astype('<f8')),labels_sha256=sha(data.target.astype('<i8')),
        feature_headroom=FEATURE_HEADROOM,weight_headroom=WEIGHT_HEADROOM,required_gap_fraction=FRACTION,
        strict_gap=STRICT_GAP,seconds=perf_counter()-start,runs=runs)
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()

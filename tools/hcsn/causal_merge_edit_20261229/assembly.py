"""Four-source PFT readout assembly. The two solver implementations are imported unchanged."""
import hashlib
import itertools
import json
from pathlib import Path
import types
import sys
import numpy as np
from features import check,digest,sha,PIN

COMMIT = "a8119162d689c9b5ee950ff85bad29226a501c78"
PINS = {
    "mergeable_readout":"a57f6dfbc3ab9e6a74a10dbd9d17912e7efb910b56ff8ab34f23b163f355e3f8",
    "observable_readout":"9781cfd4c316bdbbf7148be2c65e3351c85c43008bcc58fe9f053ae7c2f18487",
}
RC = 1e-8


def api(root):
    result = []
    for name,expected in PINS.items():
        path = Path(root)/(name+".py")
        body = path.read_bytes()
        check(sha(body)==expected,"API source identity")
        mod = types.ModuleType(name)
        mod.__file__ = str(path)
        sys.modules[name] = mod
        exec(compile(body,str(path),"exec"),mod.__dict__)
        result.append(mod)
    return tuple(result)


def center(s):
    return s-s.mean(axis=-1,keepdims=True)


def log_softmax(s):
    z = s-s.max(axis=1,keepdims=True)
    return z-np.log(np.exp(z).sum(axis=1,keepdims=True))


def peak(a):
    return float(np.max(np.abs(a)))


def norm(a):
    return float(np.linalg.norm(a))


def energy(a):
    return float(np.dot(a.ravel(),a.ravel()))


def rejected(f,error=ValueError):
    try:
        f()
    except error as exc:
        return str(exc)
    raise AssertionError("expected rejection")


def coordinate(source,keep,z,w0,policy):
    # All participants share this basis and coordinate contract before reading any observations.
    return sha(json.dumps(dict(release=source["release"],artifact=source["artifact"],corpus=PIN,
                  probes=source["probes"],api=COMMIT,protected=digest(keep),basis=digest(z),
                  head=digest(w0),encoding="signed-four-confidence-v1",score=policy,rcond=RC,
                  order="fix/feat/docs/test",protocol="verify-surviving-v1"),sort_keys=True).encode())


def checked_join(summary,target,ids):
    check(summary.coordinate_id==target,"stale coordinate")
    check(summary.row_ids==tuple(sorted(map(int,ids))),"unrecognized or missing support identities")
    return summary


def trees(leaves,merge):
    if len(leaves)==1:
        yield leaves[0]
        return
    for cut in range(1,len(leaves)):
        for left in trees(leaves[:cut],merge):
            for right in trees(leaves[cut:],merge):
                yield merge(left,right)


def negative(M,O,x,d,lp,ids,coord,leaves):
    a,b,c,e = leaves
    bad = dict(
        repeated_within=rejected(lambda:M.leaf(x[:2],d[:2],[ids[0]]*2,coord)),
        repeated_across=rejected(lambda:M.merge(a,a)),
        stale_coordinate=rejected(lambda:M.merge(b,M.leaf(x[:1],d[:1],[ids[0]],coord+"-stale"))),
        logprob_sent_to_leaf=rejected(lambda:M.leaf(x,lp,ids,coord)),
        scores_sent_to_logprob=rejected(lambda:O.solve_observable_readout(x,d)),
        dropped_shard=rejected(lambda:checked_join(M.merge(M.merge(a,b),c),coord,ids)))
    # A forged fresh identifier for a reused datum passes the low-level ID-intersection check.
    # The fixed cohort rejects such an unlisted identifier, without authenticating payload values.
    all_rows = M.merge(M.merge(a,b),M.merge(c,e))
    fake = M.merge(all_rows,M.leaf(x[:1],d[:1],[2**62],coord))
    bad["unlisted_row"] = rejected(lambda:checked_join(fake,coord,ids))
    # Identical feature, two contradictory targets. Any field must pay ||delta||² / 2.
    inp = np.repeat(x[[np.argmax(np.linalg.norm(x,axis=1))]],2,axis=0)
    pair = np.array([[0.,0.,0.,0.],[.25,-.25,0.,0.]])
    z = M.merge(M.leaf(inp[:1],pair[:1],[1],"contradiction"),
                M.leaf(inp[1:],pair[1:],[2],"contradiction"))
    _,report = M.recover(z,rcond=RC)
    bad["contradiction"] = rejected(lambda:O.solve_observable_readout(inp,log_softmax(pair),
                                  rcond=RC,require_consistent=True),O.ObservationMismatchError)
    bad["contradiction_objective"] = report["squared_objective"]
    bad["contradiction_lower_bound"] = energy(pair[0]-pair[1])/2
    check(abs(bad["contradiction_objective"]-bad["contradiction_lower_bound"])<1e-10,"pair bound")
    return bad


def write(solvers,source,keep,z,w0,h,delta,ids,groups,policy):
    M,O = solvers
    # W = W0 + (B-B0) Z^T. Remove the frozen complement before forming reduced observations.
    x = h@z
    prior = w0@z
    frozen = h@w0.T-x@prior.T
    scores = h@w0.T+delta
    reduced_scores = scores-frozen
    lp = log_softmax(reduced_scores)
    d = center(lp)
    check(peak(d-center(reduced_scores))<1e-12,"centered score")
    coord = coordinate(source,keep,z,w0,policy)
    def leaf(g):
        rows = groups==g
        return M.leaf(x[rows],d[rows],ids[rows],coord)
    parts = [leaf(g) for g in range(4)]
    joined = checked_join(M.merge(M.merge(*parts[:2]),M.merge(*parts[2:])),coord,ids)
    b,report = M.recover(joined,prior=prior,rcond=RC)
    result = O.solve_observable_readout(x,lp,prior=prior,rcond=RC,require_consistent=False)
    try:
        strict = O.solve_observable_readout(x,lp,prior=prior,rcond=RC,require_consistent=True)
        check(peak(strict.field-result.field)<1e-10,"strict field")
        strict_status = "accepted"
    except O.ObservationMismatchError as exc:
        strict_status = str(exc)
    check((strict_status=="accepted")==result.diagnostics["consistent_at_tolerance"],"consistency")
    u = result.field
    rank = report["rank"]
    check(rank==result.diagnostics["numerical_rank"],"rank")
    def loss(field):
        return energy(center(x@field.T)-d)
    obj = M.objective(joined,b)
    compressed = energy(joined.r@center(b.T)-joined.rhs)
    orth = float(joined.residual_squared)
    check(abs(obj-orth-compressed)<1e-10 and abs(obj-loss(b))<1e-9,"objective")
    check(peak(b-u)<1e-6*(1+peak(u)),"central comparison")
    # Normalization is invariant to a different constant for each full score vector.
    shift = np.arange(len(x))[:,None]%13-6
    gauge = np.linspace(-.01,.01,z.shape[1])[None]
    g,_ = M.recover(joined,prior=prior+gauge,rcond=RC)
    gauge_test = dict(logprob_change=peak(log_softmax(scores+shift)-log_softmax(scores)),
                      assigned_mean_drift=peak((b-prior).mean(axis=0)),
                      weight_equivariance=peak(g-b-gauge),
                      raw_change=peak(x@(g-b).T),center_change=peak(center(x@(g-b).T)),
                      objective_change=abs(M.objective(joined,g)-obj))
    check(gauge_test["weight_equivariance"]<1e-8 and gauge_test["center_change"]<1e-10,"gauge")
    # Exhaust all ordered binary trees, and compare to replacing the prior at each step.
    trial = []
    sequential = []
    local = [M.recover(part,prior=prior,rcond=RC)[0] for part in parts]
    average = np.average(local,axis=0,weights=[len(p.row_ids) for p in parts])
    for order in itertools.permutations(range(4)):
        naive = prior
        for i in order:
            naive = M.recover(parts[i],prior=naive,rcond=RC)[0]
        sequential.append((loss(naive),peak(naive-u)))
        for root in trees([parts[i] for i in order],M.merge):
            candidate,info = M.recover(checked_join(root,coord,ids),prior=prior,rcond=RC)
            check(info["rank"]==rank,"unstable rank")
            trial.append((peak(candidate-u),peak(center(x@(candidate-u).T)),
                          abs(M.objective(root,candidate)-loss(u)),root.residual_squared))
    trials = np.asarray(trial)
    check(trials.shape==(120,4),"binary trees")
    # Every basis row comes from the independently generated probe set, not the held-out repository.
    patch = (b-prior)@z.T
    field = w0+patch
    physical_residual = peak(center(h@field.T)-center(scores))
    check(abs(physical_residual-result.diagnostics["centered_log_probability_max_abs_residual"])<1e-8,
          "lifting the coordinates")
    diag = dict(merged=report,central=result.diagnostics,strict=strict_status,
        balanced_vs_central_peak=peak(b-u),public_gauge=gauge_test,
        numeric_observation_bytes=x.nbytes+d.nbytes,original_id_bytes=ids.nbytes,
        compressed_leaves_bytes_including_int64_ids=sum(
            t.r.nbytes+t.rhs.nbytes+8+8*len(t.row_ids) for t in parts),
        leaf_rows=[len(t.row_ids) for t in parts],
        leaf_ranks=[M.recover(t,prior=prior,rcond=RC)[1]["rank"] for t in parts],
        energy=dict(full_recomputed=loss(b),orthogonal=orth,retained_matrix_residual=compressed,
                    parent=loss(prior),weighted_independent_average=loss(average),
                    sequential_min=min(y[0] for y in sequential),sequential_max=max(y[0] for y in sequential)),
        order=dict(trees=len(trial),sequential=len(sequential),maximum_weight_error=float(trials[:,0].max()),
                   maximum_score_error=float(trials[:,1].max()),maximum_objective_error=float(trials[:,2].max()),
                   orthogonal_min=float(trials[:,3].min()),orthogonal_max=float(trials[:,3].max())),
        lift=dict(protected_raw_peak=peak(keep@patch.T),weight_delta_norm=norm(patch),
                  gauge_drift=peak(patch.mean(axis=0)),maximum_centered_residual=physical_residual),
        invisible=dict(common=z.shape[1],centered_feature_null=3*(z.shape[1]-rank)),
        negative=negative(M,O,x,d,lp,ids,coord,parts))
    return field,diag

def greedy(x,group,n=12):
    # Independent pivots chosen within each source. No score or category is used.
    ids = []
    for g in range(4):
        available = np.flatnonzero(group==g)
        r = x[available].copy()
        for _ in range(n):
            lengths = np.linalg.norm(r,axis=1)
            j = int(np.argmax(lengths))
            check(lengths[j]>1e-10,"local geometry exhausted")
            ids.append(int(available[j]))
            axis = r[j]/lengths[j]
            for k in range(2):
                r -= np.outer(r@axis,axis)
            r[j] = 0
    check(len(set(ids))==4*n,"repeated pivot")
    return np.array(ids)


def bounded(solvers,source,k,z,w0,h,target,ids,group,anchor,radius=.05):
    # Post hoc constrained diagnostic. The virtual prior rows are not empirical observations.
    M,O = solvers
    x = h@z
    prior = w0@z
    preferred = anchor@z
    d = center(x@prior.T+target)
    coord = coordinate(source,k,z,w0,"bounded-ee-v1-"+str(radius)+"-"+digest(anchor))
    parts = [M.leaf(x[group==g],d[group==g],ids[group==g],coord) for g in range(4)]
    summary = checked_join(M.merge(M.merge(*parts[:2]),M.merge(*parts[2:])),coord,ids)
    anchor_loss = M.objective(summary,preferred)
    scale = float(np.sqrt(anchor_loss)/radius)
    check(scale>0,"no discrepancy")
    reg_x = scale*np.eye(x.shape[1])
    reg_d = scale*center(preferred.T)
    rid = np.arange(len(reg_x),dtype=np.int64)+2**61
    virtual = M.leaf(reg_x,reg_d,rid,coord)
    combo = checked_join(M.merge(summary,virtual),coord,np.r_[ids,rid])
    b,report = M.recover(combo,prior=prior,rcond=RC)
    obs = O.solve_observable_readout(np.vstack((x,reg_x)),log_softmax(np.vstack((d,reg_d))),
                                    prior=prior,rcond=RC,require_consistent=False)
    field = w0+(b-prior)@z.T
    deviation = norm(field-anchor)
    measured = M.objective(summary,b)
    penalty = M.objective(virtual,b)
    check(abs(measured+penalty-report["squared_objective"])<1e-9 and
          measured+penalty<=anchor_loss+1e-9 and deviation<=radius+1e-9 and
          peak(b-obs.field)<1e-9,"regularization")
    return field,dict(meaning="post_hoc_projection_only",data_rows=len(h),virtual_rows=len(rid),
                      central_peak=peak(b-obs.field),rank=report["rank"],lambda_root=scale,
                      anchor_loss=anchor_loss,radius=radius,actual_step=deviation,
                      physical_change=norm(field-w0),empirical_error=measured,
                      penalty=penalty,augmented_energy=report["squared_objective"],
                      orthogonal_energy=combo.residual_squared,
                      consistency=obs.diagnostics["consistent_at_tolerance"])

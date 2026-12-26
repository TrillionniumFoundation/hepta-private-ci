"""Nested screening on whole A dialogues via exact block ridge regression."""
from hashlib import sha256

import numpy as np

from ...model import check
from ...selection.scoring import rho
from ..contrasts import PAIRS, REACH
from ..probes import CHUNK, COLUMNS, P, design


BASE = 321
PAIRS_WIDTH = P-BASE
EYE = np.eye(len(PAIRS),dtype=bool)
BUDGETS = (4,8,16)


def folds(data):
    ids = np.flatnonzero(data.half==0)
    perm = np.random.default_rng(2412850).permutation(ids)
    assignment = np.full(len(data.half),-1,dtype=int)
    assignment[perm] = np.arange(len(perm))%2
    check(np.array_equal(assignment==-1,data.half==1),"wrong split")
    return [np.flatnonzero(assignment[data.ids]==k) for k in range(2)]


def project(x,y):
    """Normalizations and coefficients from the fitting fold only."""
    w = np.zeros((8,40,4))
    offset = np.zeros((8,4))
    for i,cols in enumerate(COLUMNS):
        for j,active in enumerate(cols):
            a = np.ones((len(y),len(active)+1))
            a[:,:-1] = x[:,active]
            theta = np.linalg.solve(a.T@a+4*np.eye(a.shape[1]),a.T@y)
            values = a @ theta
            scale = values.std() or 1.
            w[i,active//8,j] = theta[:-1]/scale
            offset[i,j] = (theta[-1]-values.mean())/scale
    return w,offset


def moments(data,rows,basis,validate):
    # Last coordinate is the label. Validation weights sum to one.
    a = np.zeros((P+1,P+1))
    if validate:
        ids = data.ids[rows]
        counts = np.bincount(ids)
        check(np.array_equal(counts[counts>0],np.bincount(data.ids)[np.flatnonzero(counts)]),
              "partial dialogue")
        weight = 1/np.sqrt(counts[ids]*np.count_nonzero(counts))
    for j in range(0,len(rows),CHUNK):
        idx = rows[j:j+CHUNK]
        x = design(data.x[idx].astype(float),basis)
        z = np.column_stack((x,data.y[idx]))
        if validate:
            z *= weight[j:j+len(idx),None]
        a += z.T@z
    if validate:
        check(abs(a[0,0]-1)<1e-10,"weights")
    else:
        a[:-1,:-1] += 4*np.eye(P)
    return a


def columns(mask):
    check(mask.shape==(len(PAIRS),) and mask.dtype==np.bool_,"edge mask")
    return np.flatnonzero(np.repeat(mask,16))


def direct(train,mask):
    ix = np.r_[np.arange(BASE),BASE+columns(mask)]
    block = train[np.ix_(ix,ix)]
    b = train[ix,-1]
    w = np.linalg.solve(block,b)
    err = float(np.max(np.abs(block@w-b)))
    check(err<1e-6,"ridge residual")
    coef = np.zeros(P)
    coef[ix] = w
    return coef,err


def reduce_system(train,test):
    """Profile out 321 shared coefficients, once for every mask."""
    g = train[:BASE,:BASE]
    rest = train[:BASE,BASE:]
    projection = np.linalg.solve(g,rest)
    schur = train[BASE:,BASE:]-rest.T@projection
    transform = np.vstack((-projection,np.eye(PAIRS_WIDTH+1)))
    loss = transform.T@test@transform
    return schur,loss


def risk(reduced,mask):
    schur,loss = reduced
    indices = columns(mask)
    if len(indices)==0:
        return float(loss[-1,-1])
    system = schur[np.ix_(indices,indices)]
    theta = np.linalg.solve(system,schur[indices,-1])
    idx = np.append(indices,-1)
    coeff = np.append(theta,-1.)
    return float(coeff@loss[np.ix_(idx,idx)]@coeff)


def direction(data,train_rows,valid_rows):
    check((data.half[data.ids[train_rows]]==0).all() and
          (data.half[data.ids[valid_rows]]==0).all() and
          len(np.intersect1d(data.ids[train_rows],data.ids[valid_rows]))==0,"crossfit leak")
    basis = project(data.x[train_rows],data.y[train_rows])
    train = moments(data,train_rows,basis,False)
    valid = moments(data,valid_rows,basis,True)
    reduced = reduce_system(train,valid)
    additive = risk(reduced,np.zeros(len(PAIRS),bool))
    single = np.array([risk(reduced,m) for m in EYE])
    rings = np.array([risk(reduced,m) for m in REACH])
    residuals = []
    for mask in (EYE[0],REACH[0],REACH[np.argmin(rings)],REACH[-1]):
        v = np.append(direct(train,mask)[0],-1.)
        residuals.append(abs(float(v@valid@v)-risk(reduced,mask)))
    check(max(residuals)<1e-9 and np.all(np.isfinite(rings)),"refit check")
    return additive-single,rings,dict(
        holdout_dialogues=len(np.unique(data.ids[valid_rows])),holdout_steps=len(valid_rows),
        additive=additive,selected=int(np.argmin(rings)),largest_direct_error=max(residuals),
        ring_range=[float(np.min(rings)),float(np.max(rings))],
        risk_stamp=sha256(rings.astype("<f8").tobytes()).hexdigest())


def screen(data):
    a,b = folds(data)
    gains,risks,meta = zip(direction(data,a,b),direction(data,b,a),strict=True)
    count = [m["holdout_dialogues"] for m in meta]
    gain = np.average(gains,axis=0,weights=count)
    exact = np.average(risks,axis=0,weights=count)
    surrogate = -(REACH @ gain)
    pick = dict(exact=int(np.argmin(exact)),worst=int(np.argmax(exact)),
                marginal=int(np.argmin(surrogate)))
    order = np.argsort(-gain,kind="stable")
    log = dict(folds=meta,fold_spearman=rho(*risks),edge_spearman=rho(*gains),
               rank_spearman=rho(surrogate,exact),gains=gain.tolist(),edge_order=order.tolist(),
               pick=pick,risks={k:float(exact[j]) for k,j in {**pick,"numeric":0}.items()},
               uniform_mean=float(exact.mean()),regret=float(exact[pick["marginal"]]-exact.min()))
    return pick,order,log


def masks(pick,order,synthetic):
    check(np.array_equal(np.sort(order),np.arange(28)),"ranking")
    result = {k:REACH[v] for k,v in {**pick,"numeric":0,"synthetic":synthetic}.items()}
    result.update(additive=np.zeros(28,bool),all=np.ones(28,bool))
    rng = np.random.default_rng(2412851)
    for b in BUDGETS:
        result[f"top{b}"] = np.isin(np.arange(28),order[:b])
        for j in range(12):
            result[f"random{b}_{j}"] = np.isin(np.arange(28),rng.choice(28,b,replace=False))
    for j,idx in enumerate(rng.choice(len(REACH),12,replace=False)):
        result[f"rings_{j}"] = REACH[idx]
    return result

"""Frozen policy evaluation with full integration over purchases and failures."""

import numpy as np

import certificate
import contracts
import exact_budget
import pooled


def moment(q):
    if q.ndim != 3 or q.shape[1:] != (4, 4) or not ((q >= 0) & (q <= 1)).all():
        raise ValueError("quality")
    if not np.isin(q[:, :, 0], [0., 1.]).all():
        raise ValueError("actual words only")
    gross = q.sum(2) / 8 + q.min(2) / 2
    return np.exp(-4 * gross)


def calibrate(root, signal, quality):
    a, u = contracts.estimate(root, signal, moment(quality), 1/8)
    return {"signals": a.tolist(), "table": u.tolist()}


def quote(counts, archive):
    """The only final input to pricing is the vector of observed root counts."""
    a, u = archive["signals"], archive["table"]
    s = pooled.solve(counts, np.asarray(a), np.asarray(u))
    record = s.report()
    interval = certificate.limits(record, a, u)
    if interval[1]-interval[0] > 10**7:
        raise ArithmeticError("duality")
    return {"allocation":record, "limits":interval}


def marginal(counts, state):
    n = np.asarray(counts)
    if n.shape != (4,) or n.dtype.kind not in "iu" or n.sum() <= 0 or n.min() < 0:
        raise ValueError("counts")
    if state in ("stop","half"):
        pi = np.zeros((4,9))
        if state=="stop":
            pi[:,0]=1
        else:
            if n.sum()%2:
                raise ValueError("half only defined for even panel")
            pi[:,:2]=.5
    else:
        r = state["allocation"]
        if r["counts"]!=n.tolist() or r["budget"]!=n.sum()//2:
            raise ValueError("different cohort")
        pi = np.asarray(certificate.mixture(r),float)/np.maximum(n,1)[:,None]
        pi[n==0,0]=1
    if (not np.allclose(pi.sum(1),1,rtol=0,atol=1e-14) or
            (n@pi) @ exact_budget.COST > n.sum()//2 + 1e-10):
        raise ArithmeticError("assignment")
    return pi


def settle(root, signal, scores, plan):
    if (root.shape!=signal.shape or root.shape!=(len(scores),) or
            not np.isin(root,range(4)).all() or not np.isin(signal,range(4)).all() or
            not np.isfinite(scores).all()):
        raise ValueError("tasks")
    x = scores[:,:,:4]
    m = moment(x)
    counts=np.bincount(root,minlength=4)
    pi=marginal(counts,plan)[root]
    # Include the fee on the order that fails.
    utility = (1-np.einsum("ij,ijd,id->i",pi,contracts.KERNEL[signal],m))/4
    payment = (pi*contracts.PAYMENT[signal]).sum(1)
    held = pi@exact_budget.COST
    if (payment>held+1e-14).any():
        raise ArithmeticError("unfunded")
    prob=np.einsum("ij,ijd->id",pi,contracts.CERTAINTY[signal])
    qualities=np.einsum("id,idk->ik",prob,scores)
    gross=(prob*(x.sum(2)/8+x.min(2)/2)).sum(1)
    second=(pi*contracts.UNITS[signal,:,:,2].sum(2)).sum(1)/64
    failure=payment/8
    extra=np.stack((gross-payment/128, payment, held, second, failure),axis=1)
    return utility, np.column_stack((qualities,extra,prob))


def aggregate(actor, root, signal, utility, people):
    """The caller supplies a fixed actor order shared by every policy."""
    if len(set(people))!=len(people) or not np.isin(actor,people).all():
        raise ValueError("actor order")
    index={p:i for i,p in enumerate(people)}
    group = np.array([index[x] for x in actor])
    where = group*16+4*root+signal
    n = len(people)*16
    rows = np.bincount(where,minlength=n).reshape(len(people),16)
    mass = np.bincount(where,weights=utility,minlength=n).reshape(len(people),16)
    if min(rows.sum(1))==0 or not np.isfinite(mass).all():
        raise ValueError("missing actors")
    return rows,mass


def risk(rows, mass):
    if (rows.shape!=mass.shape or rows.shape[-1]!=16 or (rows<0).any()
            or not (rows.sum(-1)>0).all() or (mass[rows==0]!=0).any()):
        raise ValueError("cell totals")
    n = rows.reshape(*rows.shape[:-1],4,4)
    q = mass.reshape(n.shape)/np.maximum(n,1)
    b = n.sum(-1)
    h = (n*q*(1-q)).sum(-1)/np.maximum(b,1)
    return (b*h*(1-h)).sum(-1)/b.sum(-1)


def resamples(person_count, n=32768, seed=919701):
    # Literal paired sampling of person indices, independent of sort order within a person.
    ids = np.random.default_rng(seed).integers(person_count,size=(n,person_count))
    where = (np.arange(n)[:,None]*person_count + ids).ravel()
    return np.bincount(where,minlength=n*person_count).reshape(n,person_count)


def draw(rows, mass, weights):
    if weights.ndim!=2 or weights.shape[1]!=len(rows) or (weights<0).any():
        raise ValueError("weights")
    return risk(weights@rows, weights@mass)


def contrast(panel, samples):
    """The first axis is matched seed. Recompute each J before averaging seeds."""
    if panel.ndim!=1 or samples.ndim!=2 or len(samples)!=len(panel):
        raise ValueError("seeds")
    means=samples.mean(0)
    low,high = np.quantile(means,[.025,.975],method="linear")
    return {
        "difference":float(panel.mean()), "seeds":panel.tolist(),
        "interval":[float(low),float(high)],
        "one_sided":float(np.quantile(means,.01,method="linear")),
        "positive_draws":int((means>0).sum()),
    }

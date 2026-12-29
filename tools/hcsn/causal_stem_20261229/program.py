"""Knowledge compiler. Only unit impulses and algebraic specifications enter the solve."""
import numpy as np
from protected import edit
from stem import F, check, HEADS


def knowledge(x, m):
    """Signed evidence, confidence, peer view, cost, availability, utility, novelty, budget.
    Heads are competing continuous scores, not execution or access grants.
    """
    v, c, peer, cost, avail, utility, novelty, budget = np.split(x, 8, axis=-1)
    percept = v
    forecast = .5+.45*m
    control = (.5*m+.25*utility-.25*cost)
    verify = .5*c+.25*peer+.25*v-.5*cost
    action = .5*control+.25*verify+.125*(budget+avail)-.25
    learning = .5*(v-m)+.25*novelty+.25*c
    return np.stack((percept, m, forecast, control, verify, action, learning), axis=-2)


def reference(x):
    memory = np.zeros(x.shape[:2]+(4,), np.float64)
    m = 0.
    for i in range(x.shape[1]):
        m = .75*m+.25*x[:,i,:4]
        memory[:,i] = m
    return knowledge(x, memory)


def prompts():
    # The sign difference recovers the odd response, cancelling constant offsets.
    x = np.zeros((65, 7, 32), F)
    x[:32,0] = np.eye(32)
    x[32:64] = -x[:32]
    return x


def compile_heads(model, keys, *, lags=(0,1), budget=160):
    """A new minimum-change field for each temporal constraint group."""
    x = prompts()
    desired = reference(x).reshape(65, 7, 28)
    h = np.asarray(keys, F)
    w = np.zeros((28, model.d+1), F)
    w[8:12,-1] = .5
    w[20:24,-1] = -.25
    keep = np.zeros((1,model.d+1), F)
    keep[0,-1] = 1.
    stages = []
    for k in lags:
        n = 32 if k <= 1 else 4
        a = (h[:n,k]-h[32:32+n,k])*.5
        y = (desired[:n,k]-desired[32:32+n,k])*.5
        w, stats = edit(w, a, y, keep, max_norm=budget)
        keep = np.vstack((keep, a))
        stages.append(dict(lag=k, **stats))
    model.head = w
    return stages


def pick(scores, legal, *, margin=.04):
    """Four proposals plus mandatory abstain (4), never an action execution."""
    s = np.asarray(scores)
    valid = np.asarray(legal)
    check(s.shape == valid.shape and s.shape[-1] == 4 and valid.dtype == bool and
          np.isfinite(s).all() and np.isfinite(margin) and margin > 0, "invalid proposal")
    values = np.where(valid, s, -np.inf)
    top = np.argmax(values, axis=-1)
    best = np.max(values, axis=-1)
    second = np.maximum(0, np.sort(values, axis=-1)[...,-2])
    return np.where(best-second >= margin, top, 4)


def episodes(seed, n, t):
    """Synthetic compositional cases. Labels are only produced by reference()."""
    rng = np.random.default_rng(seed)
    x = rng.uniform(-1, 1, (n,t,32)).astype(F)
    x[:,:,4:8] = rng.integers(0,2,(n,t,4))
    x[:,:,:4] *= x[:,:,4:8]
    x[:,:,12:16] = np.abs(x[:,:,12:16])
    x[:,:,16:20] = rng.integers(0,2,(n,t,4))
    x[:,:,24:32] = np.abs(x[:,:,24:32])
    return x


def measure(x, outputs):
    y = reference(x)
    target, got = [pick(a[:,:,5], x[:,:,16:20].astype(bool)) for a in (y, outputs)]
    nonempty = target != 4
    return dict(mae={name:float(err) for name,err in
                     zip(HEADS,abs(y-outputs).mean(axis=(0,1,3)))},
                max_abs=float(abs(y-outputs).max()),
                action_match=float(np.mean(target==got)),
                target_nonabstain=int(nonempty.sum()),
                correct_nonabstain=int(((target==got)&nonempty).sum()),
                false_proposal=int(((got!=4)&~nonempty).sum()),
                predicted_nonabstain=int((got!=4).sum()))

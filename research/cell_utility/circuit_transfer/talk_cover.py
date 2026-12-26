"""Fit a joint distribution on tool masks. Optimize coverage at fixed cardinality."""
import numpy as np

from talk_design import D, N, code, need
from talk_fit import init, ridge

BUDGETS = (2, 4, 6)
MASK = np.arange(1 << N)
BITS = ((MASK[:,None] >> np.arange(N)) & 1).astype(np.float64)
SIZE = BITS.sum(axis=1).astype(np.int64)
OPTIONS = {k:MASK[SIZE == k] for k in BUDGETS}
SUBSET = ((MASK[:,None] & MASK[None,:]) == MASK[:,None]).astype(np.float64)


def solve_joint(x, labels):
    rhs = np.zeros((len(MASK),D))
    np.add.at(rhs, labels, x)
    return ridge(x,rhs.T,moments=True)


def softmax(score):
    ex = np.exp(score-score.max(axis=1,keepdims=True))
    return ex/ex.sum(axis=1,keepdims=True)


def train_joint(x, labels, seed):
    rng = np.random.default_rng(seed)
    params = [init(rng,D-1,48),init(rng,48,len(MASK))]
    m,v = [[np.zeros_like(p) for p in params] for _ in range(2)]
    step = 0
    for _ in range(8):
        order = rng.permutation(len(x))
        for i in range(0,len(x),256):
            ix = order[i:i+256]
            batch = x[ix]
            hidden = np.tanh(batch@params[0])
            active = np.column_stack((hidden,np.ones(len(batch))))
            err = softmax(active@params[1])
            err[np.arange(len(ix)),labels[ix]] -= 1
            err /= len(ix)
            grads = [batch.T@((err@params[1][:-1].T)*(1-hidden**2)),active.T@err]
            step += 1
            for p,a,b,g in zip(params,m,v,grads,strict=True):
                a *= .9
                a += .1*g
                b *= .999
                b += .001*g*g
                p -= .003*(a/(1-.9**step))/(np.sqrt(b/(1-.999**step))+1e-8)
    return params


def predict_joint(params, x):
    active = np.column_stack((np.tanh(x@params[0]),np.ones(len(x))))
    return softmax(active@params[1])


def budget(scores, b):
    pos = OPTIONS[b]
    return pos[np.argmax(scores[:,pos],axis=1)]


def rank_only(probs, k):
    top = np.argsort(-probs,axis=1,kind="stable")[:,:k]
    return (1<<top).sum(axis=1)


def coverage(matrix):
    """Subset zeta transform along the final axis in O(N 2^N)."""
    need(matrix.ndim == 2 and matrix.shape[1] == len(MASK))
    out = np.array(matrix,copy=True,order="C")
    for j in range(N):
        pairs = out.reshape(len(out),-1,2,1<<j)
        pairs[:,:,1] += pairs[:,:,0]
    return out


def diagnostics(x, target, weight):
    # All 246 budget-specific regressions should agree without refitting W.
    opts = np.concatenate(list(OPTIONS.values()))
    marginal = ridge(x,target)
    a = float(np.abs(weight@BITS-marginal).max())
    all_rhs = SUBSET[code(target)][:,opts]
    explicit = ridge(x,all_rhs)
    b = float(np.abs(coverage(weight)[:,opts]-explicit).max())
    c = float(np.abs(coverage(weight)-weight@SUBSET).max())
    need(max(a,b,c) <= 1e-8)
    return dict(marginal=a, budgets=b, transform=c, checked=len(opts))


def assess(y, predicted, order, reference):
    truth = code(y)
    need(len(truth) == len(predicted))
    exact = int(np.sum(predicted==truth))
    output = {}
    for k in BUDGETS:
        actions = order[k]
        base = reference[k]
        need(np.all(SIZE[actions]==k) and np.all(SIZE[base]==k))
        okay = (actions&truth) == truth
        good = (base&truth) == truth
        output[str(k)] = dict(all=int(okay.sum()),active=int((okay & (truth!=0)).sum()),
                              overlap=int(SIZE[actions&base].sum()),
                              matched=int(SIZE[actions&truth].sum()),
                              recovered=int((okay & ~good).sum()),lost=int((~okay & good).sum()),
                              different=int((actions!=base).sum()),
                              reference=int(good.sum()))
    conflicts = [int(np.sum((order[k]&order[j]) != order[k])) for k,j in ((2,4),(4,6),(2,6))]
    return dict(exact=exact,budget=output, conflicts=conflicts)


def joint_report(y, scores, reference):
    values = coverage(scores)
    candidates = {k:budget(values,k) for k in BUDGETS}
    result = assess(y,scores.argmax(axis=1),candidates,reference)
    own = {k:rank_only(scores@BITS,k) for k in BUDGETS}
    result["own_marginals"] = assess(y,code(scores@BITS >= .5),own,reference)
    result["negative"] = int((scores.min(axis=1)<-1e-10).sum())
    need(np.max(np.abs(scores.sum(axis=1)-1)) < 1e-7)
    return result


def example():
    # One-mask and two-mask optima need not nest. Also refute ordering by marginals.
    scores = np.zeros((1,len(MASK)))
    scores[0,[3,28,44,52]] = [.34,.22,.22,.22]
    v = coverage(scores)
    return dict(best=[int(budget(v,k)[0]) for k in BUDGETS],
                top=[int(rank_only(scores@BITS,k)[0]) for k in BUDGETS])

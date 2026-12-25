"""Private scoring path, never called by the controller."""
import numpy as np
from fusion import EMPTY, IDX, CAP, inc

METRICS = ["moment","correct","read","reset","repair","damage","discard","slots","read2"]


def score_row(plan, row, initial, signal, truth, actual, read_scale=1., reset_scale=1., refined=None):
    """Sum both branches at every service reveal, using the realized signal if bought."""
    out = np.zeros(len(METRICS))
    def walk(node, weight, x, elapsed=0, review=0, signal=signal):
        while True:
            event = node.event(row, signal if review else None)
            kind = event[0]
            if kind == "follow":
                node = event[1]
            elif kind == "packet":
                _,m,p,yes,no = event
                walk(yes,weight*p,inc(x,m),elapsed+1,review,signal)
                weight *= 1-p
                elapsed += 1
                node = no
            elif kind == "read":
                review = elapsed
                elapsed += 1
                if refined is None:
                    node = event[1]
                else:
                    node, signal = refined.buy(event[2],event[3])[1][1], 0
            else:
                break
        changed = (kind == "reset")
        code = event[1] if changed else initial
        if changed:
            m,p = event[2:4]
            value = actual[0,code,truth]
            if m >= 0:
                value += p*(actual[IDX[inc(EMPTY,m)],code,truth]-value)
            elapsed += 1+int(m>=0)
        elif kind == "fixed":
            value = event[1] @ actual[:,code,truth]
            elapsed = CAP  # reserved slots for fixed plans, even for a shorter queue
        elif kind == "commit":
            value = actual[IDX[x],code,truth]
        else:
            raise ValueError(kind)
        if elapsed > CAP:
            raise ArithmeticError("budget")
        value *= (read_scale if review else 1.) * (reset_scale if changed else 1.)
        hit = code == truth
        out[:] += weight*np.asarray((value,hit,review>0,changed,changed and hit,
                           changed and initial==truth,changed*sum(x),elapsed,review==2))
    walk(plan,1.,EMPTY)
    return out


def evaluate(solver, policies, signals, truth, actual, refined=None):
    scores = {}
    for name,plan in policies.items():
        scores[name] = np.array([
            score_row(plan,i,c,s,t,actual,solver.read_scale,solver.reset_scale,refined)
            for i,(c,s,t) in enumerate(zip(solver.code,signals,truth,strict=True))])
    return scores


def compare(records, seed=71553991, draws=2000):
    names = list(records)
    n = len(records[names[0]])
    metric = np.stack([records[name][:,0] for name in names],1)
    ce = -.5*np.log(metric.mean(0))
    adaptive = names.index("adaptive")
    bootstrap = []
    rng = np.random.default_rng(seed)
    for i in range(0,draws,50):
        ix = rng.integers(n,size=(min(50,draws-i),n))
        scores = -.5*np.log(metric[ix].mean(1))
        bootstrap.extend(scores[:,[adaptive]]-scores)
    limits = np.quantile(bootstrap,[.025,.975],axis=0)
    summary = {}
    for j,name in enumerate(names):
        summary[name] = dict(zip(METRICS[1:],records[name].mean(0)[1:].tolist()))
        summary[name].update(ce=float(ce[j]),adaptive_minus=[float(ce[adaptive]-ce[j]),*limits[:,j].tolist()])
    return summary

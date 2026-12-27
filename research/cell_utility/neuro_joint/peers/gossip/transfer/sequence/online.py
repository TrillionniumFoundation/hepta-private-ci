"""Local policy sees neither archive metadata nor future labels."""
import numpy as np

from ..selector import check


RIDGE = .25


def release_terms(refit, differences, visible):
    """Called only after a visible trial has settled. Rows x receivers x candidates."""
    check(differences.shape[:2] == refit.shape and refit.shape[0] == len(visible) > 0
          and ((visible==0) | (visible==1)).all(), "invalid settlement")
    residual = visible[:,None]-refit
    a = (differences**2).mean(axis=0)
    b = (differences * residual[...,None]).mean(axis=0)
    return a,b


def choose(a,b):
    return np.clip((RIDGE/2+b)/(RIDGE+a),0.,1.)


class Gate:
    """The leading axes are separate simulations. No statistic crosses a stream."""
    def __init__(self, shape):
        self.a = np.zeros(shape)
        self.b = np.zeros(shape)
        self.issued = 0
        self.seen = set()

    def settle(self, index, a, b):
        check(0 <= index < self.issued and index not in self.seen, "duplicate or unissued settlement")
        check(a.shape == b.shape == self.a.shape and np.isfinite(a).all() and np.isfinite(b).all()
              and np.all((a>=0)&(a<=1+1e-10)) and np.all(b*b <= a+1e-12), "bad moments")
        self.seen.add(index)
        self.a += a
        self.b += b

    def begin(self):
        self.issued += 1
        ftrl = choose(self.a,self.b)
        weighted = 1/(1+np.exp(-8*(2*self.b[...,0]-self.a[...,0])))
        return ftrl,weighted


def replay(plan, count, disclose):
    gate = Gate((count,2))
    primary, logistic = [], []
    for t, allowed in enumerate(plan.release):
        for previous in allowed:
            # Trust the fixture's clock. Never pass the current trial to disclose.
            check(previous < t, "premature feedback")
            gate.settle(previous, *disclose(plan.order[previous]))
        p, w = gate.begin()
        primary.append(p)
        logistic.append(w)
    check(len(gate.seen) == plan.info["before_final_start"], "missing receipt")
    return np.stack(primary), np.stack(logistic)

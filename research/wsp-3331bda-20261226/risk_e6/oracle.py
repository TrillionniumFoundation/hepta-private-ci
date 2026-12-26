"""Finite graph certificate for a *single pooled* CVaR threshold.

Inputs are the original physical graph with binary64 edge fees and posteriors
read as exact fractions. No reward, label or sampled future enters a policy.
"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import heapq
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from dataclasses import dataclass
import math

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "neuron_evidence"))
assert sha256((ROOT / "neuron_evidence/experiment.py").read_bytes()).hexdigest() == (
    "2c115f0bf53766671f0e6ca73ebddd11bdf59778dcc6f5c63ce79a208289e19c")
import experiment as ex
from experiment import np, context, worlds, risk, CTX, BASE, MODEL, OWN, ENUM

S = 10**8
MAX_CALLS = 7
COST = F(1,100)
MONEY = S//100


@dataclass
class Graph:
    tick: list
    law: dict
    p: list
    aug: dict
    baseline: bytes
    forced: bytes
    belief: bytes
    shifted: bytes
    raw_error: float = 0.

    def score(self, actions):
        return risk.policy_pmf(self.law, self.p, self.aug, actions, Counter())


def build(public, law, policy=True):
    """Only use public inputs, the prescribed transition law and observable history."""
    states, graph, p, residual = worlds.graph(CTX, BASE, law, ENUM, public, MODEL)
    aug = risk.augment(graph, states, Counter())
    base, forced, belief, shifted, err = [], [], [], [], 0.
    if policy:
        for i,s in enumerate(states):
            pred = BASE.predict(public,s)
            q = pred["q"]
            err = max(err, abs(pred["bank"][7] - float(p[i])))
            base.append(int(np.argmax(np.where(graph["masks"][i], q, -np.inf))))
            forced.append(max((0,4,5),key=q.__getitem__))
            d = 2*p[i]-1
            belief.append([*q[:4],float(-d),float(d)])
        assert err < 1e-12
        def pick(q,i):
            return int(np.argmax(np.where(graph["masks"][i],q,-np.inf)))
        for i,fee in aug["keys"]:
            # Use the observable sum of already charged (binary64) edge fees.
            shift = risk.terms(fee,F(1))[1]
            d = 2*p[i]-1
            shifted.append(pick([*belief[i][:4],float(-d-shift),float(d-shift)],i))
        base, forced, belief = (bytes(x[i] for i,_ in aug["keys"]) for x in
            (base,forced,[pick(q,i) for i,q in enumerate(belief)]))
    out = Graph([states[i]["tick"] for i,f in aug["keys"]],graph,p,aug,
                bytes(base),bytes(forced),bytes(belief),bytes(shifted),residual)
    # Visible graph and key ordering must match when transferring an action array.
    out.binding = sha256(context.canonical(
        [states,graph["masks"],[(i,str(f)) for i,f in aug["keys"]]]).encode()).hexdigest()
    out.max_posterior_bank_error = err
    return out


def bellman(g, eta, mode="full"):
    """Exact backward induction, with independent action and objective controls."""
    assert mode in ("full", "fixed_terminal", "no_fees", "neutral")
    eta = F(eta)
    assert -1 <= eta <= 3
    lam = 0 if mode=="neutral" else 5

    def utility(r):
        return r - lam*max(-r-eta,0)

    keys = g.aug["keys"]
    values = [None]*len(keys)
    acts = bytearray(len(keys))
    for n in reversed(range(len(keys))):
        i,c = keys[n]
        if mode == "no_fees":
            c = F(0)
        p = g.p[i]
        lo,high = utility(-1-c),utility(1-c)
        q = {0:utility(-c),4:high-p*(high-lo),5:lo+p*(high-lo)}
        if mode=="fixed_terminal":
            q = {g.forced[n]:q[g.forced[n]]}
        for a in (1,2,3):
            edges = g.aug["edges"][n][a]
            if edges:
                q[a] = sum(w*values[j] for w,j,_ in edges)
        acts[n] = min(q,key=lambda a:(-q[a],a))
        values[n] = q[acts[n]] - COST
    return bytes(acts),values[0]-(eta/4 if lam else 0)


def verify(g, eta, a, root):
    """Original pinned rational teacher, objective check and label PMF."""
    actual = g.score(a)
    assert root == risk.support_value(actual,eta)-eta/4
    ref,_,val = risk.teacher(g.law, g.p, g.aug, eta, Counter())
    assert val-eta/4 == root and a == ref
    return actual


def ceil_div(x,y):
    return -((-x)//y)


def fdown(v):
    return (v.numerator*S)//v.denominator


def fup(v):
    return ceil_div(v.numerator*S,v.denominator)


def array(x):
    return np.asarray(x,dtype=np.int64)


class Envelope:
    """Upward-rounded Bellman envelope over a real interval of eta.

    All multiplications in arrays are signed int64. |terminal numerator| <=
    (4*3+20*4+3)*S*S=95e16. A signed expectation uses at most three
    terms of absolute size <= 26*S*S. Bounds are checked before conversion.
    """
    def __init__(self, panel, fixed_terminal=False):
        assert 0 < len(panel) <= 100000
        roots, fees, success, mode = [], [], [], []
        layers = [[] for _ in range(MAX_CALLS)]
        for g in panel:
            offset = len(fees)
            roots.append(offset)
            assert g.tick[0]==0
            for n,(i,fee) in enumerate(g.aug["keys"]):
                assert 0<=fee<=2 and 0<=g.p[i]<=1 and 0<=g.tick[n]<MAX_CALLS
                assert all(g.law["masks"][i][a] for a in (0,4,5))
                fees.append(fdown(fee))
                p = g.p[i]
                t = g.forced[n] if fixed_terminal else -1
                assert t in (-1,0,4,5)
                mode.append(t)
                success.append(fup(p if t==5 else 1-p if t==4 else max(p,1-p)))
                for a in (1,2,3):
                    row = g.aug["edges"][n][a]
                    assert bool(row) == bool(g.law["masks"][i][a])
                    if not row:
                        continue
                    assert len(row)<=3 and sum(p0 for p0,_,_ in row)==1
                    child, low, high = [0]*3,[0]*3,[0]*3
                    for j,(p0,k,cost) in enumerate(row):
                        assert 0<=p0<=1 and g.tick[k]==g.tick[n]+1
                        assert fee+cost==g.aug["keys"][k][1]
                        child[j], low[j], high[j] = offset+k, fdown(p0), fup(p0)
                    layers[g.tick[n]].append((offset+n,child,low,high))
        self.fee, self.p, self.mode, self.roots = map(array,(fees,success,mode,roots))
        self.layers = [tuple(map(array,zip(*layer))) for layer in reversed(layers) if layer]
        self.denom = S*len(roots)
        self.fixed = fixed_terminal

    def upper(self,left,right):
        """One upper bound on the best mixture objective in [left/S,right/S]."""
        assert -S<=left<=right<=3*S
        c,p = self.fee,self.p
        x = np.clip(c,left,right)
        abstain = ceil_div(-4*c-20*np.maximum(c-x,0)-x,4)
        # The sign with larger posterior weakly dominates at every eta.
        u = np.clip(np.where(20*p>=19*S,c-S,c+S),left,right)
        good = 4*(S-c)-20*np.maximum(c-S-u,0)-u
        bad = -4*(S+c)-20*np.maximum(c+S-u,0)-u
        submit = ceil_div(p*good+(S-p)*bad,4*S)
        v = (np.where(self.mode==0,abstain,submit) if self.fixed
             else np.maximum(abstain,submit)) - MONEY
        for src,child,low,high in self.layers:
            z = v[child]
            assert np.max(np.abs(z)) <= 26*S
            bound = ceil_div((z*np.where(z>=0,high,low)).sum(1),S)-MONEY
            np.maximum.at(v,src,bound)
        assert np.max(np.abs(v)) <= 26*S
        return int(v[self.roots].sum())

    def search(self,tol=F(1,1000000),limit=512):
        """Maintain a complete partition. The eventual lower bound is exact-policy PMF."""
        queue, points = [], {}
        def split(l,r):
            if l not in points:
                points[l] = self.upper(l,l)
            if r not in points:
                points[r] = self.upper(r,r)
            key = self.upper(l,r)
            assert key >= max(points[l],points[r])-MAX_CALLS
            heapq.heappush(queue,(-key,l,r))
        split(-S,0)
        split(0,S)
        split(S,3*S)
        loops = 0
        while loops < limit:
            upper,l,r = queue[0]
            if -upper-max(points.values()) <= tol*self.denom or r-l<=1:
                break
            heapq.heappop(queue)
            mid = (l+r)//2
            split(l,mid)
            split(mid,r)
            loops += 1
        cells = sorted((l,r,-u) for u,l,r in queue)
        assert cells[0][0]==-S and cells[-1][1]==3*S
        assert all(v[1]==w[0] for v,w in zip(cells,cells[1:]))
        best = max(points,key=lambda z:(points[z],-abs(z-S),-z))
        return F(best,S),F(-queue[0][0],self.denom),cells

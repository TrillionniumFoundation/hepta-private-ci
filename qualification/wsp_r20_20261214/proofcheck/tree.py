"""Independent small-tree oracle. Leaves fold actual reward strings backwards.
No interval state, Lipschitz interpolation or grid is used by the oracle.
"""
import json
import os
import sys
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

if not __debug__:
    raise RuntimeError("run with assertions enabled")
sys.dont_write_bytecode = True
os.environ["OPENBLAS_NUM_THREADS"] = "1"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "utility"))
import numpy as np
import adversary
import law
import replay

G = Q(15, 16)
UNIT = 2**24


def clip(x, a=-4, b=4):
    return min(max(x, a), b)


def fold(path):
    u = Q(0)
    for y in reversed(path):
        u = clip(y + G * u)
    return u


def example(name):
    # Every element is (successor, Call, Put). No-input has only WAIT.
    if name == "branch":
        source = [
            [[(1, 0, 0)], [(1, Q(7, 3), -5), (2, Q(-5, 2), Q(3, 7))],
             [(1, -2, 3), (0, 4, -8)]],
            [[(2, 0, 0)], [(2, 7, Q(-1, 9)), (0, -8, 3)], [(1, 2, -3)]],
            [[(1, 0, 0), (2, 0, 0)], [(2, Q(-3, 4), Q(1, 3))],
             [(0, 4, -5), (1, Q(-7, 2), Q(5, 6))]],
            [[(1, 0, 0)], [(1, -10, 8), (1, Q(3, 2), -2)], [(2, Q(1, 5), 1)]],
        ]
    elif name == "ties":
        source = [[[(1, 0, 0)], [(1, 0, 0), (2, 0, 0)], [(1, 0, 0)]] for i in range(4)]
    elif name == "saturated":
        source = [[[(1, 0, 0)], [(2, Q(31, 4), Q(-31, 4)), (1, -8, -8)],
                   [(1, 14, -12)]] for i in range(4)]
    elif name == "reset":
        source = [[[(1, 0, 0)], [(1, Q(1, 2), Q(-1, 2))],
                   [(1, Q(-1, 2), Q(1, 2))]] for i in range(4)]
    elif name == "opposed":
        source = [[[(1, 0, 0)], [(1, 3, -1), (1, -1, 3)], [(1, -1, -1)]] for i in range(4)]
    else:
        raise ValueError(name)
    return [[(int(ns), Q(r), Q(p)) for ns, r, p in block[min(state, 2)]]
            for block in source for state in range(9)]


def as_float(spec):
    return [(np.array([x[0] for x in event], dtype=np.int32),
             np.array([[float(x[1]), float(x[2])] for x in event], dtype=float))
            for event in spec]


def tree(spec, horizon, eps, start_time, first, rights, bounds, policy=None):
    """Observe the selected action, then the event, then choose the continuation.

    A prefix is retained literally until the leaf. At each inner node enumerate
    one contamination vertex per possible event and select the worst vertex.
    """
    @lru_cache(None)
    def node(t, state, budget, path, pair):
        if t == horizon:
            return (clip(fold(path), *bounds),)
        choices = (0, 1, 2) if state and budget else (0,)
        if policy is not None:
            l, h = pair
            ix = h * (h + 1) // 2 + l
            pick = int(policy.W[t, state, budget, ix])
            if pick == 2:
                return (clip(fold(path), *bounds),)
            pick = {0: 0, 1: 1, -1: 2}[pick]
            assert pick in choices
            choices = (pick,)
        values = []
        for action in choices:
            branches = []
            remaining = budget - int(action != 0)
            if (t + 1) % 4 == 0:
                remaining = 2
            for event in spec[9 * (t % 4) + state]:
                reward = event[action] if action else Q(0)
                next_pair = None
                if policy is not None and t + 1 < horizon:
                    next_pair = law.memory(policy.n, *pair, float(reward),
                                           policy.L[t + 1, event[0], remaining])
                tail = node(t + 1, event[0], remaining, path + (reward,), next_pair)
                branches.append(max(tail))
            uniform = Q(1, len(branches))
            likelihood = (1 - eps) * uniform
            scores = [sum((likelihood + (eps if k == j else 0)) * y
                          for j, y in enumerate(branches)) for k in range(len(branches))]
            values.append(min(scores))
        return tuple(values)

    pair = tuple(int((x + 4) * policy.n / 8) for x in bounds) if policy is not None else None
    return node(start_time, first, rights, (), pair)


def robust_values(f, spec, T, n, eps):
    ptr = np.cumsum([0] + list(map(len, spec)), dtype=np.int32)
    events = [ev for block in spec for ev in block]
    succ = np.array([event[0] for event in events], dtype=np.int32)
    # Exact rational ceiling, not conversion via binary floating point.
    up = lambda x: -((-x.numerator) // x.denominator)
    rew = np.array([[up(UNIT * clip(r, -8, 8)) for r in ev[1:]] for ev in events], dtype=np.int64)
    out = np.full((T, 9, 3, 3), -999 * UNIT, dtype=np.int64)
    f(T, 9, n, eps, ptr, succ, rew, out)
    return out


def assess(solve, robust, name, T, n):
    spec = example(name)
    prog = law.program(solve, as_float(spec), n, T)
    tested = tested_actions = 0
    max_error = max_witness_gap = 0.
    last = None
    roots = []
    # Cover all internal nodes, rights and non-padded states. Full enumeration of
    # every grid pair on small trees, root plus interior/singleton pairs otherwise.
    pairs = [(l, h) for h in range(n+1) for l in range(h+1)]
    if T > 4:
        pairs = [(0,n), (1,n-1), (0,n//2), (n//2,n), (1,1)]
    for t in range(T):
        for s in range(3):
            for b in range(3):
                for l, h in pairs:
                    k = h * (h + 1) // 2 + l
                    interval = (Q(8*l, n)-4, Q(8*h, n)-4)
                    oracle = max(tree(spec, T, Q(0), t, s, b, interval))
                    witness = tree(spec, T, Q(0), t, s, b, interval, prog)[0]
                    lower = prog.L[t,s,b,k]
                    upper = prog.U[t,s,b,k]
                    assert witness <= oracle
                    deficit = max(float(lower) - float(witness), float(oracle) - float(upper), 0.)
                    assert deficit < 3e-11, (name, t,s,b,l,h, lower, witness, oracle, upper)
                    max_error = max(max_error, deficit)
                    max_witness_gap = max(max_witness_gap, float(oracle - witness))
                    tested += 1
    for eps in [0, 165, 2500, 5000, 10000]:
        upper = robust_values(robust, spec, T, n, eps)
        for t in range(T):
            for s in range(3):
                for b in range(3):
                    scores = tree(spec, T, Q(eps, 10000), t, s, b, (-4,4))
                    for act, val in enumerate(scores):
                        assert val <= Q(int(upper[t,s,b,act]), UNIT), (name,t,s,b,act,val)
                        tested_actions += 1
                    if t == 0 and s == 1 and b == 2:
                        roots.append(dict(eps=eps, exact=str(max(scores)), upper=int(upper[t,s,b].max())))
        if last is not None:
            assert np.all(upper <= last)
        last = upper
    if name == "reset":
        assert Q(roots[0]["exact"]) == (1 + G + G**4 + G**5) / 2
    if name == "opposed":
        assert Q(roots[-1]["exact"]) == 0 and Q(roots[0]["exact"]) == 1
    return dict(name=name, horizon=T, n=n, intervals=tested, robust_actions=tested_actions,
                max_floating_violation=max_error, max_policy_suboptimality=max_witness_gap, roots=roots)


def replay_cases():
    out = {}
    acts = np.array([1, -1, 0, 0, 1, 0, 0, 1])
    payments = np.zeros((8, 3, 2))
    payments[:, :, 0] = np.array([1., 3., -2., 9., -1., 0., -7., 3.])[:,None]
    for name, j in [("full", None), ("gap", 4), ("untraded_gap", 2)]:
        y = payments.copy()
        if j is not None:
            y[j] = np.nan
        ans = replay.score(acts, y, 1, 0.)
        valid = [None if k == j and a else int(a * payments[k, 1, 0]) for k,a in enumerate(acts)]
        lower, upper = [[Q(r) if r is not None else Q(bound) for r in valid] for bound in (-8, 8)]
        truth = [sum(r or 0 for r in valid), float(fold(lower)), float(fold(upper)),
                 float(fold(lower[:4]) + fold(lower[4:])), valid.count(None), 3, 1]
        assert np.allclose(ans, truth, atol=1e-12, rtol=0)
        out[name] = truth
    # Force the compiled controller to exercise every available right. Gap causes
    # early exit in both day and hour modes. V8 is the historical exception.
    simple = SimpleNamespace(S=2, t=900000 * np.arange(8), s=np.ones(8, dtype=int),
                             y=payments, base=np.tile([0,1,1], (8,1)))
    head = SimpleNamespace(n=2, S=2, T=8, W=np.zeros((8,2,3,6)), L=np.zeros((9,2,3,6)))
    head.W[:,:,1:] = 1
    regular = law.decide(simple, np.arange(8), head, "joint")
    assert regular.tolist() == [1,1,0,0,1,1,0,0]
    simple.y[1,1] = np.nan
    for mode in ("joint", "hour", "forget"):
        assert law.decide(simple, np.arange(8), head, mode).tolist() == [1,1,0,0,0,0,0,0]
    assert law.decide(simple, np.arange(8), None, "v8").tolist() == regular.tolist()
    return out


def main():
    solve = law.compile_solver()
    robust = adversary.build()
    rows = [assess(solve, robust, *case) for case in [
        ("branch", 4, 4), ("branch", 5, 8), ("saturated", 4, 4), ("reset", 8, 4),
        ("opposed", 1, 8), ("ties", 3, 4)]]
    out = dict(tree=rows, replay=replay_cases(),
               total_intervals=sum(r["intervals"] for r in rows),
               total_robust_actions=sum(r["robust_actions"] for r in rows))
    (HERE / "tree.json").write_text(json.dumps(out, indent=2) + "\n")
    print(out["total_intervals"], out["total_robust_actions"])


if __name__ == "__main__":
    main()

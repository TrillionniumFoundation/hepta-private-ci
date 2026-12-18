"""Train occupied-query value targets under a nested, account-held-out scheduler."""
from heads import (K, N, X, active, bits, d, encode, evaluate, expanded, np, readout,
                   srcbit, t, teachers)
from r15gate import choose, decode, replay, reward
from sklearn.ensemble import ExtraTreesRegressor


def third_level(h, v):
    # Validation fold v needs a scheduler trained on accounts outside both h and v.
    valid = (K != h) & (K != v)
    pay = np.zeros((N, 4, 2), int)
    for w in set(range(5)) - {h, v}:
        ids = np.flatnonzero(K == w)
        for j, bit in enumerate(bits):
            fit = np.flatnonzero(valid & (K != w) & (srcbit == bit))
            score = decode(encode(X[ids] @ readout(fit)))
            for mode in range(2):
                if mode:
                    score[:, 0] = -65536
                pay[ids, j, mode] = reward(evaluate(ids, score), 1) - 64 * (~active[ids])
    return pay


def occupied(h, tr, peers, mem, inner):
    slots = np.flatnonzero(np.isin(teachers, peers))
    mode = np.empty(len(tr), int)
    for v in set(range(5)) - {h}:
        fit = tr[K[tr] != v]
        at = K[tr] == v
        target = inner[tuple(sorted([h, v]))][fit][:, slots].reshape(len(fit), 6)
        tree = ExtraTreesRegressor(n_estimators=32, min_samples_leaf=16, random_state=1700+h)
        pred = tree.fit(expanded[fit], target).predict(expanded[tr[at]])
        mode[at] = choose(pred, [True]*3)
    ask = mode >= 0
    # Different histories for all 3 source copies, same charged query positions and modes.
    table = np.array([decode(mem[tr,j]) for j in slots])
    payoff = np.column_stack([reward(replay(tr, table, np.where(ask, 2*j + mode%2, -1)), ask)
                              for j in range(3)])
    return mode, payoff


def counsel(tr, gains, mode, te, schedule):
    use = mode >= 0
    x = np.column_stack([expanded[tr[use]], mode[use] % 2])
    z = np.column_stack([expanded[te], schedule % 2])
    target = gains[use] - gains[use].mean(1, keepdims=True)
    prior = target.mean(0, keepdims=True)
    domain = np.array([target[d[tr[use]] == tag].mean(0) for tag in ('airline','retail')])
    candidates = {'constant': np.broadcast_to(prior,(len(te),3)),
                  'domain': domain[(d[te] == 'retail').astype(int)]}
    for leaf in (32,128,512):
        model = ExtraTreesRegressor(n_estimators=24, min_samples_leaf=leaf, random_state=81166)
        fit = model.fit(x, target).predict(z)
        candidates[f'local_{leaf}'] = fit
        candidates[f'regular_{leaf}'] = 0.5 * (fit + prior)
    for name, pred in candidates.items():
        yield name, np.where(schedule >= 0, 2 * pred.argmax(1) + schedule % 2, -1)

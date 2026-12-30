"""Replay the original query and mode schedule, then modify peer selection only."""
from heads import (R14, F, N, active, bits, evaluate, expanded, np, srcbit, d,
                   t, teachers)
from route import choose, decode, play, reward
from sklearn.ensemble import ExtraTreesRegressor


def context(mem, src, h, tr, te):
    peers = np.flatnonzero(bits != srcbit[te[0]])
    assert src not in t[tr]
    assert set(t[tr]) == set(np.asarray(teachers)[peers])
    pay = np.zeros((len(tr), 6), int)
    test = []
    for k, j in enumerate(peers):
        test.append(decode(mem[te, j]))
        score = decode(mem[tr, j])
        for mode in range(2):
            if mode:
                score[:, 0] = -65536
            pay[:, 2*k+mode] = reward(evaluate(tr, score), 1) - 64 * (~active[tr])
    model = ExtraTreesRegressor(n_estimators=32, min_samples_leaf=16, random_state=1700+h)
    p = model.fit(expanded[tr], pay).predict(expanded[te])
    return np.array(test), pay, p, np.asarray(teachers)[peers]


def assign(bids, schedule):
    # schedule identifies the mode, never a teacher label.
    rows = np.arange(len(schedule))
    mode = schedule % 2
    choice = bids.reshape(-1, 3, 2)[rows, :, mode].argmax(1)
    return np.where(schedule < 0, -1, 2*choice + mode)


def replay(te, table, choice):
    issued = choice >= 0
    scores = np.zeros_like(table[0])
    scores[issued] = table[choice[issued] // 2, np.flatnonzero(issued)]
    return play(te, scores, choice)


def priors(pay, p, peers, tr, te):
    for cross in (False, True):
        for domain in (False, True):
            m = np.empty_like(p)
            for j, peer in enumerate(peers):
                subs = (t[tr] != peer) if cross else np.ones(len(tr),bool)
                for label in ('retail', 'airline') if domain else ('all',):
                    blocks = subs & ((d[tr] == label) if domain else True)
                    target = (d[te] == label) if domain else np.ones(len(te), bool)
                    m[target, 2*j:2*j+2] = pay[blocks, 2*j:2*j+2].mean(0)
            name = ('cross' if cross else 'all') + ('_domain' if domain else '')
            for weight in (0, 1, 4):
                yield f'{name}_{weight}', m + weight*p

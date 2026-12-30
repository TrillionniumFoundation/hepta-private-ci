"""Exact hindsight upper bound under the fixed grammar and simulator response tables."""
from train import *

def viable(state, r, dom):
    have = set(obs[r][1]) | set(obs[r][2]) | set(state)
    valid = {'', 'L'}
    if have & {'E', 'N'}:
        valid.add('I')
    if dom in have:
        valid.update('AC')
    if 'U' in have:
        valid.add('U')
    if 'P' in have:
        valid.add('P')
    if 'pairs' in have or {'H', 'D'} <= have:
        valid.add('H')
    return [j for j, p in enumerate(grammar[:-1]) if p[:1].upper() in valid]

def freeze(s):
    return tuple(sorted(((k, tuple(v)) for k, v in s.items())))

def optimize_dialogue(e):
    dom = 'O' if e[0] == 'retail' else 'R'
    states = {(): [0, 0, []]}
    total = 0
    gross = 0
    possible = []
    for r in range(e[5], e[5] + e[6]):
        future = {}
        ok = 0
        for key, (score, negative_cost, path) in states.items():
            parent = {k: list(v) for k, v in key}
            for c in viable(parent, r, dom):
                state = parent.copy()
                proposal = interp(grammar[c], obs[r], dom, state)
                h = int(proposal == gold[r])
                ok |= h
                new = freeze(state)
                total += 1
                if new not in future or (score + h, negative_cost - len(proposal)) > tuple(future[new][:2]):
                    future[new] = [score + h, negative_cost - len(proposal), path + [c]]
        gross += len(states)
        states = future
        possible.append(ok)
        if len(states) > 100000:
            raise RuntimeError('Too many states')
    return (max(states.values()), gross, total, possible)

def main():
    scores = cost = states = trials = 0
    path = []
    possible = []
    for i, e in enumerate(ep):
        (s, c, p), w, l, bound = optimize_dialogue(e)
        scores += s
        cost -= c
        states += w
        trials += l
        possible.extend(bound)
        path.extend(p)
        if i % 200 == 0:
            print('episode', i, scores, cost, states, trials, flush=True)
    z = evaluate(np.arange(N), np.eye(C)[path])
    assert z[:, 0].sum() == scores and z[:, 2].sum() == cost
    print(scores, cost, states, trials, sum(possible), z[multi, 0].sum())
    np.savez_compressed(D / 'ceiling.npz', posterior=z, possible=possible)
    (D / 'ceiling.json').write_text(json.dumps(dict(hits=scores, calls=cost, states=states, transitions=trials, locally_possible=sum(possible)), indent=2))
if __name__ == '__main__':
    main()

"""Fixed readout ablations using archived, fully completed training demonstrations."""
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('R14', HERE.parent)).resolve()
OLD = ROOT.parent / 'decentralized-cell-learning-r13-20261212'
sys.path[:0] = [str(OLD/'wsp'), str(ROOT/'shadow')]
import dynamic as d
from dynamic import np
import node

if not __debug__:
    raise RuntimeError('assertions required')
REPS = 16


def inputs():
    p = ROOT/'shadow/terminal.csv'
    assert sha256(p.read_bytes()).hexdigest() == '364219cdeee9d109cc8004354c172f3907094480a5aaab6c07133a8a8fb544e8'
    last, first, reward, turns = np.loadtxt(p, delimiter=',', dtype=int).T
    f = (OLD/'organic/split.json.gz').read_bytes()
    assert sha256(f).hexdigest() == 'f5b262b35052ff4433d4b75863e1a54d0d67acb1b6743a77ed305ece504d9283'
    rows = json.loads(gzip.decompress(f))
    assert np.array_equal(first, np.r_[0, last[:-1]+1]) and last[-1]+1 == len(d.y)
    assert len(rows) == len(first) == 2624 and set(reward) == {0, 1}
    assert turns.max() <= 64 and turns.min() >= 0
    episode = np.repeat(np.arange(len(first)), last-first+1)
    task = np.unique([r[3] for r in rows], return_inverse=True)[1]
    assert np.all(np.bincount(task) == 16) and len(set(task)) == 164
    for e, (domain, src, _, _, _, start, size, fold) in enumerate(rows):
        end = start+size
        assert first[e] == start and last[e] == end-1
        assert np.all(d.source[start:end] == 'cfmo'.index(src)) and np.all(d.fold[start:end] == fold)
        assert np.all(d.owner[start:end] == d.owner[start])
        assert np.all(d.X[start:end, 0] == (domain == 'retail'))
    return episode, first, task, reward, turns


def proposals(tr, te, episode, strata, task, reward, turns, fid):
    # Only positive-coverage, completed training episodes can supply terminal labels.
    episodes, index, counts = np.unique(episode[tr], return_inverse=True, return_counts=True)
    assert not np.intersect1d(episodes, episode[te]).size
    r, t = reward[episodes], turns[episodes]
    labels = strata[episodes]
    groups = [np.flatnonzero(labels == v) for v in np.unique(labels)]
    nested = 164*labels+task[episodes]
    matched = [np.flatnonzero(nested == v) for v in np.unique(nested)]
    x = np.column_stack([d.X[tr], np.ones(len(tr))])
    xy = np.column_stack([x, d.Y[tr]])
    probe = np.column_stack([d.X[te], np.ones(len(te), dtype='i8')])
    scores = {}

    def fit(name, weight):
        # Equal total training mass fixes regularization strength under selection.
        if weight is None:
            w = np.ones(len(tr))
        else:
            w = (weight/counts)[index]
            w *= len(tr)/w.sum()
        assert np.isclose(w.sum(), len(tr)) and w.min() >= 0
        q = node.fit((x.T*w) @ xy)
        scores[name] = (probe @ q.T).argmax(1)

    fit('all_rows', None)
    fit('all', np.ones(len(r)))
    fit('success', r)
    fit('smooth', 1+r-t/256)
    fit('reward_no_cost', 1+r)
    fit('failure', 1-r)
    for j in range(REPS):
        rng = np.random.default_rng(123400+100*fid+j)
        perm = np.arange(len(r))
        for g in groups:
            perm[g] = rng.permutation(g)
        assert np.array_equal(labels[perm], labels)
        fit(f'success_{j}', r[perm])
        fit(f'smooth_{j}', (1+r-t/256)[perm])
        paired = np.arange(len(r))
        for g in matched:
            paired[g] = rng.permutation(g)
        assert np.array_equal(nested[paired], nested)
        fit(f'matched_success_{j}', r[paired])
        fit(f'matched_smooth_{j}', (1+r-t/256)[paired])
    return scores, [len(tr), len(episodes), int(r.sum())]


def main():
    episode, first, task, reward, turns = inputs()
    pred, audit = {}, []
    strata = 2*d.source[first]+d.X[first, 0]
    for fid, blocks, te in d.splits(True):
        tr = np.sort(np.concatenate(blocks))
        assert not np.intersect1d(task[episode[tr]], task[episode[te]]).size
        out, meta = proposals(tr, te, episode, strata, task, reward, turns, fid)
        # Perturb every excluded episode's terminal. All predictions must stay identical.
        other = np.ones(len(first), bool)
        other[episode[tr]] = False
        r, t = reward.copy(), turns.copy()
        r[other] = 1-r[other]
        t[other] = 64-t[other]
        after, _ = proposals(tr, te, episode, strata, task, r, t, fid)
        for key, value in out.items():
            assert np.array_equal(value, after[key])
            p = pred.setdefault(key, np.full(len(d.y), 255, dtype='u1'))
            assert np.all(p[te] == 255)
            p[te] = value
        audit.append(meta)
    assert all(p.max() < 27 for p in pred.values())
    total = np.bincount(task, weights=reward)
    # Post-hoc descriptions only. No task success counts are passed to the learners.
    masks = dict(all=np.ones(len(d.y), bool), first=d.X[:, 1] == 1, nonwait=d.y != 0,
                 wait=d.y == 0, historically_successful=reward[episode] == 1,
                 historically_failed=reward[episode] == 0,
                 rare_success=total[task[episode]] <= 4, no_success=total[task[episode]] == 0)
    assert np.array_equal(np.flatnonzero(masks['first']), first)
    picks = np.random.default_rng(1122).integers(87, size=(10_000, 87))
    owner_n = np.bincount(d.owner)
    den = owner_n[picks].sum(1)

    def stats(hit):
        delta = hit - (pred['all'] == d.y).astype(float)
        v = np.bincount(d.owner, weights=delta)
        ci = np.quantile(v[picks].sum(1)/den, [.025, .975])
        return dict(hits={k: float(hit[m].sum()) for k, m in masks.items()},
                    vs_all=[float(delta.mean()), *ci.tolist()],
                    accuracy=float(hit.mean()),
                    account_mean=float((np.bincount(d.owner, weights=hit)/owner_n).mean()))

    scores = {}
    for k, p in pred.items():
        if not k[-1].isdigit():
            scores[k] = stats((p == d.y).astype(float))
            scores[k]['sha256'] = sha256(p.tobytes()).hexdigest()
    for k in ['success', 'smooth']:
        for name, prefix in [('placebo', ''), ('matched', 'matched_')]:
            hits = np.array([pred[f'{prefix}{k}_{j}'] == d.y for j in range(REPS)])
            scores[k+'_'+name] = stats(hits.mean(0))
            scores[k+'_'+name]['permutation_hits'] = hits.sum(1).tolist()
            better = (pred[k] == d.y).astype(float) - hits.mean(0)
            v = np.bincount(d.owner, weights=better)
            ci = np.quantile(v[picks].sum(1)/den, [.025, .975])
            scores[k]['vs_'+name] = [float(better.mean()), *ci.tolist()]
    result = dict(training_rows_episodes_successes=audit, tasks=int(len(total)),
                  low_success_tasks=int((total <= 4).sum()), unsolved_tasks=int((total == 0).sum()),
                  successful_episodes=int(reward.sum()), sizes={k: int(m.sum()) for k, m in masks.items()},
                  scores=scores)
    (Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'result.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()

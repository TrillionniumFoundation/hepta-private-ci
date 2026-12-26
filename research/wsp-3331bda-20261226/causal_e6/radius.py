"""Post hoc conservative action margins for arbitrary hidden copies."""
from hashlib import sha256
import json
from pathlib import Path

import confirm as z
from study import V, D, np, worlds, matched, evaluate, actions, choose, scores


def lower_radius(source, donor, mask):
    h, output = source
    u, target = donor
    q = scores(output)
    a = choose(mask, q)
    assert a != choose(mask, scores(target))
    # Each of the three continuation rows is linear. Each of the two
    # terminal scores changes by at most |delta logit|/2.
    delta = V*(u-h)
    exact = np.zeros((6, 48))
    exact[1:4] = delta[:3]
    lip = np.zeros_like(exact)
    lip[4:] = abs(delta[3])/2
    radius = 48
    for b in range(6):
        if b == a or not mask[b]:
            continue
        cost = np.maximum(0., exact[b]-exact[a]+lip[b]+lip[a])
        worst = np.sort(cost)[::-1].cumsum()
        radius = min(radius, int(np.sum(worst + 1e-12 < q[a] - q[b])))
    assert radius < 48
    # Test all substitutions of a single unit, including exact ties.
    single = np.tile(h, (48, 1))
    np.fill_diagonal(single, u)
    acts = actions(mask, single @ V.T + D)
    unstable = int((acts != a).sum())
    assert radius < 1 or not unstable
    return radius, unstable


def run():
    test = worlds.sample(z.SEED, z.N, 'causal_confirm')
    radii, counts = [], []
    for p in test:
        x, y, mask = matched(p)
        a, b = evaluate(x), evaluate(y)
        if choose(mask, scores(a[1])) == choose(mask, scores(b[1])):
            continue
        for source, donor in ((a, b), (b, a)):
            r, unstable = lower_radius(source, donor, mask)
            radii.append(r)
            counts.append(unstable)
    reference = json.loads((z.HERE/'confirmation.json').read_text())
    assert len(counts) == reference['matched']['joint']['changed']
    r = np.array(radii)
    u = 48-r.reshape(-1, 2)[:, ::-1].reshape(-1)
    assert np.all(u >= r+1)
    return dict(source=sha256(Path(__file__).read_bytes()).hexdigest(), post_hoc=True,
                world_seed=z.SEED, oriented=len(radii), exhaustive_single_checks=48*len(radii),
                exact_single_invariant=counts.count(0), certified_single_invariant=int((r > 0).sum()),
                radius_bincount=np.bincount(r).tolist(), unstable_single_bincount=np.bincount(counts).tolist(),
                certified_copy_budget={k: dict(always_insufficient=int(np.sum(r >= k)),
                                       always_sufficient=int(np.sum(u <= k)))
                                       for k in (1, 4, 12, 24, 36, 44, 47, 48)},
                median_lower=float(np.median(r+1)), median_upper=float(np.median(u)))


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True, indent=2, allow_nan=False))

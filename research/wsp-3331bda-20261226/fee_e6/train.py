"""Direct and projected training, respectively on identical fixed ridge targets."""
from shared import (np, F, Counter, json, HERE, ex, BASE, E6, CTX, OWN, MODEL, codec,
                    training, graph, attached, policy_rows, tail_atom, feature, proxy,
                    risk, worlds, digest, pins, GATES, READOUT)


def solve(blocks, radius):
    # One common norm across all three Q rows.
    n = sum(len(y) for X, y in blocks)
    G = np.stack([X.T @ X / n + 2**-16*np.eye(X.shape[1]) for X, y in blocks])
    B = np.stack([X.T @ y / n for X, y in blocks])
    cost = sum(y @ y for X, y in blocks)/n
    gram = lambda x: (G @ x[..., None])[..., 0]
    solution = lambda mu: np.linalg.solve(G + mu*np.eye(G.shape[-1]), B[..., None])[..., 0]
    radius *= (1-2**-40)
    if np.linalg.norm(solution(0.)) <= radius:
        upper = 0.
    else:
        lower, upper = 0., 1.
        while np.linalg.norm(solution(upper)) > radius:
            upper *= 2
        for _ in range(85):
            mid = (lower+upper)/2
            if np.linalg.norm(solution(mid)) <= radius:
                upper = mid
            else:
                lower = mid
    d = solution(upper)
    assert np.linalg.norm(gram(d)+upper*d-B) < 1e-11
    x = np.zeros_like(B)
    m, v = x.copy(), x.copy()
    for step in range(1,4097):
        grad = 2*(gram(x)-B)
        m = .9*m + .1*grad
        v = .999*v + .001*grad**2
        x -= .01*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step))+1e-8)
        x *= min(1., radius/max(np.linalg.norm(x),1e-30))
    results = []
    for theta in (d, x):
        obj = sum(np.sum((X @ coef-y)**2) for (X, y), coef in zip(blocks, theta))/n
        obj += 2**-16*np.sum(theta**2)
        assert abs(obj-cost-np.sum(theta*(gram(theta)-2*B))) < 1e-10
        results.append((theta, dict(ridge_loss=float(obj), original=float(cost),
                       norm=float(np.linalg.norm(theta)), words=theta.size, rows=n)))
    assert results[0][1]['ridge_loss'] <= results[1][1]['ridge_loss'] + 1e-12
    return results


def fit():
    inputs = training()
    examples, base = [], []
    for p in inputs:
        states, lawdata, posterior, aug = graph(p, OWN)
        g = attached(states, lawdata, posterior, aug)
        h, z, actions, _, scores = worlds.encode(CTX, BASE, states, p, Counter())
        g.baseline = bytes(actions[i] for i,c in aug['keys'])
        report = g.score(g.baseline)
        assert report['completion'] == 1
        base.append(report)
        examples.append((p, states, g, h, z, scores))
    eta = tail_atom(base)
    assert 1 <= eta <= 2
    anchors, target = [], []
    design = [([], []) for _ in range(3)]
    for p, states, g, h, z, scores in examples:
        rows, acts, root = policy_rows(g, eta, mandatory=True)
        assert risk.support_value(g.score(acts), eta)-eta/4 == root
        for n, (i,c) in enumerate(g.aug['keys']):
            scale, shift, bias = risk.terms(c, eta)
            if g.baseline[n] in (4,5):
                anchors.append(np.r_[h[i], feature(c, eta), feature(proxy(p, states[i]), eta)])
                target.append(float(shift))
            terminal = max(rows[n][4], rows[n][5])
            reference = max(scores[i,4:])
            for a in (1,2,3):
                if a in rows[n]:
                    X, y = design[a-1]
                    X.append(np.r_[h[i], feature(c, eta)])
                    y.append(float((rows[n][a] - terminal)/scale) + reference - z[i, a-1])
    anchors, target = np.array(anchors), np.array(target)
    params, stats = {}, {}
    for name, X in [('h49', anchors[:,:49]), ('proxy50', anchors[:,[*range(49),50]]),
                    ('fee50', anchors[:,:50])]:
        results = solve([(X, target)], 3.)
        for k,(theta, diag) in enumerate(results):
            if k and name != 'fee50':
                continue
            key = name + ('_adam' if k else '')
            params[key] = theta[0].tolist()
            stats[key] = dict(diag, cost_coefficient=theta[0,-1].item() if name!='h49' else None)
    for dim in (49,50):
        blocks = [(np.array(X)[:,:dim], np.array(y)) for X, y in design]
        for k,(theta, diag) in enumerate(solve(blocks,5/8)):
            key = 'q'+str(dim*3) + ('_adam' if k else '')
            raw, receipt = codec.apply(E6, theta[:,:49], F(5,8))
            assert codec.restore(raw, E6, receipt) == E6
            norm2 = F(receipt['actual_norm_squared']) + sum(F(t)**2 for t in theta[:,49:].flat)
            assert norm2 <= F(25,64)
            stats[key] = dict(diag, saved_norm=float(norm2)**.5, archived_words=receipt['changed_saved_coordinates'],
                              cost_coefficients=theta[:,49:].ravel().tolist(), saved_digest=receipt['edited']['sha256'])
            params[key] = theta.tolist()
    assert set(params) == set((*GATES,*READOUT))
    return dict(source=pins('train.py'), base=codec.pin(E6), eta=str(eta), worlds=digest(inputs),
                states=sum(g.law['n'] for _,_,g,*_ in examples),
                augmented=sum(len(g.tick) for _,_,g,*_ in examples),
                charge_active_training=int(np.sum(anchors[:,49]>0)), stats=stats,
                parameter_hash=digest(params), params=params, adopted=False)


if __name__=='__main__':
    print(json.dumps(fit(), indent=2, sort_keys=True, allow_nan=False))

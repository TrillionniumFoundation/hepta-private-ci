"""Fixed and direct six-action baselines. All fitted using R9 scores only."""
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
import rule

# Frozen R9 coefficients. See README for the exact extraction and reproduction test.
V8 = np.array([.8282482237171911, -.005313609840761165, -.07112256992417373,
               -.047893554905018586, .018283606852820863, -.12679144511957813,
               .036055087480731135, -.07867295341626371, -.20342974577862055])


def old(hx, hy, obs):
    """R9 top-ridge on its original 20 training tables, using the same six columns."""
    order = np.arange(16).reshape(2, 8).T
    seq = np.r_[np.arange(16), 16+(4*order[:, :, None]+np.arange(4)).ravel()]
    hx, hy = hx[seq], hy[seq]
    X, Y = rule.center(hx), rule.center(hy)
    Z, U = X-X.mean(0), Y-Y.mean(0)
    slope = np.linalg.solve(Z.T@Z + np.eye(6)*.0004*len(X), Z.T@U)
    g = rule.center(obs)
    pred = Y.mean(0)+(g-X.mean(0))@slope
    flat = np.ones_like(g)
    sim = np.exp(-32*np.abs(obs[:, None]-hx[None]).mean(2))
    neigh = rule.center(sim@hy/sim.sum(1, keepdims=True))
    prior = rule.center(hy.mean(0))
    bias = rule.center((hy-hx).mean(0))
    rbf = np.array([True, True, False, False, False, True])[None]
    forms = [g, pred, neigh, prior*flat, bias*flat, 10*g*np.abs(g),
             g*(obs.mean(1, keepdims=True)-.80)*5, g*rbf, g*(~rbf)]
    values = np.stack([rule.center(v) for v in forms], -1) @ V8
    return values.round(13).argmax(1)


def decisions(train, test):
    hx, hy, hn = train
    gate, n = test
    result = {"raw": gate.argmax(1), "fixed": np.full(len(gate), hy.mean(0).argmax()),
              "v8": old(hx, hy, gate)}
    # Direct multivariate shrinkage, no inherited update.
    x, y = rule.center(hx), rule.center(hy)
    A, B = x-x.mean(0), y-y.mean(0)
    slope = np.linalg.solve(A.T@A+np.eye(6)*.0004*len(x), A.T@B)
    z = y.mean(0)+(rule.center(gate)-x.mean(0))@slope
    result["shrink"] = z.round(11).argmax(1)
    # Direct nonlinear multi-context regression. Extra computation is reported separately.
    X, Z = rule.features(hx, hn), rule.features(gate, n)
    tree = ExtraTreesRegressor(n_estimators=64, min_samples_leaf=32, max_features=.6,
                               random_state=7521, n_jobs=1)
    tree.fit(X.reshape(-1, X.shape[-1]), y.ravel())
    result["tree"] = tree.predict(Z.reshape(-1, Z.shape[-1])).reshape(-1, 6).argmax(1)
    return result

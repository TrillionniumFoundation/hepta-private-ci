"""Column-by-column Schur updates. Candidate-candidate products use binary packed rows."""
import numpy as np

if __package__:
    from ..interaction import pairs, readout
else:
    from interaction import pairs, readout


def stepwise(x, y, z, penalty, width, limit=None):
    if (penalty <= 0 or width < 1 or limit is not None and limit < width
            or z.shape[0] != len(x) or len(x) != len(y)):
        raise ValueError("invalid pursuit dimensions")
    gram = x.T@x+penalty*np.eye(x.shape[1])
    cross = x.T@z
    solve = np.linalg.solve(gram, cross)
    r = z.T@y - cross.T@np.linalg.solve(gram, x.T@y)
    diagonal = z.sum(axis=0)+penalty-(cross*solve).sum(axis=0)
    ids = np.arange(z.shape[1])
    if limit is not None and len(ids) > limit:
        first = np.sum(r*r, axis=1)/diagonal
        ids = np.sort(np.argsort(-first, kind="stable")[:limit])
        z, cross, solve = z[:, ids], cross[:, ids], solve[:, ids]
        diagonal, r = diagonal[ids], r[ids]
    packed = np.packbits(z.T.astype(np.uint8), axis=1)
    cross = np.ascontiguousarray(cross.T)
    steps = min(width, len(ids))
    state = np.zeros((len(ids), steps))
    active = np.ones(len(ids), dtype=bool)
    trace = []
    for j in range(steps):
        if (diagonal[active] < penalty-1e-7).any():
            raise ArithmeticError("invalid conditional denominator")
        gain = np.sum(r*r, axis=1)/diagonal
        gain[~active] = -np.inf
        k = int(np.argmax(gain))
        trace.append((int(ids[k]), float(gain[k])))
        active[k] = False
        if j+1 == steps:
            break
        p = np.bitwise_count(packed & packed[k]).sum(axis=1, dtype=np.uint32).astype(float)
        p[k] += penalty
        p -= cross@solve[:, k]
        p -= state[:, :j]@state[k, :j]
        if abs(p[k]-diagonal[k]) > 1e-7:
            raise ArithmeticError("invalid Schur column")
        scale = np.sqrt(diagonal[k])
        l = p/scale
        state[:, j] = l
        r -= np.outer(l, r[k]/scale)
        diagonal -= l*l
        diagonal[~active] = 1
    return trace


def fit(data, limit=None, width=64, penalty=4):
    raw = data.x
    x = raw.astype(float)
    y = np.eye(data.actions)[data.y]
    ids, z = pairs(raw)
    trace = stepwise(x, y, z, penalty, width, limit)
    u = np.zeros((x.shape[1], width))
    for col, (idx, _) in enumerate(trace):
        i, j = ids[idx]
        u[i, col] = u[j, col] = 1
        u[-1, col] = -1
    return readout(x, y, u, penalty), {"pairs": [ids[k] for k, _ in trace],
                                       "drops": [g for _, g in trace]}

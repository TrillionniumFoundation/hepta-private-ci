"""One conditional gain per distinct pair, then one joint readout solve."""
import numpy as np


def pairs(x):
    if (x.ndim != 2 or x.shape[1] < 3 or not len(x)
            or x.dtype != np.uint8 or x.max() > 1 or not x[:, -1].all()):
        raise ValueError("binary design with final bias required")
    packed = np.packbits(x.T, axis=1)
    seen = {bytes(packed.shape[1]), *(v.tobytes() for v in packed)}
    a, b = np.triu_indices(x.shape[1]-1, 1)
    ids = []
    responses = []
    for k, z in enumerate(packed[a] & packed[b]):
        key = z.tobytes()
        if key not in seen:
            seen.add(key)
            ids.append((int(a[k]), int(b[k])))
            responses.append(z)
    if not ids:
        return [], np.empty((len(x), 0))
    return ids, np.unpackbits(np.array(responses), axis=1, count=len(x)).astype(float).T


def gains(x, y, z, penalty):
    """x,y,z are float64, z has binary entries."""
    if penalty <= 0:
        raise ValueError("positive penalty required")
    a = x.T @ x + penalty*np.eye(x.shape[1])
    w = np.linalg.solve(a, x.T @ y)
    c = x.T @ z
    s = z.sum(axis=0) + penalty - np.sum(c*np.linalg.solve(a, c), axis=0)
    if (s < penalty-1e-7).any():
        raise ArithmeticError("Schur lower bound")
    r = z.T @ y - c.T @ w
    return np.sum(r*r, axis=1)/s


def projection(raw, x, y, width, penalty, shuffle):
    ids, z = pairs(raw)
    target = np.random.default_rng(528).permutation(y, axis=0) if shuffle else y
    score = gains(x, target, z, penalty)
    chosen = [ids[k] for k in np.argsort(-score, kind="stable")[:width]]
    u = np.zeros((x.shape[1], width))
    for k, (i, j) in enumerate(chosen):
        u[i, k] = u[j, k] = 1
        u[-1, k] = -1
    return u, {"distinct": len(ids), "pairs": chosen}


def readout(x, y, u, penalty):
    z = np.maximum(x @ u, 0)
    design = np.column_stack((x, z))
    gram = design.T @ design + penalty*np.eye(design.shape[1])
    beta = np.linalg.solve(gram, design.T @ y)
    return [beta[:x.shape[1]].copy(), u, beta[x.shape[1]:].copy()]


EDITS = ("frozen", "conditional", "shuffled")


def edit(method, data, width=64, penalty=4):
    x = data.x.astype(float)
    y = np.eye(data.actions)[data.y]
    if method == "frozen":
        u = np.random.default_rng(528).normal(0, 0.1, (x.shape[1], width))
        info = {"seed": 528}
    elif method in EDITS[1:]:
        u, info = projection(data.x, x, y, width, penalty, method == "shuffled")
    else:
        raise ValueError("unknown edit")
    return readout(x, y, u, penalty), info

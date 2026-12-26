"""Generate Farkas proposals on adaptive tetrahedra; verify with integers."""
from certificate import (np, ROOTS, obligations, split, check_leaf, verify, sha,
                         OUT, UNIT, PIN, save_json)
import certificate
from scipy.optimize import linprog


def candidate(upper, vertices):
    B = np.asarray(vertices, dtype=float) / sum(vertices[0])
    lifted = np.einsum('sj,rjd->rsd', B, upper.astype(float) / UNIT)
    n = len(upper)
    # Search for nonnegative row weights making all 4 x 7 coefficients negative.
    res = linprog(np.r_[np.zeros(n), 1.], A_ub=np.c_[lifted.reshape(n, 28).T, -np.ones(28)],
                  b_ub=np.zeros(28), A_eq=np.r_[np.ones(n), 0.][None], b_eq=[1.],
                  bounds=[(0., None)] * n + [(None, None)], method='highs',
                  options={'primal_feasibility_tolerance': 1.e-9, 'dual_feasibility_tolerance': 1.e-9})
    assert res.success
    if res.fun < 0.:
        integer = np.rint(res.x[:-1] * 10**12).astype(np.int64)
        proposed = [[int(i), int(integer[i])] for i in np.flatnonzero(integer > 0)]
        try:
            check_leaf(upper, vertices, proposed)
        except AssertionError:
            pass
        else:
            return proposed, None
    width = np.max(np.abs(lifted[:, :, None] - lifted[:, None, :]), axis=(0, 3))
    edge = sorted(map(int, np.unravel_index(np.argmax(width), (4, 4))))
    assert edge[0] != edge[1]
    return None, edge


def tree(upper, vertices, level=0):
    if level > 48:
        raise RuntimeError('unresolved domain, do not claim exclusion')
    support, edge = candidate(upper, vertices)
    if support is not None:
        return {'leaf': support}
    return {'edge': edge, 'children': [tree(upper, v, level + 1) for v in split(vertices, *edge)]}


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    assert __debug__
    proof = dict(sample=PIN, unit=UNIT, verifier=sha(certificate.__file__), cases=[])
    for i, upper in enumerate(obligations()):
        proof['cases'].append([tree(upper, vertices) for vertices in ROOTS])
        print('pair', i, 'covered', flush=True)
    path = OUT / 'certificate.json'
    save_json(path, proof)
    summary = verify(path)
    save_json(OUT / 'certificate_summary.json', summary)
    print({k: v for k, v in summary.items() if k != 'detail'}, flush=True)


if __name__ == '__main__':
    run()

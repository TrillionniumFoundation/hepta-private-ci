"""Algebra, selective edits, minimal changes and validation rollback."""

import torch
from torch.nn.functional import one_hot
from program_flow import propose, _axes
from choose_write import choose, candidates, predict, OPTIONS
from hepta_flow import HeptaContinuousSpiking


def geometry():
    torch.manual_seed(23)
    for d, w in [(9, 18), (13, 5), (11, 11)]:
        X = torch.randn(51, 8, d, dtype=torch.double)
        X[..., 2] = X[..., 0]
        Y = one_hot(torch.arange(len(X)) % 5).double()
        y = Y - Y.mean(0)
        for eta in (0.0, 0.45, 1.0):
            V = X.flatten(0, 1).T @ X.flatten(0, 1) / (len(X) * 8)
            V = V * eta + torch.eye(d, dtype=X.dtype) * (1 - eta + 0.005)
            L = torch.linalg.cholesky(V)
            C = torch.cat([X[:, i].T @ y / len(X) for i in range(8)], -1)
            A = torch.linalg.solve(L, C)
            U, s, _ = torch.linalg.svd(A, full_matrices=False)
            k = min(d, w)
            for t in (0.0, 0.8, 1.0):
                W, p = _axes(
                    X, y, w, 0.005, torch.Generator().manual_seed(144), importance=t, whitening=eta
                )
                B = L.T @ W
                frac = s[:k].square()
                a = 1 - t + t * k * frac / frac.sum()
                target = w / k * (U[:, :k] * a) @ U[:, :k].T
                torch.testing.assert_close(B @ B.T, target, rtol=1e-8, atol=1e-8)
                assert abs(B.square().sum() - w) < 1e-9 and p.whiten_error < 1e-10
                assert abs(p.retained - float(frac.sum() / s.square().sum())) < 1e-10


def edits():
    torch.manual_seed(370)
    x = torch.randn(30, 8, 4, dtype=torch.double)
    v = torch.randn(15, 8, 4, dtype=torch.double)
    y = torch.arange(len(x)) % 3
    m = HeptaContinuousSpiking(4, 3, 7, 2, dtype=torch.double)
    with torch.no_grad():
        m.contract_logit.normal_()
    before = {k: p.clone() for k, p in m.state_dict().items()}
    # Force a perfect incumbent, so no candidate can beat it.
    vy = predict(m, v)
    best, decision = choose(m, x, y, v, vy, chunk=12)
    assert decision.selected == "keep" and decision.correct["keep"] == len(v)
    assert best is not m and best.training == False and torch.equal(best(v), m(v))
    for i in (0, 1):
        a, f = propose(m, x, y, layers=(i,))
        assert len(f.projections) == 1
        for j in (0, 1):
            assert torch.equal(m.blocks[j].weight, a.blocks[j].weight) == (i != j)
    win, _ = propose(m, x, y)
    vy = predict(win, v)
    assert (vy != predict(m, v)).any()
    bank, d = candidates(m, x, y, v, vy)
    assert d.selected != "keep" and d.correct[d.selected] == len(v)
    assert list(d.correct) == ["keep", *[k for k, _ in OPTIONS]]
    assert all(torch.equal(m.contract_logit, a.contract_logit) for a in bank.values())
    assert m.training and all(torch.equal(before[k], p) for k, p in m.state_dict().items())
    for config in [
        dict(layers=(-1,)),
        dict(layers=(2,)),
        dict(layers=(0, 0)),
        dict(layers=(0,), readout_only=True),
        dict(importance=1.1),
        dict(whitening=float("nan")),
    ]:
        try:
            propose(m, x, y, **config)
        except ValueError:
            continue
        raise AssertionError(config)
    print("Geometry, rank control, layer isolation, validation selection and retention passed.")


if __name__ == "__main__":
    torch.set_num_threads(1)
    geometry()
    edits()

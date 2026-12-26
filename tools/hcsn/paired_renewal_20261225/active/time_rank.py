"""Reduced rank on the exact cross-time covariance. Factor updates require no gradients."""

import torch
from target_repair import standard

PENALTY = 0.01


def solve(M, rhs):
    assert float((M - M.T).abs().max()) < 1e-9
    result = torch.cholesky_solve(rhs, torch.linalg.cholesky((M + M.T) * 0.5))
    error = float((M @ result - rhs).abs().max())
    assert error < 1e-9
    return result, error


class Task:
    def __init__(self, X, Y, width):
        n, t, p = X.shape
        assert width <= p and len(Y) == n
        self.n, self.t, self.p, self.d, self.c = n, t, p, width, Y.size(1)
        self.mean = X.mean(0)
        self.offset = Y.mean(0)
        y = Y - self.offset
        z = (X - self.mean).flatten(1)
        h = z.T @ z / n
        h.diagonal().add_(PENALTY)
        self.h = h
        self.j = z.T @ y / n
        self.base = float(y.square().sum() / n)
        self.blocks = (
            h.reshape(t, p, t, p).permute(1, 3, 0, 2).reshape(p * p, t * t).contiguous()
        )
        self.J = self.j.reshape(t, p, self.c)
        a = X.flatten(0, 1)
        self.G = a.T @ a / len(a)
        self.W, self.error = solve(h, self.j)
        self.lower = self.objective(self.W)

    def start(self, kind):
        if kind == "pca":
            return standard(
                torch.linalg.eigh(
                    self.G + PENALTY * torch.eye(self.p, dtype=self.G.dtype)
                )[1][:, -self.d :].flip(1)
            )
        assert kind == "weighted"
        W = self.W.reshape(self.t, self.p, self.c).transpose(0, 1).reshape(self.p, -1)
        L = torch.linalg.cholesky(
            self.G + PENALTY * torch.eye(self.p, dtype=self.G.dtype)
        )
        U, _, _ = torch.linalg.svd(L.T @ W, full_matrices=False)
        return torch.linalg.solve_triangular(L.T, standard(U[:, : self.d]), upper=True)

    def canonical(self, A):
        q = torch.linalg.qr(A).Q
        vals, R = torch.linalg.eigh(q.T @ self.G @ q)
        assert vals.min() > 1e-10
        return standard(q @ R.flip(1)) / vals.flip(0).sqrt()

    def objective(self, W):
        return self.base + float(((self.h @ W - 2 * self.j) * W).sum())

    def full(self, A, B):
        return (A @ B).reshape(self.t * self.p, self.c)

    def right(self, A):
        d, t, p, c = self.d, self.t, self.p, self.c
        inner = self.h.reshape(t * p, t, p) @ A
        H = (A.T @ inner.reshape(t, p, t * d)).reshape(t * d, t * d)
        J = (A.T @ self.J).reshape(t * d, c)
        b, e = solve(H, J)
        return b.reshape(t, d, c), e

    def left_system(self, B):
        p, d, t, c = self.p, self.d, self.t, self.c
        flat = B.reshape(t * d, c)
        gram = (flat @ flat.T).reshape(t, d, t, d).transpose(1, 2).reshape(t * t, d * d)
        H = (
            (self.blocks @ gram)
            .reshape(p, p, d, d)
            .transpose(1, 2)
            .reshape(p * d, p * d)
        )
        J = (self.J @ B.transpose(1, 2)).sum(0)
        return H, J.reshape(-1, 1)

    def left(self, B):
        H, J = self.left_system(B)
        a, e = solve(H, J)
        return a.reshape(self.p, self.d), e

    def acc(self, W, valid):
        x, y = valid
        val = (x - self.mean).flatten(1) @ W + self.offset
        return int((val.argmax(1) == y).sum())

    def trajectory(self, kind, valid, iters=8):
        a0 = self.start(kind)
        q = torch.linalg.qr(a0).Q
        B, err = self.right(q)
        W = self.full(q, B)
        prev = self.objective(W)
        trace = [dict(step=0, right=prev, valid=self.acc(W, valid), residual=err)]
        states = [(q, W)]
        for k in range(1, iters + 1):
            flat = B.transpose(0, 1).reshape(self.d, -1)
            smin = float(torch.linalg.svdvals(flat).min())
            assert smin > 1e-10
            A, e1 = self.left(B)
            w = self.full(A, B)
            mid = self.objective(w)
            amin = float(torch.linalg.svdvals(A).min())
            assert amin > 1e-10
            q, R = torch.linalg.qr(A)
            drift = float((w - self.full(q, R @ B)).abs().max())
            B, e2 = self.right(q)
            W = self.full(q, B)
            val = self.objective(W)
            assert (
                drift < 1e-10
                and mid <= prev + 1e-10
                and self.lower <= val + 1e-10
                and val <= mid + 1e-10
            )
            trace.append(
                dict(
                    step=k,
                    left=mid,
                    right=val,
                    residual=max(e1, e2),
                    min_b=smin,
                    min_a=amin,
                    drift=drift,
                    valid=self.acc(W, valid),
                )
            )
            states.append((q, W))
            prev = val
        best = max(range(len(trace)), key=lambda i: trace[i]["valid"])
        return a0, trace, states, best


def exercise():
    gen = torch.Generator().manual_seed(77031)
    err = []
    for t, p, c, d in ((2, 3, 2, 2), (5, 7, 3, 3), (3, 4, 4, 4)):
        x = torch.randn(37, t, p, generator=gen)
        y = torch.randn(37, c, generator=gen)
        if t > 2:
            x[:, 2] = x[:, 0]
        task = Task(x, y, d)
        A = torch.randn(p, d, generator=gen)
        B = torch.randn(t, d, c, generator=gen)
        X = x - task.mean
        Y = y - task.offset
        for side in ("left", "right"):
            if side == "left":
                a, _ = task.left(B)
                target = a.flatten()
                coords = [task.full(e.reshape(p, d), B) for e in torch.eye(p * d)]
            else:
                b, _ = task.right(A)
                target = b.flatten()
                coords = [
                    task.full(A, e.reshape(t, d, c)) for e in torch.eye(t * d * c)
                ]
            D = torch.stack([z.flatten() for z in coords], 1)
            L = torch.stack([(X.flatten(1) @ z).flatten() for z in coords], 1)
            aug = torch.cat([L, (len(x) * PENALTY) ** 0.5 * D])
            rhs = torch.cat([Y.flatten(), Y.new_zeros(len(D))])
            z = torch.linalg.lstsq(aug, rhs, driver="gelsd").solution
            diff = float((z - target).abs().max())
            assert diff < 1e-9
            err.append(diff)
    return err


if __name__ == "__main__":
    torch.set_default_dtype(torch.float64)
    print(exercise())

"""Fast bit supervision, without materializing all paired outer products during fitting."""

from hashlib import sha256
from time import process_time as cpu, perf_counter as wall
import numpy as np
from scipy.special import softmax, logsumexp
from scipy.optimize import minimize
from scipy.linalg import solve
import torch
import roll_bits as rb
import roll_weak as wk
import roll_fisher as field
import roll_switch as sw
from roll_decision import save
from write_bipolar import features

ITER = {name + "_" + str(k): (name, 3.0, k) for name in wk.OPT for k in (4, 8, 20)}
ITER.update({name + "_lo": (name, 0.3, 20) for name in wk.OPT})
ARMS = (*ITER, "sep", "sep_fixed", "full", "single", "adam", "adam_compact")
ALL = wk.PATHS


class Clock:
    def __init__(self, x, y):
        self.g, self.n, self.t, self.d = x.shape
        self.e = y.shape[-1]
        self.a = np.ascontiguousarray(x.reshape(-1, self.d))
        self.b = np.ascontiguousarray(y.reshape(self.g, self.n, -1))

    def score(self, w):
        left = (self.a @ w.reshape(self.d, self.e)).reshape(self.g, self.n, -1)
        return (left @ self.b.transpose(0, 2, 1)) / self.t

    def adjoint(self, err):
        v = err.reshape(self.g, self.n, self.n) @ self.b
        return (self.a.T @ v.reshape(-1, self.e)).ravel() / self.t

    def trace(self):
        x = self.a.reshape(self.g, self.n, self.t, self.d)
        y = self.b.reshape(self.g, self.n, self.t, self.e)
        xx = (x @ x.swapaxes(2, 3)).sum(1)
        yy = (y @ y.swapaxes(2, 3)).sum(1)
        return float((xx * yy).sum() / (self.g * (self.n - 1) * self.t**2))

    def marginal(self, x, y):
        return self.adjoint(y[:, :, None] * x[:, None, :]) * ((self.n - 1) / (self.g * self.n))

    def sep(self, x, y):
        r = self.a.T @ self.a / len(self.a)
        b = self.b.reshape(-1, self.e)
        s = b.T @ b / len(b)
        k = self.n**2 / ((self.n - 1) * self.t)
        c = self.marginal(x, y).reshape(self.d, self.e) / k
        return r, s, c


def sep_solve(a, b, c, r):
    x = solve(a + r * np.eye(len(a)), c, assume_a="pos")
    return solve(b + r * np.eye(len(b)), x.T, assume_a="pos").T.ravel()


def objective(w, op, allowed, ridge):
    score = op.score(w).reshape(op.g, -1) @ sw.orders().T
    p = softmax(score, axis=1)
    q = np.einsum("gp,gpi->gi", p, allowed, optimize=False)
    if q.min() > 1e-70:
        loss = -float(np.log(q).mean())
        post = p * np.einsum("gpi,gi->gp", allowed, 1 / q, optimize=False) / q.shape[1]
    else:
        atom = np.where(allowed, score[:, :, None], -np.inf)
        post = softmax(atom, axis=1).mean(-1)
        loss = float((logsumexp(score, axis=1)[:, None] - logsumexp(atom, axis=1)).mean())
    grad = op.adjoint((p - post) @ sw.orders()) / op.g
    return loss + ridge * float(w @ w) / 2, grad + ridge * w


def adam(op, x, y, seed, valid, check, lr=0.01, epochs=12):
    u = torch.as_tensor(op.a.reshape(op.g, op.n, op.t, op.d))
    v = torch.as_tensor(op.b)
    b = torch.tensor(x[:, :, None])
    target = torch.tensor(y)
    order = torch.tensor(sw.orders())
    rng = torch.Generator().manual_seed(seed + 193)
    w = torch.nn.Parameter(torch.zeros(op.d, op.e, dtype=torch.double))
    opt = torch.optim.AdamW([w], lr=lr, weight_decay=0.01)
    torch.rand(168, 68, 6, dtype=torch.double, generator=rng)
    for epoch in range(epochs):
        for ix in torch.randperm(op.g, generator=rng).split(28):
            opt.zero_grad(set_to_none=True)
            score = ((u[ix] @ w).flatten(2) @ v[ix].transpose(1, 2)) / op.t
            p = ((score.flatten(1) @ order.T).softmax(1) @ order).view(-1, 6, 6)
            a = (p @ b[ix]).squeeze(-1)
            loss = -((1 + target[ix] * a) * 0.5).clamp_min(1e-15).log().mean()
            loss.backward()
            torch.nn.utils.clip_grad_norm_([w], 1.0, error_if_nonfinite=True)
            opt.step()
        z = w.detach().numpy().ravel().copy()
        yield epoch, z, wk.valid(valid.score(z), check)


def choose(candidates):
    best = None
    history = []
    for i, w, loss in candidates:
        j = int(np.argmin(loss))
        history.append(loss)
        if best is None or loss[j] < best[0]:
            best = loss[j], i, j, w * field.MULT[j]
    val, i, j, w = best
    return w, dict(loss=history, selection=[i, j], val=val)


def train(inputs, train, val, seed, path, k):
    t = wall()
    t0 = cpu()
    pair = features(inputs) if path == "bipolar" else inputs
    (u, v), sd = field.prepare(*pair)
    x, y = train
    start = cpu()
    info = {}
    if k == "adam":
        z = field.design(u[:168], v[:168])
        test = field.design(u[168:], v[168:])
        q, r = [tuple(s[:, :, None] for s in row) for row in (train, val)]
        w, a = rb.train_bp(z, test, q, r, "local", seed)
        info.update(selection=a["selection"], loss=a["loss"], val=float(np.min(a["loss"])))
    else:
        check = wk.codes(*val)
        test = Clock(u[168:], v[168:])
        op = Clock(u[:168], v[:168])
        if k in ("full", "single"):
            if k == "full":
                z = field.design(u[:168], v[:168])
                f, _ = field.stats(z)
                h = None
                c = op.marginal(x, y)
            else:
                f = z = None
                c, h = wk.reduced(u[:168], v[:168], x, y)
            w, row = wk.fit(k, z, c, h, f, None, field.design(u[168:], v[168:]), check)
            info.update(
                selection=row["selection"], loss=[a["loss"] for a in row["sweep"]], val=row["val"]
            )
        elif k == "adam_compact":
            w, info = choose(adam(op, x, y, seed, test, check))
        elif k in ("sep", "sep_fixed"):
            a, b, c = op.sep(x, y)

            def answers():
                for i, r in enumerate((0.03, 0.3, 3.0)):
                    if k == "sep_fixed" and r != 0.3:
                        continue
                    w = sep_solve(a, b, c, r)
                    yield i, w, wk.valid(test.score(w), check)

            w, info = choose(answers())
        else:
            name, factor, limit = ITER[k]
            ok = wk.codes(x, y)
            if name == "joint":
                ok = ok.all(2, keepdims=True)
            d = op.d * op.e
            reg = op.trace() / d * factor / (5 if name == "joint" else 25)
            res = minimize(
                objective,
                np.zeros(d),
                args=(op, ok, reg),
                jac=True,
                method="L-BFGS-B",
                options=dict(maxiter=limit, ftol=1e-12, gtol=1e-9),
            )
            assert res.status in (0, 1)
            w, info = choose(
                [(field.RIDGE.index(factor), res.x, wk.valid(test.score(res.x), check))]
            )
            info.update(iterations=int(res.nit), calls=int(res.nfev), train=float(res.fun))
    weights = w.reshape(36, 32) / np.outer(*sd)
    total = cpu() - t0
    info.update(cpu=total, wall=wall() - t, encode=start - t0)
    return weights, info


def study():
    raw, t, g, _ = rb.material()
    x = [np.ascontiguousarray(z[:192]) for z in raw]
    rng = np.random.default_rng(85211)
    for i, seed in enumerate(rb.SEEDS):
        fit = wk.labels(t[:168], seed)
        val = wk.labels(t[168:192], seed + 5000)
        if i == 0:
            for k in ARMS:
                train(x, fit, val, seed, "bipolar", k)
        jobs = [(name, k) for name in ALL for k in ARMS]
        rng.shuffle(jobs)
        report = {name: {} for name in ALL}
        for name, k in jobs:
            m, a = train(x, fit, val, seed, name, k)
            print(i, name, k, a["selection"], round(a["val"], 6), round(a["cpu"], 5), flush=True)
            report[name][k] = m, a
        result = {}
        for name in ALL:
            ext = [z[192:] for z in raw]
            if name == "bipolar":
                ext = features(ext)
            weights = []
            rows = {}
            for k in ARMS:
                m, a = report[name][k]
                weights.append(m)
                s = field.reapply(ext, m)
                info = field.totals(s, t[192:])
                rows[k] = dict(**a, **info, digest=sha256(m.tobytes()).hexdigest())
            np.save(f"roll_cache/fast_{name}_{i}.npy", np.stack(weights), allow_pickle=False)
            result[name] = dict(
                seed=seed,
                rows=rows,
                adam_error=float(
                    abs(report[name]["adam"][0] - report[name]["adam_compact"][0]).max()
                ),
            )
        save(f"fast_bits_{i}", dict(data=result, order=jobs))


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    study()

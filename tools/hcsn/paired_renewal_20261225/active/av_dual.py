"""Fixed-feature dual optimization, including shifted CG with verifiable primal gaps."""

from pathlib import Path
from hashlib import sha256
import torch
from torch.nn import functional as F
import sys
from av_group import Fixed, transform, center, load, save, PENALTIES
from relation_results import read, check
from soft_record import encode, decode
from vocab_model import timer, digest

METHODS = ["cholesky", "spectral", "reverse", "explicit", "shifted"]
REP = ["raw", "speed", "warm"]
TARGET = 1e-9
CAP = 512


def gap(residual, p):
    return float(residual.square().sum()) / (2 * len(residual) * p)


def action(x, K, p):
    return K @ x + p * x


def reverse_residual(A, K, Y, p):
    with torch.enable_grad():
        x = A.detach().requires_grad_()
        potential = (x * (0.5 * action(x, K, p) - Y)).sum()
        g = torch.autograd.grad(potential, x)[0]
    return -g


def independent(K, Y, p, reverse):
    x = torch.zeros_like(Y)

    def residual(x):
        return reverse_residual(x, K, Y, p) if reverse else Y - action(x, K, p)

    r = residual(x)
    d = r.clone()
    for j in range(1, CAP + 1):
        rr = r.square().sum()
        z = action(d, K, p)
        alpha = rr / (z * d).sum()
        x = x + alpha * d
        r = residual(x)
        if gap(r, p) <= TARGET and gap(Y - action(x, K, p), p) <= TARGET:
            return x, j
        d = r + (r.square().sum() / rr) * d
    return x, CAP


def shared(K, Y):
    # Treat the 6 right-hand sides as a single vector in Frobenius geometry.
    p = PENALTIES[0]
    shift = torch.tensor(PENALTIES, dtype=K.dtype) - p
    ratio = torch.ones_like(shift)
    zeta = ratio.clone()
    x = Y.new_zeros((len(shift), *Y.shape))
    dirs = Y.repeat(len(shift), 1, 1)
    r = Y.clone()
    pending = set(range(len(shift)))
    stop = [CAP] * len(shift)
    answers = [None] * len(shift)
    beta_prev = 0.0
    alpha_prev = 1.0
    for j in range(1, CAP + 1):
        old = r.square().sum()
        y = action(dirs[0], K, p)
        alpha = old / (dirs[0] * y).sum()
        r = r - alpha * y
        rr = r.square().sum()
        beta = rr / old
        ratio = 1 / (1 + alpha * (shift + (beta_prev / alpha_prev) * (1 - ratio)))
        zeta = zeta * ratio
        x.add_((alpha * ratio)[:, None, None] * dirs)
        dirs = (beta * ratio.square())[:, None, None] * dirs + zeta[:, None, None] * r
        for i in sorted(pending):
            v = PENALTIES[i]
            if float(rr * zeta[i] ** 2) <= TARGET * 2 * v * len(Y):
                if gap(Y - action(x[i], K, v), v) <= TARGET:
                    stop[i] = j
                    answers[i] = x[i].clone()
                    pending.remove(i)
        if not pending:
            break
        alpha_prev, beta_prev = alpha, beta
    for i in pending:
        answers[i] = x[i]
    return answers, stop


def solve(K, Y, name):
    if name == "shifted":
        return shared(K, Y)
    if name in ("reverse", "explicit"):
        pairs = [independent(K, Y, p, name == "reverse") for p in PENALTIES]
        return [q[0] for q in pairs], [q[1] for q in pairs]
    if name == "cholesky":
        I = torch.eye(len(K), dtype=K.dtype)
        values = [
            torch.cholesky_solve(Y, torch.linalg.cholesky(K + p * I)) for p in PENALTIES
        ]
    else:
        assert name == "spectral"
        vals, R = torch.linalg.eigh(K)
        coeff = R.T @ Y
        values = [R @ (coeff / (vals[:, None] + p)) for p in PENALTIES]
    return values, [0] * len(PENALTIES)


def training(K, V, Y, bias, valid, name):
    A, steps = solve(K, Y, name)
    gaps = [gap(Y - action(a, K, p), p) for a, p in zip(A, PENALTIES, strict=True)]
    hits = [int(((V @ a + bias).argmax(1) == valid).sum()) for a in A]
    select = hits.index(max(hits))
    return A[select], dict(
        steps=steps,
        gaps=gaps,
        hits=hits,
        selected=PENALTIES[select],
        passed=max(gaps) <= TARGET,
    )


def fixture():
    torch.manual_seed(1289)
    trials = []
    for m in [11, 32, 97]:
        X = torch.randn(m, 12, dtype=torch.float64)
        X[-1] = X[0]
        K = X @ X.T / 12
        Y = torch.randn(m, 6, dtype=K.dtype)
        ref, _ = solve(K, Y, "cholesky")
        assert torch.allclose(
            reverse_residual(X, K, X, 0.1), X - action(X, K, 0.1), atol=1e-10, rtol=0
        )
        for name in METHODS:
            a, it = solve(K, Y, name)
            for v, t, p in zip(a, ref, PENALTIES, strict=True):
                rr = Y - action(v, K, p)
                g = gap(rr, p)
                assert g <= TARGET
                H = action(v - t, K, p)
                assert float(((v - t) * H).sum()) / (2 * m) <= g + 1e-14
            trials.append([m, name, it])
    return trials


@torch.no_grad()
def bench(train, valid, rows, key, ab):
    (x, y), (v, z) = train, valid
    old = read(f"av_cohort_{key}.json")
    check(old["spec"]["source"])
    assert (
        digest(x) == old["spec"]["training"] and digest(v) == old["spec"]["validation"]
    )
    standard = old["results"][key + "_plain"]
    one = F.one_hot(y, 6).double()
    bias = one.mean(0)
    Y = one - bias
    timing = []
    data = {}
    final = {}
    for i in range(-1, 5):
        clock = {}
        with timer(clock, "features"):
            X = transform(key, x, ab)
            W = transform(key, v, ab)
        with timer(clock, "gram"):
            model = Fixed(X)
            K = model.gram(X)
            V = model.gram(W)
        order = METHODS[i:] + METHODS[:i]
        for name in order:
            with timer(clock, name):
                a, record = training(K, V, Y, bias, z, name)
            record["weight"] = digest(a)
            if name == "cholesky":
                assert record["weight"] == standard["fit"]["weights"] and record[
                    "hits"
                ] == [n for p, n in standard["fit"]["history"]]
            if i >= 0:
                assert data[name] == record
            data[name] = record
            final[name] = a
        if i >= 0:
            timing.append(dict(order=order, elapsed=clock))
    # Hold out evaluation inputs until the stopping tests and validation are complete.
    end = {}
    test = torch.cat([q[0] for q in rows])
    with timer(end, "data"):
        Z = model.gram(transform(key, test, ab))
    assert digest(test) == old["spec"]["observed"]
    ref = torch.cat(
        [
            torch.from_numpy(decode(standard["full"][k]).copy())
            for k in ["first", "first_new", "extra", "extra_new"]
        ]
    )
    for name in METHODS:
        with timer(end, name):
            a = Z @ final[name] + bias
            pred = a.argmax(1)
        record = data[name]
        record["prediction"] = encode(pred.numpy().astype("u1"))
        record["switches"] = int((ref != pred).sum())
        record["score_error"] = float((a - (Z @ final["cholesky"] + bias)).abs().max())
    return dict(encoding=key, methods=data, train=timing, test=end)


def run(s, out):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    trials = fixture()
    tr, va, rows = load(s)
    ab = center()
    out.mkdir(exist_ok=True)
    code = [
        "AV_DUAL_PLAN.md",
        "av_dual.py",
        "av_group.py",
        "av_group_results.json",
        *[f"av_cohort_{k}.json" for k in REP],
    ]
    source = {p: sha256(Path(p).read_bytes()).hexdigest() for p in code}
    for k in REP:
        dst = out / f"av_dual_{k}.json"
        if dst.exists():
            assert read(dst)["source"] == source
            continue
        result = bench(tr, va, rows, k, ab)
        save(dst, dict(source=source, fixture=trials, result=result))
        print(
            k,
            [
                (m, e["passed"], e["steps"], e["switches"])
                for m, e in result["methods"].items()
            ],
            flush=True,
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]))

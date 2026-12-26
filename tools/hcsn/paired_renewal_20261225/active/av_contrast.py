"""Low-rank edits to the loss of a frozen AV kernel, checked against new dense solves."""

from pathlib import Path
import sys
from hashlib import sha256
import torch
from torch.nn import functional as F
from av_group import load, transform, Fixed, center, PENALTIES, ENCODERS, project, save
from relation_results import read, check
from soft_record import encode, decode
from vocab_model import timer, digest

OPTIONS = ["1", "4", "16", "64", "inf", "0"]


def fit(K, Y, B, penalty, info):
    I = torch.eye(len(K), dtype=K.dtype)
    with timer(info, "base"):
        H = K + penalty * I
        L = torch.linalg.cholesky(H)
        A = torch.cholesky_solve(Y, L)
    with timer(info, "prepare"):
        U = torch.cholesky_solve(B, L)
        kb = K @ B
        T = kb.T @ U
        T = (T + T.T) * 0.5
        d, R = torch.linalg.eigh(T)
        assert d.min() > 0 and d.max() < 1
        left = U @ R
        rhs = R.T @ (kb.T @ A)
    with timer(info, "update"):
        all_a = {"1": A}
        for key in OPTIONS[1:]:
            beta = float(key) - 1
            factor = 1 / d if key == "inf" else beta / (1 + beta * d)
            all_a[key] = A - left @ (factor[:, None] * rhs)
    return all_a, [float(d.min()), float(d.max())]


def correct(K, Y, B, p, answers):
    n = len(K)
    I = torch.eye(n, dtype=K.dtype)
    Q = B @ B.T
    err = {}
    stats = {}
    for k, a in answers.items():
        if k == "0":
            H = project(project(K).T).T + p * I
            z = project(torch.cholesky_solve(project(Y), torch.linalg.cholesky(H)))
        else:
            H = K + p * (I + (1 / float(k) - 1) * Q)
            z = torch.cholesky_solve(Y, torch.linalg.cholesky(H))
        drift = float((a - z).abs().max())
        assert drift < 1e-7
        err[k] = drift
        f = K @ a
        gm = B.T @ f
        r = project(f - Y)
        cost = float((a * f).sum())
        base = float(r.square().sum()) + p * cost
        stats[k] = dict(
            group=float(gm.square().sum()),
            within=float(r.square().sum()),
            norm=cost,
            regular=base,
        )
    sorted_a = sorted(answers, key=float)
    for lo, hi in zip(sorted_a, sorted_a[1:]):
        assert (
            stats[lo]["group"] + 1e-9 >= stats[hi]["group"]
            and stats[lo]["regular"] <= stats[hi]["regular"] + 1e-9
        )
    assert stats["inf"]["group"] < 1e-16
    return err, stats


def choose(path, keys=OPTIONS):
    return max(
        ((k, j) for k in keys for j in range(len(path))),
        key=lambda q: path[q[1]]["valid"][q[0]],
    )


def one(key, train, valid, rows, ab):
    (x, y), (xv, yv) = train, valid
    old = read(f"av_cohort_{key}.json")
    check(old["spec"]["source"])
    assert (
        digest(x) == old["spec"]["training"] and digest(xv) == old["spec"]["validation"]
    )
    clock = {}
    with timer(clock, "encoding"):
        X = transform(key, x, ab)
        V = transform(key, xv, ab)
    with timer(clock, "gram"):
        model = Fixed(X)
        K = model.gram(X)
        Z = model.gram(V)
        one = F.one_hot(y, 6).double()
        bias = one.mean(0)
        Y = one - bias
        B = torch.eye(len(K) // 6, dtype=K.dtype).repeat_interleave(6, 0) / (6**0.5)
        assert (B.T @ Y).abs().max() < 1e-12
    path = []
    cache = []
    for p in PENALTIES:
        tm = {}
        a, span = fit(K, Y, B, p, tm)
        with timer(tm, "dense_check"):
            err, stats = correct(K, Y, B, p, a)
        with timer(tm, "validation"):
            n = {k: int((((Z @ v + bias).argmax(1)) == yv).sum()) for k, v in a.items()}
        path.append(
            dict(penalty=p, valid=n, span=span, error=err, stats=stats, cost=tm)
        )
        cache.append(a)
    _, j = choose(path, ["1"])
    sel = {k: (k, j) for k in OPTIONS}
    sel["group"] = choose(path, ["0"])
    sel["best"] = choose(path)
    # Evaluation occurs only after the choices have been fixed on validation.
    with timer(clock, "test_gram"):
        test = torch.cat([a[0] for a in rows])
        assert digest(test) == old["spec"]["observed"]
        W = model.gram(transform(key, test, ab))
        sizes = [len(a[0]) for a in rows]
    items = {}
    for label, (k, idx) in sel.items():
        a = cache[idx][k]
        scores = (W @ a + bias).split(sizes)
        preds = [v.argmax(1) for v in scores]
        X2 = scores[2]
        assert (torch.from_numpy(rows[2][1]).reshape(-1, 6) == torch.arange(6)).all()
        actors = torch.from_numpy(rows[2][2]).reshape(-1, 6)
        assert (actors == actors[:, :1]).all()
        diagnostic = project(X2).argmax(1)
        # Subtract each evaluation group's observed score average for diagnosis only.
        drift = X2 - project(X2) - bias
        val = path[idx]["valid"][k]
        if label in ["1", "group"]:
            other = old["results"][key + ("_plain" if label == "1" else "_group")]
            assert (
                val == other["fit"]["valid"]
                and PENALTIES[idx] == other["fit"]["selected"]
            )
            for score, q in zip(
                preds, ["first", "first_new", "extra", "extra_new"], strict=True
            ):
                assert (score.numpy() == decode(other["full"][q])).all()
        items[label] = dict(
            strength=k,
            penalty=PENALTIES[idx],
            validation=val,
            weight=digest(a),
            mean_rms=float(drift.square().mean().sqrt()),
            diagnostic=encode(diagnostic.numpy().astype("u1")),
            answers=[encode(v.numpy().astype("u1")) for v in preds],
        )
    return dict(encoding=key, clock=clock, rows=path, selected=items)


@torch.no_grad()
def run(s, out):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    train, valid, parts = load(s)
    ab = center()
    out.mkdir(exist_ok=True)
    code = [
        "AV_CONTRAST_PLAN.md",
        "av_contrast.py",
        "av_group.py",
        "av_group_results.json",
        *[f"av_cohort_{k}.json" for k in ENCODERS],
    ]
    spec = {p: sha256(Path(p).read_bytes()).hexdigest() for p in code}
    for k in ENCODERS:
        dest = out / f"av_path_{k}.json"
        if dest.exists():
            assert read(dest)["source"] == spec
            continue
        ans = one(k, train, valid, parts, ab)
        save(dest, dict(source=spec, result=ans))
        print(k, ans["selected"]["best"]["strength"], flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]))

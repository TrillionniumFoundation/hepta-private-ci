"""Strong-Wolfe quasi-Newton baseline on the matching full precision quotation loss."""

from pathlib import Path
import json, sys, torch
from renewal_distill import load_observations, save_candidate
from hit_label import lookup, SEEDS
from vocab_model import timer, digest
from renewal_native import build, native_feature
from renewal_speech import sources
from quotes import B0, BPRIME, DQ
from relation_results import read


def fit(x, target, p, co):
    w = torch.cat([p, p.new_zeros(1, 24)]).requires_grad_()
    opt = torch.optim.LBFGS(
        [w],
        max_iter=192,
        max_eval=240,
        line_search_fn="strong_wolfe",
        history_size=50,
        tolerance_grad=1e-13,
        tolerance_change=1e-16,
    )
    want = (target.flatten(-2) - B0) / (DQ * BPRIME)
    trace = []

    def loss():
        return (native_feature(x @ w[:-1] + w[-1], co, True) - want).square().mean()

    def closure():
        opt.zero_grad(set_to_none=True)
        y = loss()
        y.backward()
        assert torch.isfinite(w.grad).all()
        trace.append(float(y.detach()))
        return y

    opt.step(closure)
    with torch.no_grad():
        value = float(loss())
    return w.detach(), dict(trace=trace, end=value, iters=opt.state[w]["n_iter"])


def run(folder, out):
    out.mkdir(exist_ok=False)
    torch.set_num_threads(1)
    p = torch.load(folder / "common.pt", weights_only=True)["p"]
    assert digest(p) == read("renewal_teacher.json")["p"]
    co = lookup().double()
    build()
    _ = torch.optim.LBFGS([torch.zeros(1, requires_grad=True)])
    rows = []
    for seed in SEEDS:
        x, q = load_observations(folder, seed)
        ts = {}
        with timer(ts, "fit"):
            w, report = fit(x, q, p, co)
        name = f"lbfgs_{seed}.pt"
        rows.append(
            dict(
                name=name,
                weight=save_candidate(out / name, w),
                seed=seed,
                target=digest(q),
                seconds=ts,
                **report,
            )
        )
        print(
            seed,
            report["iters"],
            len(report["trace"]),
            report["end"],
            file=sys.stderr,
            flush=True,
        )
    return dict(
        torch=str(torch.__version__),
        source=sources(
            "renewal_lbfgs.py",
            "RENEWAL_BLIND_PLAN.md",
            "renewal_distill.py",
            "renewal_teacher.json",
            "renewal_native.py",
            "renewal_system.c",
        ),
        rows=rows,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1]), Path(sys.argv[2])),
            allow_nan=False,
            separators=(",", ":"),
        )
    )

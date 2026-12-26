"""Refit immutable representations, then time the three curvature choices."""

from pathlib import Path
import sys
import torch
from shd_reversible import inputs, SEEDS, save
from target_repair import evaluate
from ce_trial import BODIES, design
from ce_head import data, values, residual
from head_curvature import SOLVERS, check_small, solve
from vocab_model import timer, digest
from relation_results import read, check
from relation_data import sha


def main(path, out, seed):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    out.mkdir(exist_ok=True)
    idx = SEEDS.index(seed)
    prior = read(f"repair_{seed}.json")
    check(prior["fixed"]["sources"])
    batches = inputs(path)
    files = [
        "CURVATURE_PLAN.md",
        "head_curvature.py",
        "curvature_trial.py",
        "ce_head.py",
        "ce_trial.py",
    ]
    for i, name in enumerate(BODIES[idx:] + BODIES[:idx]):
        dest = out / f"curvature_{seed}_{name}.json"
        parent = f"ce_{seed}_{name}.json"
        old = read(parent)
        check(old["fixed"]["sources"])
        spec = dict(
            seed=seed,
            body=name,
            torch=str(torch.__version__),
            sources={p: sha(p) for p in files + [parent]},
        )
        if dest.exists():
            assert read(dest)["fixed"] == spec
            continue
        X, meta = design(name, seed, batches, prior)
        assert all(
            meta[k] == old["design"][k] for k in ["train", "valid", "test", "encoder"]
        )
        x, a, b = X
        y = batches[0][1]
        pos = (i + idx) % 3
        entry = dict(fixed=spec, design=meta, results={})
        for m in SOLVERS[pos:] + SOLVERS[:pos]:
            clock = {}
            with timer(clock, "head"):
                head, trace = solve(x, y, m)
            w = torch.cat([head[0], head[1][None]])
            with timer(clock, "score"):
                f, g = values(*data(x, y), w)
                assert abs(residual(g) - trace["gap"]) < 1e-11
                valid = evaluate(a, head, batches[1])
                test = evaluate(b, head, batches[2])
            entry["results"][m] = dict(
                weight=digest(w),
                clock=clock,
                trace=trace,
                objective=float(f),
                valid=valid,
                test=test,
            )
        if i == 0:
            entry["small"] = check_small()
        save(dest, entry)
        print(
            seed,
            name,
            [
                (m, r["trace"]["steps"], round(r["trace"]["gap"], 9), r["test"]["held"])
                for m, r in entry["results"].items()
            ],
            flush=True,
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))

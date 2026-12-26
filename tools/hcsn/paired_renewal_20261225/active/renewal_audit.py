"""Post-fit audit with separate privileged evaluation inputs and frozen prior head."""

from pathlib import Path
import json, sys, torch
from shd_reversible import inputs
from hit_label import SEEDS, lookup
from hit_scale import quantize
from vocab_model import timer, digest
from renewal_native import native_feature, build
from renewal_distill import load_observations
from renewal_speech import report, sources
from relation_results import check, read
from quotes import B0, BPRIME, DQ


def students(seed, folder):
    direct, bp = read("renewal_write.json"), read("renewal_distill.json")
    check(direct["source"])
    check(bp["source"])
    for row in direct["rows"]:
        if row["seed"] != seed:
            continue
        for mode, item in row["fits"].items():
            ts = row["seconds"]
            yield (
                row["n"],
                row["t"],
                row["bits"],
                mode,
                row["target"],
                item["weight"],
                folder / "student" / item["name"],
                ts["recover"]["cpu"] + ts[mode]["cpu"],
            )
    for row in bp["rows"]:
        if row["seed"] == seed:
            yield (
                64,
                16,
                row["bits"],
                "bp",
                row["source"],
                row["weight"],
                folder / "student_bp" / row["name"],
                row["seconds"]["fit"]["cpu"],
            )


@torch.no_grad()
def evaluate(test, folder, seed):
    data = folder / "school"
    X, target = load_observations(data, seed)
    teach = read("renewal_teacher.json")
    pri = next(k for k in teach["rows"] if k["seed"] == seed and not k["shared"])
    state = torch.load(data / f"audit{seed}.pt", weights_only=True)
    assert [digest(state[k]) for k in ("W", "h", "p", "b")] == pri["weights"]
    ref = torch.cat([state["p"], state["b"][None]])
    norm = torch.load(data / "common.pt", weights_only=True)
    assert digest(norm["p"]) == teach["p"]
    with torch.enable_grad():
        co = lookup().double()
    x, y, s = test

    def latent(q, w):
        return native_feature(q @ w[:-1] + w[-1], co, True)

    def score(w):
        f = torch.cat([latent(a, w).flatten(1) for a in x.split(128)])
        return torch.nn.functional.linear(
            (f - norm["mean"]) / norm["sd"], state["W"], state["h"]
        )

    baseline = score(ref)
    assert report(baseline, y, s) == pri["test"]
    rows = []
    for n, t, bits, mode, observed, weight, path, cpu in students(seed, folder):
        use = target[:n, :t]
        q = quantize(use, bits)
        assert digest(q) == observed
        w = torch.load(path, weights_only=True)
        assert tuple(w.shape) == (71, 24) and digest(w) == weight
        prediction = latent(X[:n, :t], w).reshape_as(q)
        err = prediction - (q - B0) / (DQ * BPRIME)
        truth = prediction - (use - B0) / (DQ * BPRIME)
        seconds = {}
        with timer(seconds, "test"):
            result = score(w)
        misses = (result.argmax(1) != baseline.argmax(1)).sum()
        rows.append(
            dict(
                seed=seed,
                n=n,
                t=t,
                bits=bits,
                mode=mode,
                weight=weight,
                source=observed,
                delta=float((w - ref).abs().max()),
                frobenius=float((w - ref).norm()),
                quoted_loss=float(err.square().mean()),
                price_max=float(truth.abs().max()) * (DQ * BPRIME),
                raw_mse=float(truth.square().mean()) * (DQ * BPRIME) ** 2,
                scores=float((result - baseline).abs().max()),
                changes=int(misses),
                test=report(result, y, s),
                fit_cpu=cpu,
                test_cpu=seconds["test"]["cpu"],
            )
        )
    assert len(rows) == 27
    return dict(
        source=sources(
            "renewal_audit.py",
            "renewal_write.json",
            "renewal_distill.json",
            "renewal_teacher.json",
            "renewal_native.py",
            "renewal_system.c",
            "renewal_identify.py",
        ),
        torch=str(torch.__version__),
        rows=rows,
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    build()
    data = inputs(sys.argv[1])[-1]
    for seed in SEEDS:
        res = evaluate(data, Path(sys.argv[2]), seed)
        with open(f"renewal_audit_{seed}.json", "x") as f:
            print(json.dumps(res, allow_nan=False, separators=(",", ":")), file=f)
        print(seed, "done", flush=True)

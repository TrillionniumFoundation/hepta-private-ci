"""A full-batch BP control fitting observed prices without any trained teacher parameters."""

from pathlib import Path
import sys, json, torch
from hit_label import SEEDS, lookup
from hit_scale import quantize
from renewal_speech import sources
from renewal_native import native_feature, build
from quotes import B0, DQ, BPRIME
from vocab_model import timer, digest
from relation_results import read


def load_observations(folder, seed):
    obs = torch.load(folder / f"input{seed}.pt", weights_only=True)
    assert set(obs) == {"x", "price"}
    x, p = obs["x"], obs["price"]
    prior = next(
        r
        for r in read("renewal_teacher.json")["rows"]
        if r["seed"] == seed and not r["shared"]
    )
    assert digest(x) == prior["inputs"] and digest(p) == prior["prices"]
    return x, p


def save_candidate(out, params):
    with out.open("xb") as f:
        torch.save(params, f)
    return digest(params)


def learn(x, price, initial, co):
    p = initial.detach().clone().requires_grad_()
    b = initial.new_zeros(24, requires_grad=True)
    params = [p, b]
    opt = torch.optim.AdamW(params, lr=0.002, weight_decay=0.01)
    want = (price.flatten(-2) - B0) / (DQ * BPRIME)
    trace = []
    for i in range(192):
        opt.zero_grad(set_to_none=True)
        got = native_feature(x @ p + b, co, True)
        loss = (got - want).square().mean()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
        opt.step()
        if i in (0, 7, 15, 31, 63, 95, 127, 159, 191):
            trace.append(float(loss.detach()))
    with torch.no_grad():
        end = float((native_feature(x @ p + b, co, True) - want).square().mean())
    return torch.cat((p.detach(), b.detach()[None]), 0), trace, end


def run(folder, out):
    out.mkdir(exist_ok=False)
    torch.set_num_threads(1)
    common = {}
    with timer(common, "init"):
        init = torch.load(folder / "common.pt", weights_only=True)["p"]
        assert digest(init) == read("renewal_teacher.json")["p"]
        co = lookup().double()
        build()
        _ = torch.optim.AdamW([torch.zeros(1, requires_grad=True)])
    rows = []
    for seed in SEEDS:
        x, price = load_observations(folder, seed)
        for bits in (None, 24, 16):
            clock = {}
            target = quantize(price, bits)
            with timer(clock, "fit"):
                params, trace, end = learn(x, target, init, co)
            name = f"{seed}_bp_{bits}.pt"
            rows.append(
                dict(
                    seed=seed,
                    bits=bits,
                    source=digest(target),
                    name=name,
                    weight=save_candidate(out / name, params),
                    trace=trace,
                    end=end,
                    seconds=clock,
                )
            )
            print(seed, bits, end, file=sys.stderr, flush=True)
    return dict(
        torch=str(torch.__version__),
        source=sources(
            "renewal_distill.py",
            "RENEWAL_WRITE_PLAN.md",
            "renewal_teacher.json",
            "renewal_native.py",
            "renewal_system.c",
        ),
        common=common,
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

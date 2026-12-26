"""Student fits from only training observations. Teacher state is not an input."""

import sys, json, torch
from pathlib import Path
from hit_label import lookup, SEEDS, table
from hit_scale import quantize
from vocab_model import timer, digest
from renewal_identify import trace, invert, solve, collision
from renewal_distill import load_observations, save_candidate
from renewal_speech import sources

MODES = ("plain", "slope", "guard")


def run(folder, out):
    torch.set_num_threads(1)
    out.mkdir(exist_ok=False)
    stage = {}
    with timer(stage, "table"):
        co = lookup().double()
    rows = []
    for seed in SEEDS:
        x, p = load_observations(folder, seed)
        for bits in (None, 24, 16):
            for n, t in ((16, 1), (64, 1), (16, 16), (64, 16)):
                print(seed, bits, n, t, file=sys.stderr, flush=True)
                X = x[:n, :t]
                target = quantize(p[:n, :t], bits)
                times = {}
                with timer(times, "recover"):
                    r, extra = trace(target)
                    z, mask, slope, info = invert(r, co)
                fits = {}
                for mode in MODES if t > 1 else ("slope",):
                    with timer(times, mode):
                        active = mask if mode != "guard" else mask & (r > 0.002)
                        W, result = solve(X, z, active, slope, mode != "plain")
                        low = r <= 0.002
                        projected = table(0.75 * (X @ W[:-1] + W[-1]), co)
                        quiet = projected[low]
                        result.update(
                            quiet=int(low.sum()),
                            violations=int((quiet > 0.003).sum()),
                            highest=float(quiet.max()) if len(quiet) else 0.0,
                            usable=active.sum((0, 1)).tolist(),
                            dropped=int((~active).sum()),
                        )
                    name = f"{seed}_{bits}_{n}_{t}_{mode}.pt"
                    if t == 1:
                        result["collision"] = collision(X, W, co)
                    result.update(name=name, weight=save_candidate(out / name, W))
                    fits[mode] = result
                rows.append(
                    dict(
                        seed=seed,
                        bits=bits,
                        n=n,
                        t=t,
                        target=digest(target),
                        drive=extra,
                        masks=info,
                        seconds=times,
                        fits=fits,
                    )
                )
    return dict(
        source=sources(
            "renewal_write.py",
            "renewal_identify.py",
            "renewal_distill.py",
            "RENEWAL_WRITE_PLAN.md",
            "RENEWAL_CENSOR_PLAN.md",
            "renewal_teacher.json",
        ),
        common=stage,
        torch=str(torch.__version__),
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

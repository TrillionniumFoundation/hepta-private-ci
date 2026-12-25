"""Independent HIA/NumPy/analytical replay, with no classifier choice on replay outputs."""

import json
from pathlib import Path
import sys
import tempfile
import torch
import numpy as np
from native_src import HEAD, TOTAL
from native_check import build, quant, invoke, digest, guards
from quote_src import src, OUTPUT
from quote_integer import fixed, pack
from fit_quotes import Model, coefficients
from panel import restore
from quote_labels import name
from quotes import receive, step_block
from sensors import data


@torch.inference_mode()
def replay(net, tabs, f, x, y, source, target):
    X = quant(x.numpy())
    M = pack(net, tabs)
    n = len(x)
    info = dict(
        model=source,
        packet_bytes=M.nbytes,
        model_digest=digest(M.tobytes()),
        words=n * OUTPUT,
        quotes=768 * n,
        guards=guards(f, X[0], M, OUTPUT),
    )
    actual, pred = invoke(f, X, M, OUTPUT)
    info["execution"] = digest(actual.tobytes())
    info["output_class_digest"] = digest(pred.astype("u1").tobytes())
    ref = np.concatenate([fixed(c, M) for c in np.array_split(X, 12)])
    if not np.array_equal(ref, actual) or not np.array_equal(
        actual[:, HEAD:TOTAL].argmax(1), pred
    ):
        raise ValueError("machine vs oracle")
    approx = torch.cat([net(z) for z in x.split(512)]).double()
    logits = torch.tensor(actual[:, HEAD:TOTAL], dtype=torch.float64) / (1 << 22)
    quotes = torch.from_numpy(actual[:, TOTAL:].reshape(n, 2, 8, 48)).double() / (
        1 << 40
    )
    if not np.array_equal(approx.argmax(1).numpy(), target):
        raise ValueError("cold model")
    info["activation_error"] = []
    exact = net.double()
    u = x.double()
    for j, layer in enumerate(exact.body):
        values = torch.cat(
            [step_block(layer(s), feedback=exact.feedback)[0] for s in u.split(384)]
        )
        delta = values - quotes[:, j]
        info["activation_error"].append(
            dict(
                barrier_max=float(delta.abs().max()),
                barrier_mean=float(delta.abs().mean()),
                decoded_max=float(
                    (receive(values) - receive(quotes[:, j])).abs().max()
                ),
            )
        )
        u = receive(values)
    full = exact.head(u.mean(1))
    if not torch.isfinite(full).all():
        raise ArithmeticError("nonfinite")
    top = full.topk(2, dim=1).values
    margin = top[:, 0] - top[:, 1]
    arg = full.argmax(1)
    info.update(exact_correct=int((arg == y).sum()), min_margin=float(margin.min()))
    for key, a in [("training", approx), ("hia", logits)]:
        err = (full - a).abs().amax(1)
        changed = arg != a.argmax(1)
        safe = margin > 2 * err
        if (changed & safe).any():
            raise ArithmeticError("argmax")
        info[key] = dict(
            correct=int((a.argmax(1) == y).sum()),
            max_logit_error=float(err.max()),
            mean_max_error=float(err.mean()),
            changed=int(changed.sum()),
            changed_rows=torch.nonzero(changed).flatten().tolist(),
            margin_checked=int(safe.sum()),
            all_with_global_gap=int((margin > 2 * err.max()).sum()),
        )
    return info


def run(asm, archive):
    torch.set_num_threads(1)
    tabs = coefficients()
    x, y = data("cpu", Path(archive).read_bytes())[2]
    log = json.loads(Path("quote_labels.json").read_text())
    tests = []
    with tempfile.TemporaryDirectory() as tmp:
        f, meta = build(asm, Path(tmp), "quote.hepta", src)
        for flag in [False, True]:
            nm = name(flag)
            for source, p, rows in [
                ("transfer", "weights.json", log["transfer"]),
                (
                    "write",
                    "quote_" + nm + ".json",
                    [r for r in log["results"] if r["algorithm"] == "write"],
                ),
            ]:
                t = Model(restore(Path(p)), tabs, flag)
                target = next(r["pred"] for r in rows if r["model"] == nm)
                info = replay(t, tabs, f, x, y, nm, list(map(int, target)))
                tests.append(dict(method=source, **info))
                print(nm, source, info["exact_correct"], info["hia"], flush=True)
    return dict(build=meta, records=tests)


if __name__ == "__main__":
    Path("quote_replay.json").write_text(
        json.dumps(run(*sys.argv[1:]), indent=2, allow_nan=False) + "\n"
    )

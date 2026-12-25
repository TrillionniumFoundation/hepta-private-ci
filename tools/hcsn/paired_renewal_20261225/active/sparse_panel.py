"""Count compiler, compact finite-state evaluation, disjoint slices and validation gates."""

from pathlib import Path
import hashlib, json, math, sys
import numpy as np
import torch
from byte_direct import learn, stamp, conditional
from byte_net import raw, split
from byte_host import suffix
from maturity import confirmation
from sparse_write import compile_table, predict, Table, BYTE_CAP, COEFF_BYTES


def score(table, panel, scale=1):
    x, y = [a.numpy().ravel() for a in panel]
    n = len(y)
    loss = np.zeros(n)
    correct = 0
    start = stamp()
    for k in range(0, n, 4096):
        i = x[k : k + 4096]
        j = y[k : k + 4096]
        logp = predict(table, i, scale)
        loss[k : k + len(j)] = -logp[np.arange(len(j)), j] / math.log(2)
        correct += int((logp.argmax(1) == j).sum())
    cost = stamp() - start
    if not np.isfinite(loss).all():
        raise ArithmeticError("scores")
    return dict(
        n=n,
        correct=correct,
        bpb=float(loss.mean()),
        blocks=loss.reshape(-1, 512).mean(1).tolist(),
        time=cost.tolist(),
    )


def compare(model, table, x):
    e = np.zeros(4)
    levels = [table.truncate(k) for k in range(1, 5)]
    for k in range(0, len(x), 4096):
        j = x[k : k + 4096]
        for level, q in enumerate(conditional(model, j)):
            if level:
                err = abs(np.exp(predict(levels[level - 1], j)) - q).max()
                e[level - 1] = max(e[level - 1], err)
    if e.max() > 1e-12:
        raise ArithmeticError(e)
    x0 = x[:1024].copy()
    x1 = x0.copy().reshape(-1, 64)
    x1[:, 32:] = (x1[:, 32:] + 13) % 128
    diff = abs(predict(table, x0) - predict(table, x1.ravel())).reshape(-1, 64, 128)
    if diff[:, :32].max() != 0 or diff[:, 32:].max() == 0:
        raise ArithmeticError("causal")
    return dict(
        values=len(x) * 128,
        orders=e.tolist(),
        causal=[diff[:, :32].max(), diff[:, 32:].max()],
    )


def build(path):
    torch.set_num_threads(1)
    start = stamp()
    train, val, test = split(raw(path), "cpu")
    extra = confirmation(Path(path).read_bytes()[524288 : 524288 + 131073], "cpu")
    final = suffix(path)
    t = stamp()
    model = learn(train[:-1].numpy(), train[1:].numpy())
    u = stamp()
    table = compile_table(model)
    v = stamp()
    return (
        model,
        table,
        dict(validation=val, test=test, confirmation=extra, suffix=final),
        dict(load=(t - start).tolist(), count=(u - t).tolist(), write=(v - u).tolist()),
    )


def mechanisms(full):
    for n in range(1, 5):
        yield "exact" + str(n), lambda n=n: full.truncate(n), False
    yield "packed4", lambda: full, True
    for ranking in ["frequency", "yield"]:
        for budget in [BYTE_CAP, BYTE_CAP - COEFF_BYTES]:
            yield (
                ranking + str(budget),
                lambda b=budget, r=ranking: full.under(b, r),
                True,
            )


def fit(path):
    model, full, panels, info = build(path)
    result = dict(
        fit=info,
        check=compare(model, full, panels["validation"][0].numpy().ravel()),
        curve_bytes=COEFF_BYTES,
        clock=["wall", "process"],
        models={},
    )
    for tag, fn, quant in mechanisms(full):
        t = stamp()
        original = fn()
        blob = original.pack()
        net = Table.unpack(blob) if quant else original
        cost = (stamp() - t).tolist()
        stats = dict(
            net.stats(),
            quantized=quant,
            compact_sha256=hashlib.sha256(blob).hexdigest(),
            max_quantization_error=float(np.max(abs(original.values - net.values))),
            build=cost,
        )
        for name, panel in panels.items():
            stats[name] = score(net, panel)
        if quant and tag != "packed4":
            for name in ["test", "confirmation", "suffix"]:
                profile = score(original, panels[name])
                stats[name]["unpacked_bpb"] = profile["bpb"]
                # Matching drive at .999, normalized as 1, with smooth global slopes.
                soft = score(net, panels[name], 0.999)
                stats[name]["attenuated_bpb"] = soft["bpb"]
        print(
            tag,
            stats["packed"],
            [round(stats[k]["bpb"], 6) for k in panels],
            flush=True,
        )
        result["models"][tag] = stats
    return result


if __name__ == "__main__":
    Path("sparse_panel.json").write_text(
        json.dumps(fit(sys.argv[1]), separators=(",", ":"), allow_nan=False) + "\n"
    )

"""Supervised two-layer writes when every public wire is the repriced barrier."""

from pathlib import Path
from time import perf_counter as now, process_time
import random
import json
import sys

import torch
import torch.nn.functional as F

from bench import build, fit, SEEDS
from fit_quotes import Model, coefficients
from panel import save, restore
from sensors import data
from write import set_weights, normalized_solve
from block_write import weights, select


def name(flag):
    return "feedback" if flag else "output"


def encode(net, z):
    return torch.cat([net.block(batch) for batch in z.split(512)])


@torch.inference_mode()
def write(net, table, train, val):
    start = now()
    x, y = train
    a, b = val
    Y = F.one_hot(y, 6).to(x)
    layers = []
    for layer in net.body:
        t = now()
        bank = weights(x, y, table, "hx", (0.5, 1.4), (0.001, 0.1))
        pool = []
        for g in bank.split(24, 1):
            wire = encode(net, x @ g[:-1] + g[-1])
            pool.append(torch.stack(wire.mean(1).chunk(2, -1), -1))
        pool = torch.cat(pool, 1)
        cut = now()
        keep, progress, err = select(pool, Y, 24, penalty=0.001, verify=True)
        set_weights(layer, bank[:, keep])
        x = encode(net, layer(x))
        a = encode(net, layer(a))
        check = torch.stack(x.mean(1).chunk(2, -1), -1)
        torch.testing.assert_close(check, pool[:, keep], atol=4.0e-5, rtol=2.0e-4)
        layers.append(
            dict(
                selected=keep,
                objective=progress,
                error=err,
                candidate_seconds=cut - t,
                rest=now() - cut,
            )
        )
    best = -1
    hist = []
    for lam in [0.0001, 0.001, 0.01, 0.1]:
        w = normalized_solve(x.mean(1), Y, lam)
        set_weights(net.head, w)
        cnt = int((net.head(a.mean(1)).argmax(1) == b).sum())
        hist.append([cnt / len(b), now() - start])
        if cnt > best:
            best, chosen, alpha = cnt, w, lam
    set_weights(net.head, chosen)
    if any(p.grad is not None for p in net.parameters()):
        raise ValueError("unexpected gradients")
    return dict(
        layers=layers,
        history=hist,
        validation=best / len(b),
        ridge=alpha,
        seconds=now() - start,
    )


@torch.inference_mode()
def score(net, test, people):
    x, y = test
    pred = torch.cat([net(z).argmax(1) for z in x.split(512)])
    ok = pred == y
    return dict(
        correct=int(ok.sum()),
        pred="".join(map(str, pred.tolist())),
        subjects=[
            [int(p), int(ok[people == p].sum()), int((people == p).sum())]
            for p in sorted(set(people))
        ],
    )


def run(archive):
    start = now()
    torch.set_num_threads(1)
    tr, val, test, people = data("cpu", Path(archive).read_bytes())
    t = now()
    tabs = coefficients()
    out = dict(
        prep=t - start,
        table_time=now() - t,
        torch=torch.__version__,
        results=[],
        transfer=[],
    )
    for flag in (False, True):
        base = restore(Path("weights.json"))
        m = Model(base, tabs, flag)
        out["transfer"].append(dict(model=name(flag), **score(m, test, people)))
        for alg in ("write", "bp"):
            proto = build("hx_bp", 53, "cpu")
            m = Model(proto, tabs, flag)
            a, b = tuple(z[:256] for z in tr), tuple(z[:128] for z in val)
            if alg == "bp":
                fit(m, "quote_bp", a, b, 53, 1)
            else:
                write(m, proto.table, a, b)
    out["warm_and_transfer"] = now() - t - out["table_time"]
    for seed in SEEDS[:3]:
        order = [(f, method) for f in (False, True) for method in ("write", "bp")]
        random.Random(232 + seed).shuffle(order)
        for flag, alg in order:
            proto = build("hx_bp", seed, "cpu")
            net = Model(proto, tabs, flag)
            t, c = now(), process_time()
            r = (
                write(net, proto.table, tr, val)
                if alg == "write"
                else fit(net, "quote_bp", tr, val, seed)
            )
            r.update(
                wall=now() - t,
                process=process_time() - c,
                model=name(flag),
                algorithm=alg,
                seed=seed,
            )
            r.update(score(net, test, people))
            with torch.inference_mode():
                actual = int((net(val[0]).argmax(1) == val[1]).sum())
            if actual != round(len(val[1]) * r["validation"]):
                raise ArithmeticError("selected model")
            if alg == "write":
                path = Path("quote_" + name(flag) + ".json")
                if seed == 113:
                    save(net, path)
                cold = Model(restore(path), tabs, flag)
                if (
                    any(
                        not torch.equal(a, b)
                        for a, b in zip(
                            cold.parameters(), net.parameters(), strict=True
                        )
                    )
                    or score(cold, test, people)["pred"] != r["pred"]
                ):
                    raise ArithmeticError("checkpoint")
            out["results"].append(r)
            print(
                seed,
                name(flag),
                alg,
                actual,
                r["correct"],
                round(r["wall"], 3),
                flush=True,
            )
            Path("quote_labels.json").write_text(
                json.dumps(out, allow_nan=False, separators=(",", ":")) + "\n"
            )


if __name__ == "__main__":
    run(sys.argv[1])

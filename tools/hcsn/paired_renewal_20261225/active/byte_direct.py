"""Continuous inverse writes on the same two-layer net. Only training labels enter counts."""

from pathlib import Path
import json, sys, time
import numpy as np
import torch
from byte_net import Net, raw, assess, causal, split
from byte_host import suffix
from paired import invert_speed, speed


def stamp():
    return np.array([time.perf_counter(), time.process_time()])


def contexts(x, h=4):
    k = np.zeros(len(x), dtype=np.uint32)
    for i in range(h):
        k = (k << 7) | np.roll(x, i).astype(np.uint32)
        yield k


def learn(x, y, order=4):
    # No crossings from the first sample to the last. All train substrings are counted.
    base = np.bincount(y, minlength=128) + 0.5
    base /= base.sum()
    counts = []
    for i, k in enumerate(contexts(x, order)):
        words, idx = np.unique(k[i:], return_inverse=True)
        c = np.zeros((len(words), 128), dtype=np.int32)
        np.add.at(c, (idx, y[i:]), 1)
        assert c.sum() == len(x) - i
        counts.append((words, c))
    return base, counts


def conditional(model, x, order=4):
    base, counts = model
    p = np.broadcast_to(base, (len(x), 128)).copy()
    yield p
    pos = np.arange(len(x)) % 64
    for i, (k, (w, c)) in enumerate(
        zip(contexts(x, order), counts[:order], strict=True)
    ):
        idx = np.minimum(np.searchsorted(w, k), len(w) - 1)
        rows = np.flatnonzero((pos >= i) & (w[idx] == k))
        a = c[idx[rows]]
        p[rows] = (a + 8 * p[rows]) / (a.sum(1)[:, None] + 8)
        yield p


def evaluate(model, panel):
    inputs, labels = (ar.numpy().ravel() for ar in panel)
    keys = (0, 1, 2, 4)
    nll = {k: [] for k in keys}
    correct = {k: 0 for k in keys}
    for offset in range(0, len(labels), 4096):
        x = inputs[offset : offset + 4096]
        y = labels[offset : offset + 4096]
        for k, p in enumerate(conditional(model, x)):
            if k in keys:
                np.testing.assert_allclose(p.sum(1), 1, rtol=1e-12)
                nll[k].extend(
                    (-np.log2(p[np.arange(len(x)), y])).reshape(-1, 512).mean(1)
                )
                correct[k] += int((p.argmax(1) == y).sum())
    return {
        k: dict(n=len(labels), correct=correct[k], bpb=np.mean(nll[k]), blocks=nll[k])
        for k in keys
    }


def integrity(model):
    # Compare to direct suffix lookup with no packed keys or global rolls.
    a = np.arange(128, dtype=np.int64)
    x = np.tile(a, 2)
    x[64:128] = (x[:64] * 3 + 7) % 128
    x[128:] = x[127::-1]
    base, c = model
    for t, p in enumerate(conditional(model, x)):
        for j in range(len(x)):
            q = base
            for l in range(min(t, j % 64 + 1)):
                w, v = c[l]
                ids = np.where(
                    w == sum(int(x[j - l + h]) << (7 * h) for h in range(l + 1))
                )[0]
                if len(ids):
                    cc = v[ids[0]]
                    q = (cc + 8 * q) / (cc.sum() + 8)
            np.testing.assert_array_equal(p[j], q)
    return 5 * len(x)


@torch.inference_mode()
def install(model):
    net = Net("pair").eval()
    cond = list(conditional(model, np.arange(128), 1))[-1]
    u, d, _ = np.linalg.svd(np.log(cond / model[0]), full_matrices=False)
    u = u[:, :48]
    u = u / u[np.argmax(abs(u), 0), np.arange(48)]
    desired = torch.from_numpy(0.5 + 0.35 * u)
    table = net.table.double()
    net.input.weight.copy_(invert_speed(desired, table))
    net.one.weight.copy_(torch.eye(48))
    net.one.bias.zero_()
    net.two.weight.copy_(torch.eye(48).repeat(1, 2))
    net.two.bias.fill_(
        invert_speed(torch.tensor(0.5, dtype=torch.float64), table).item()
    )
    err = float((speed(net.one(net.input.weight), net.table) - desired).abs().max())
    if err > 2e-5:
        raise ArithmeticError(err)
    return net, dict(
        projection_error=err,
        singular=d[:48].tolist(),
        parameters=sum(p.numel() for p in net.parameters()),
    )


def ridge(gram, cross, n, lam):
    mean = gram[:-1, -1] / n
    my = cross[-1] / n
    s = gram[:-1, :-1] / n - np.outer(mean, mean)
    a = cross[:-1] / n - np.outer(mean, my)
    w = np.linalg.solve(s + lam * np.diag(np.diag(s).clip(min=1.0e-12)), a)
    return w.T, my - mean @ w


def set_head(net, params):
    w, b = params
    net.head.weight.copy_(torch.from_numpy(w))
    net.head.bias.copy_(torch.from_numpy(b))


@torch.inference_mode()
def fit(model, train, val, test, last):
    t0 = stamp()
    net, info = install(model)
    t1 = stamp()
    gram = np.zeros((97, 97))
    rhs = {k: np.zeros((97, 128)) for k in (1, 4)}
    charge = {k: np.zeros(2) for k in rhs}
    for b in train[:-1].view(-1, 64).split(64):
        z = net.features(b).reshape(-1, 96).numpy().astype(float)
        z = np.c_[z, np.ones(len(z))]
        gram += z.T @ z
        t = stamp()
        for i, p in enumerate(conditional(model, b.numpy().ravel())):
            if i in rhs:
                rhs[i] += z.T @ np.log(p)
                charge[i] += stamp() - t
                t = stamp()
    t2 = stamp()
    assert gram[-1, -1] == len(train) - 1
    info.update(
        install=(t1 - t0).tolist(),
        moments=(t2 - t1).tolist(),
        assignment={k: x.tolist() for k, x in charge.items()},
    )
    for k, targets in rhs.items():
        t = stamp()
        path = []
        for lam in (1.0e-4, 0.001, 0.01, 0.1):
            params = ridge(gram, targets, len(train) - 1, lam)
            set_head(net, params)
            s = assess(net, val)["bpb"]
            if not path or s < min(r[1] for r in path):
                chosen = params
                best = [lam, s]
            path.append([lam, s, *(stamp() - t)])
        set_head(net, chosen)
        dt = stamp() - t
        score = assess(net, test)
        score["suffix"] = assess(net, last)
        info[str(k)] = dict(
            validation=best,
            grid=path,
            test=score,
            causal=causal(net, test),
            selection=dt.tolist(),
        )
        print("head", k, best, score["bpb"], score["suffix"]["bpb"], flush=True)
    return info


def run(path):
    torch.set_num_threads(1)
    t = stamp()
    train, val, test = split(raw(path), "cpu")
    last = suffix(path)
    t0 = stamp()
    model = learn(train[:-1].numpy(), train[1:].numpy())
    t1 = stamp()
    meta = dict(
        clock=["wall", "process"],
        load=(t0 - t).tolist(),
        count=(t1 - t0).tolist(),
        test_checks=integrity(model),
    )
    sizes = np.cumsum([model[0].nbytes] + [k.nbytes + c.nbytes for k, c in model[1]])
    meta.update(bytes=sizes.tolist(), contexts=[len(w) for w, c in model[1]])
    for name, panel in (("validation", val), ("test", test), ("suffix", last)):
        t = stamp()
        result = evaluate(model, panel)
        meta[name] = result
        meta[name + "_cost"] = (stamp() - t).tolist()
        print(name, [v["bpb"] for v in result.values()], flush=True)
    meta["network"] = fit(model, train, val, test, last)
    return meta


if __name__ == "__main__":
    Path("byte_direct.json").write_text(
        json.dumps(run(sys.argv[1]), allow_nan=False, separators=(",", ":")) + "\n"
    )

"""BP panel on identical SHD inputs. Separate fixed encodings from end-to-end optimization."""

import torch, json, sys
from torch import nn
from torch.nn import functional as F
from shd_reversible import inputs
from hit_label import lookup, SEEDS
from orbit_write import scale
from vocab_model import timer, digest
from renewal_speech import ARMS, Encoder, axes, report, sources


def trial(arm, seed, path, p, co, freeze):
    (x, y), (u, v), (a, b, s) = path
    seconds = {}
    torch.manual_seed(seed)
    with timer(seconds, "prepare"):
        net = Encoder(p, arm, co)
        head = nn.Linear(16 * 24, 20, dtype=p.dtype)
        nn.init.zeros_(head.weight)
        nn.init.zeros_(head.bias)
        params = list(head.parameters()) + ([] if freeze else list(net.parameters()))
        opt = torch.optim.AdamW(params, lr=0.002, weight_decay=0.01)
        gen = torch.Generator().manual_seed(seed)
        ids = torch.randint(len(x), (192, 96), generator=gen)
    with torch.no_grad(), timer(seconds, "calibrate"):
        f = torch.cat([net(t) for t in x.split(128)])
        z, mu, sd = scale(f)

    def project(X):
        return (net(X) - mu) / sd

    norm = []
    trace = []
    with timer(seconds, "learn"):
        for j, idx in enumerate(ids):
            opt.zero_grad(set_to_none=True)
            y1 = head(z[idx] if freeze else project(x[idx]))
            loss = F.cross_entropy(y1, y[idx])
            loss.backward()
            norm.append(
                float(nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True))
            )
            opt.step()
            if j in (0, 15, 31, 63, 95, 127, 159, 191):
                trace.append(float(loss.detach()))

    def scores(q):
        return torch.cat([head(project(t)) for t in q.split(128)])

    with torch.no_grad(), timer(seconds, "valid"):
        zv = scores(u)
    with torch.no_grad(), timer(seconds, "test"):
        za = scores(a)
    valid = report(zv, v)
    test = report(za, b, s)
    assert all(torch.isfinite(t).all() for t in params)
    if freeze:
        assert net.proj.equal(p) and not net.bias.count_nonzero()
    return dict(
        arm=arm,
        seed=seed,
        freeze=freeze,
        seconds=seconds,
        exposures=digest(ids),
        train_features=digest(f),
        params=sum(t.numel() for t in params),
        encoder=sum(t.numel() for t in net.parameters()),
        weights=[digest(t) for t in params],
        max_norm=max(norm),
        clipped=sum(w > 1 for w in norm),
        loss=trace,
        valid=valid,
        test=test,
    )


def run(path, seed):
    assert seed in SEEDS
    torch.set_num_threads(1)
    data = inputs(path)
    common = {}
    with timer(common, "pca"):
        p = axes(*data[0], "pca")
    with timer(common, "table"):
        co = lookup().double()
    # Initialize Adam outside timing. No persistent learned parameters.
    _ = torch.optim.AdamW([torch.zeros(1, requires_grad=True)])
    rows = []
    for j in range(len(ARMS) + 1):
        arm = (*ARMS, "attention")[(j + SEEDS.index(seed) * 3) % (len(ARMS) + 1)]
        for freeze in (True, False):
            print(seed, arm, freeze, file=sys.stderr, flush=True)
            rows.append(trial(arm, seed, data, p, co, freeze))
    return dict(
        source=sources("renewal_learn.py", "orbit_write.py"),
        version=str(torch.__version__),
        seed=seed,
        common=common,
        p=digest(p),
        rows=rows,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(sys.argv[1], int(sys.argv[2])), allow_nan=False, separators=(",", ":")
        )
    )

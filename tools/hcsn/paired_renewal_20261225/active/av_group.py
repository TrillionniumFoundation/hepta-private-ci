"""One fixed sequence kernel across seven encodings, with and without training-block offsets."""

import json
from pathlib import Path
from hashlib import sha256
import sys
import numpy as np
import torch
from torch.nn import functional as F
from av import prepare, VIEWS
from extension import new_data
from trajectory import PARTS
from paired import kernel
from contact_speech import net, excess
from cold_contact import onset
from stochastic_clock import encode as prices, decode as unpack, MU, PERIOD, WARM
from vocab_model import timer, digest
from relation_results import read
from soft_record import encode

ENCODERS = ["raw", "raw_lowpass", "speed", "speed_lowpass", "warm", "cold", "sigmoid"]
MASKED = {"warm_group", "warm_plain", "speed_lowpass_group", "raw_group"}
PENALTIES = [0.001, 0.01, 0.1, 1.0]


def load(s):
    folder = s / "decoded"
    panel = folder / "panel.npz"
    first = s / "panel.json"
    second = s / "panel2.json"
    ids = read("../av_results.json")["inputs"]
    plus = read("../extended.json")["metadata"]
    for key in ["manifest", "commit", "decoder", "inputs", "digests"]:
        assert ids[key] == read(first)[key] and plus[key] == read(second)[key], key
    (train, valid, a, b), actors, g, _ = prepare(panel, first)
    extra, y, people, split, _ = new_data(panel, folder / "followup.npz", second)
    assert train[0].shape == (1008, 8, 136)
    assert (train[1].reshape(-1, 6) == torch.arange(6)).all()
    assert (np.ptp(actors[g == 0].reshape(-1, 6), axis=1) == 0).all()
    rows = [
        (a[0], a[1].numpy(), actors[g == 2], 18),
        (b[0], b[1].numpy(), actors[g == 3], 6),
    ]
    for j, n in ((2, 36), (3, 12)):
        rows.append((extra[split == j], y[split == j], people[split == j], n))
    assert [len(r[0]) for r in rows] == [288, 96, 396, 130]
    return train, valid, rows


def project(a):
    """Apply the within-block projector to rows without materializing it."""
    q = a.reshape(-1, 6, a.shape[1])
    return (q - q.mean(1, keepdim=True)).reshape_as(a)


def center():
    with torch.enable_grad():
        v = torch.tensor(0.0, dtype=torch.float64, requires_grad=True)
        z = onset(net(v))
        g = torch.autograd.grad(z, v)[0]
        a = z.detach()
        return float(a.logit()), float(g / (a * (1 - a)))


def low(h):
    return kernel(8, h) @ h


def transform(name, x, ab, wire=False):
    v = x.double()
    if name == "raw":
        return v.flatten(1)
    if name == "raw_lowpass":
        return low(v).flatten(1)
    if name == "sigmoid":
        h = (ab[0] + ab[1] * v).sigmoid()
    else:
        h = torch.cat([onset(net(q)) for q in v.split(64)])
    if name == "speed":
        return h.flatten(1)
    if name == "speed_lowpass":
        z = low(h)
    elif wire:
        assert name == "warm"
        restored = []
        for a in h.transpose(1, 2).split(48):
            msg, _ = prices(a)
            first, second = unpack(msg)
            restored.append(
                torch.stack([first, 10.0 * (second * PERIOD / MU - first)], -1)
            )
        return torch.cat(restored).transpose(1, 2).flatten(1)
    else:
        z = excess(h.transpose(1, 2), 0.0 if name == "cold" else WARM).transpose(1, 2)
    return torch.stack((h, z), -1).flatten(1)


class Fixed:
    def __init__(self, x):
        self.mu = x.mean(0)
        self.scale = (x - self.mu).square().sum(1).mean().sqrt()
        self.data = (x - self.mu) / self.scale

    def gram(self, x):
        return (
            -0.5 * torch.cdist((x - self.mu) / self.scale, self.data).square()
        ).exp()

    def predict(self, x):
        return self.gram(x) @ self.weight + self.bias

    def fit(self, x, y, v, z, within):
        K = self.gram(x)
        V = self.gram(v)
        Y = F.one_hot(y, 6).double()
        self.bias = Y.mean(0)
        Y = Y - self.bias
        if within:
            G = project(project(K).T).T
            T = project(Y)
        else:
            G = K
            T = Y
        best = -1
        logs = []
        for p in PENALTIES:
            H = G + p * torch.eye(len(y), dtype=x.dtype)
            C = torch.linalg.cholesky(H)
            u = torch.cholesky_solve(T, C)
            a = project(u) if within else u
            count = int(((V @ a + self.bias).argmax(1) == z).sum())
            logs.append([p, count])
            if count > best:
                best = count
                self.penalty = p
                self.weight = a
        a = self.weight
        residual = K @ a - Y
        if within:
            residual = project(residual)
            offset = (
                torch.arange(len(x) // 6, dtype=x.dtype).repeat_interleave(6)[:, None]
                / 100
            )
            drift = float((project(K @ a + offset) - project(K @ a)).abs().max())
            cancel = float((a - project(a)).abs().max())
            assert drift < 1.0e-10 and cancel < 1.0e-10
        else:
            drift = cancel = None
        err = float((residual + self.penalty * a).abs().max())
        assert err < 1.0e-8
        return dict(
            history=logs,
            selected=self.penalty,
            valid=best,
            kkt=err,
            offset=drift,
            block=cancel,
            weights=digest(a),
            width=x.shape[1],
            stored=sum(
                q.numel() * q.element_size()
                for q in (self.weight, self.bias, self.mu, self.scale, self.data)
            ),
        )


def mask(x, name):
    q = x.clone()
    if name == "full":
        return q
    op, kind = name.split("_")
    start = 0
    for view, width in VIEWS.items():
        if (op == "drop" and view == kind) or (op == "only" and view != kind):
            q[..., start : start + width] = 0.0
        start += width
    assert op in ["drop", "only"] and kind in VIEWS
    return q


def predictions(model, z, counts):
    return {
        k: encode(v.numpy().astype("u1"))
        for k, v in zip(PARTS, model.predict(z).argmax(1).split(counts), strict=True)
    }


def save(path, text):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(text, allow_nan=False, separators=(",", ":")) + "\n")
    tmp.replace(path)


@torch.no_grad()
def run(s, out):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    out.mkdir(exist_ok=True)
    (x, y), (vx, vy), rows = load(s)
    ab = center()
    test = torch.cat([q[0] for q in rows])
    counts = [len(q[0]) for q in rows]
    files = [
        "AV_COHORT_PLAN.md",
        "av_group.py",
        "../av.py",
        "../extension.py",
        "../trajectory.py",
        "../trajectory.json",
        "../av_results.json",
        "../extended.json",
        "contact_speech.py",
        "cold_contact.py",
        "stochastic_clock.py",
        "abandonment.py",
        "../quotes.py",
    ]
    spec = dict(
        source={k: sha256(Path(k).read_bytes()).hexdigest() for k in files},
        torch=str(torch.__version__),
        ab=ab,
        training=digest(x),
        validation=digest(vx),
        observed=digest(test),
        parts={
            k: dict(
                labels=encode(q[1].astype("u1")),
                actor=encode(q[2].astype("<i2")),
                den=q[3],
            )
            for k, q in zip(PARTS, rows)
        },
    )
    reference = read("../trajectory.json")["rows"]["raw"]
    for i, key in enumerate(ENCODERS):
        path = out / f"av_cohort_{key}.json"
        if path.exists():
            assert read(path)["spec"] == spec
            continue
        timings = {}
        with timer(timings, "training"):
            tx = transform(key, x, ab)
            tv = transform(key, vx, ab)
        with timer(timings, "test"):
            te = transform(key, test, ab)
        results = {}
        for within in [False, True][:: (-1) ** i]:
            label = key + ("_group" if within else "_plain")
            clock = {}
            with timer(clock, "fit"):
                model = Fixed(tx)
                fit = model.fit(tx, y, tv, vy, within)
            with timer(clock, "predict"):
                full = predictions(model, te, counts)
            if label == "raw_plain":
                from soft_record import decode

                assert fit["selected"] == reference["penalty"] and fit["history"] == [
                    [p, n] for p, n in zip(PENALTIES, reference["validation"].values())
                ]
                for k in PARTS:
                    assert (
                        "".join(map(str, decode(full[k])))
                        == reference[k]["predictions"]
                    )
            altered = {}
            if label in MASKED:
                with timer(clock, "masks"):
                    for op in ("drop", "only"):
                        for view in VIEWS:
                            name = op + "_" + view
                            altered[name] = predictions(
                                model, transform(key, mask(test, name), ab), counts
                            )
            item = dict(fit=fit, clock=clock, full=full, masks=altered)
            if label == "warm_group":
                with timer(clock, "physical"):
                    z = transform(key, test, ab, True)
                    physical = predictions(model, z, counts)
                drift = float((z - te).abs().max())
                assert physical == full and drift < 1.0e-8
                item["physical"] = dict(drift=drift, match=True, positions=test.numel())
            results[label] = item
        save(path, dict(spec=spec, clock=timings, results=results))
        print(
            key,
            [(m, q["fit"]["valid"], q["fit"]["selected"]) for m, q in results.items()],
            flush=True,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))

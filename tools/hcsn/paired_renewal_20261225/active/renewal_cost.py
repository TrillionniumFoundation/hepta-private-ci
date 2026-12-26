"""Paired cost isolation, saved-tensor accounting and independent edge cases."""

import json, sys, torch
from time import process_time_ns, perf_counter_ns
from statistics import median
from vocab_model import digest
from renewal_native import Walk, build, native_feature
from renewal_speech import sources, axes, motion, feature
from renewal_tensor import reference
from shd_reversible import inputs
from hit_label import table, lookup
from torch.nn import functional as F

KEYS = ("auto", "save", "redo")


def one(p, key):
    return reference(p) if key == "auto" else Walk.apply(p, key == "save")


def check():
    bad = []
    for arg in (
        torch.ones(3, 4, 2, 2),
        torch.ones(3, 4, 2, dtype=torch.double),
        torch.zeros(3, 129, 1, 2, dtype=torch.double),
        torch.zeros(3, 4, 2, 2, dtype=torch.double),
        torch.full((3, 4, 2, 2), float("nan"), dtype=torch.double),
        torch.empty(0, 4, 2, 2, dtype=torch.double),
    ):
        try:
            one(arg, "save")
        except (ValueError, TypeError) as e:
            bad.append(str(e))
        else:
            raise ArithmeticError("accepted bad input")
    gen = torch.Generator().manual_seed(178)
    records = []
    for steps in (1, 16, 128):
        t = torch.rand((8, steps, 12, 2), generator=gen, dtype=torch.double)
        t[..., 0] = (2 * t[..., 0] - 1) * 1.1
        t[..., 1] = 0.35 + 0.45 * t[..., 1]
        t[:4] = t.new_tensor([[-1.1, 0.35], [1.1, 0.35], [-1.1, 0.8], [1.1, 0.8]])[
            :, None, None, :
        ]
        t[4, 1::2] = t[0, 1::2]
        t[4, ::2] = t[1, ::2]
        t.requires_grad_(True)
        g = torch.randn(t.shape, dtype=t.dtype, generator=gen)
        for key in KEYS:
            z = one(t, key)
            a = torch.autograd.grad(z, t, g)[0]
            if key == "auto":
                ref = z.detach(), a
            else:
                dx = float((z.detach() - ref[0]).abs().max())
                dg = float((a - ref[1]).abs().max())
                records.append(dict(length=steps, key=key, value=dx, bp=dg))
                assert dx < 1e-7 and dg < 1e-7
    return bad, records


def saved(f):
    records = []

    def track(x):
        s = x.untyped_storage()
        records.append((s.data_ptr(), s.nbytes(), x.numel() * x.element_size()))
        return x

    with torch.autograd.graph.saved_tensors_hooks(track, lambda x: x):
        f()
    return dict(
        count=len(records),
        logical=sum(i[2] for i in records),
        unique=sum(dict((k, b) for k, b, _ in records).values()),
    )


def run(path):
    torch.set_num_threads(1)
    build()
    bad, long = check()
    x, y = inputs(path)[0]
    p = axes(x, y, "pca")
    co = lookup().double()
    x, y = x[:96], y[:96]
    z = x @ p
    theta = motion(table(z * 0.75, co))
    gen = torch.Generator().manual_seed(393)
    v = torch.randn(theta.shape, dtype=theta.dtype, generator=gen)
    w = torch.randn((384, 20), dtype=z.dtype, generator=gen) * 0.01
    with torch.no_grad():
        a = feature(z, "renew", co).flatten(1)
        mean, sd = a.mean(0), a.std(0, correction=0).clamp_min(1e-5)
    rows = []
    for stage, grad in (
        ("projection", False),
        ("contract", False),
        ("contract", True),
        ("internal", False),
        ("internal", True),
        ("features", False),
        ("features", True),
        ("update", True),
    ):
        modes = KEYS if stage not in ("projection", "contract") else KEYS[:1]

        def sample(k):
            if stage == "update":
                P = p.detach().clone().requires_grad_()
                W = w.detach().clone().requires_grad_()
                b = torch.zeros(24, dtype=p.dtype, requires_grad=True)
                h = torch.zeros(20, dtype=p.dtype, requires_grad=True)
                params = [P, W, b, h]
                opt = torch.optim.AdamW(params, lr=0.002, weight_decay=0.01)
                u = x @ P + b
            elif stage == "projection":
                return [x @ p]
            elif stage == "internal":
                u = theta.detach().requires_grad_(grad)
            else:
                u = z.detach().requires_grad_(grad)
            if stage == "contract":
                value = motion(table(u * 0.75, co))
            elif stage == "internal":
                value = one(u, k)
            else:
                value = (
                    feature(u, "renew", co)
                    if k == "auto"
                    else native_feature(u, co, k == "save")
                )
            if stage == "update":
                scores = (value.flatten(1) - mean) / sd @ W + h
                loss = F.cross_entropy(scores, y)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
                opt.step()
                return [loss.detach(), scores.detach(), *[r.detach() for r in params]]
            return [value.detach()] + (
                [torch.autograd.grad(value, u, v.reshape_as(value))[0]] if grad else []
            )

        record = {}
        for key in modes:
            vec = sample(key)
            if key == "auto":
                base = vec
            delta = [float((a - b).abs().max()) for a, b in zip(base, vec, strict=True)]
            assert max(delta) < 1e-7
            record[key] = dict(
                error=delta,
                storage=saved(lambda: sample(key)) if grad else None,
                cpu=[],
                wall=[],
            )
        for i in range(9):
            for key in modes[i % len(modes) :] + modes[: i % len(modes)]:
                t = perf_counter_ns()
                c = process_time_ns()
                sample(key)
                elapsed = process_time_ns() - c
                duration = perf_counter_ns() - t
                record[key]["cpu"].append(elapsed)
                record[key]["wall"].append(duration)
        for key in modes:
            item = record[key]
            item["median_ns"] = median(item["cpu"])
            item["relative"] = record["auto"]["median_ns"] / item["median_ns"]
        rows.append(dict(stage=stage, grad=grad, methods=record))
        print(
            stage,
            grad,
            [round(r["relative"], 2) for r in record.values()],
            file=sys.stderr,
            flush=True,
        )
    return dict(
        torch=str(torch.__version__),
        source=sources(
            "renewal_cost.py",
            "renewal_tensor.py",
            "renewal_native.py",
            "renewal_system.c",
            "RENEWAL_FAST_PLAN.md",
        ),
        x=digest(x),
        reject=bad,
        boundary=long,
        records=rows,
    )


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), allow_nan=False, separators=(",", ":")))

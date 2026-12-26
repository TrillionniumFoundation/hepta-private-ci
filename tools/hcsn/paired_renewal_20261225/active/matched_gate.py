"""Use the registered relation's logit against its strongest rival for every control."""

from pathlib import Path
import sys, json
import torch
import numpy as np
from abandonment import inputs, contract, put_level
from quotes import Q0, GAMMA
from abandonment import HI
from relation_data import Corpus, sha
from relation_tokens import prepare
from relation_results import read, check
from learned_routes import read_logits, SEEDS
from soft_record import read_all
from universal_output import OutputGeometry, smooth_gate
from projection_cache import restore
from vocab_model import Backbone, digest, timer

ARMS = ["binary", "option", "sigmoid2", "cubic", "algebraic", "matched"]


def limit():
    def drive(s):
        z = torch.tensor(-s, dtype=torch.float64)
        q = torch.full_like(z, Q0)
        e, p, _, b = contract(inputs(z, q), q, clip=True)
        return float(p / put_level(b)[0] - e / b)

    lo, hi = 0.0, GAMMA * HI
    assert drive(lo) > 0 > drive(hi)
    for _ in range(53):
        mid = (lo + hi) / 2
        if drive(mid) > 0:
            lo = mid
        else:
            hi = mid
    a = (lo + hi) / 2
    assert 0 < a < 3 and abs(drive(a)) < 1e-12
    return a


def curve(s, key, a):
    if key == "binary":
        return (s > 0).double()
    if key == "option":
        pos, neg = (smooth_gate(t, True).clamp(0, 1) for t in (s, -s))
        return pos / (pos + neg)
    if key == "sigmoid2":
        return (2 * s).sigmoid()
    if key == "cubic":
        t = ((s + 1.5) / 3).clamp(0, 1)
        return t.square() * (3 - 2 * t)
    if key == "algebraic":
        return (1 + s / torch.hypot(s, torch.ones_like(s))) / 2
    if key == "matched":
        u = (s.abs() / a).clamp_max(1)
        f = u * (a + u * ((3 - 2 * a) + (a - 2) * u))
        return torch.where(u >= 1, (s > 0).double(), 0.5 + s.sign() * 0.5 * f)
    raise KeyError(key)


def point_checks():
    a = limit()
    axis = torch.linspace(-4, 4, 2001, dtype=torch.float64)
    s = torch.cat([axis, torch.tensor([-1e-6, 1e-6], dtype=torch.float64)])
    checkup = {}
    for key in ARMS[1:]:
        y = curve(s, key, a)
        slope = float((y[-1] - y[-2]) / 2e-6)
        assert abs(slope - 0.5) < 1e-5 and abs(y[1000] - 0.5) < 1e-10
        assert (y[:2001].diff() >= -1e-11).all()
        assert (y[:2001] + y[:2001].flip(0) - 1).abs().max() < 1e-10
        checkup[key] = dict(
            slope=slope, sup_distance=float((y - curve(s, "option", a)).abs().max())
        )
    return dict(limit=a, checks=checkup)


def scores(c, header):
    names, raw = [], []
    learned = read("learned_routes.json")
    for mode in ["full", "half"]:
        item, ix, _ = prepare(c, mode)
        check(learned[mode]["files"])
        for seed in SEEDS:
            for a in read(f"learn_{mode}_{seed}.json")["records"]:
                names.append(f"{mode}_{seed}_" + a["model"])
                raw.append(
                    read_logits(a, len(item["queries"]))[ix].reshape(192, 16, 34)
                )
    assert names == header["models"]
    x = torch.tensor(np.stack(raw), dtype=torch.float64)
    t = torch.as_tensor(c.relation)[None, :, None, None].expand(42, 192, 16, 1)
    val = x.gather(-1, t).squeeze(-1)
    x.scatter_(-1, t, -torch.inf)
    return (val - x.amax(-1)).transpose(0, 1).contiguous()


def rates(c, d, h, clock):
    info = point_checks()
    s = scores(c, h)
    t = torch.as_tensor(c.template)[:, None, :]
    e = torch.as_tensor(c.entity)[:, None, :]
    arms = []
    for key in ARMS:
        with timer(clock, key):
            g = curve(s.reshape(-1), key, info["limit"]).reshape_as(s)
            assert (g >= -1e-12).all() and (g <= 1 + 1e-12).all()
            v = torch.where(t, 1.0, e * g.clamp(0.0, 1.0))
        arms.append(v)
    r = torch.stack(arms, 2)
    assert torch.equal(r[:, :, 0], torch.from_numpy(d["rate"][:, :, 0].copy()))
    err = (r[:, :, 1] - torch.from_numpy(d["rate"][:, :, 3].copy())).abs().max()
    assert err < 1e-11
    assert (r[:, :, 1:] > 0.5).eq(r[:, :, :1].bool()).all()
    info.update(gap=digest(s), option_error=float(err))
    return r, info


def run_row(m, bank, x, v, y, r):
    base = m.head(m.norm(x)).double()
    logp = torch.log_softmax(base, 1)
    p = logp.exp()
    flat = r.reshape(-1, 16).numpy()
    positions, values, pointers = [], [], []
    for j in range(16):
        val, rev = np.unique(flat[:, j], return_inverse=True)
        pointers.append(rev + len(values))
        positions.extend([j] * len(val))
        values.extend(val.tolist())
    ix = torch.tensor(positions)
    a = torch.tensor(values, dtype=torch.float64)
    ptr = torch.tensor(np.stack(pointers, axis=1))
    slots = []
    for q, t in zip(ix.split(64), a.split(64), strict=True):
        z = bank.update(x[q], v, t)
        log = m.head(m.norm(z))
        top, who = log.topk(2, dim=1)
        gap = log[:, y] - torch.where(who[:, 0] == y, top[:, 1], top[:, 0])
        kl = (p[q] * (logp[q] - torch.log_softmax(log.double(), 1))).sum(1)
        slots.append(torch.stack((log.argmax(1).double(), gap.double(), kl), 1))
    data = torch.cat(slots)[ptr].reshape(*r.shape, 3)
    assert torch.isfinite(data).all() and (data[..., 2] >= -1e-9).all()
    return dict(
        top=data[..., 0].numpy().astype("<u2"),
        gap=data[..., 1].numpy().astype("<f4"),
        kl=data[..., 2].numpy().astype("<f4"),
        n=len(values),
    )


@torch.no_grad()
def run(small, path, cache, out):
    torch.set_num_threads(1)
    out.mkdir(exist_ok=True)
    clock = {}
    with timer(clock, "setup"):
        d, h, _ = read_all(Path("."))
        c = Corpus(small, path)
        m = Backbone(small)
        bank = OutputGeometry(m)
        hdr = read(cache / "header.json")
        check(hdr["sources"])
        assert digest(bank.weight) == hdr["model"]
    rc = {}
    with timer(clock, "rates"):
        r, info = rates(c, d, h, rc)
    sources = [
        "projection_cache.py",
        "matched_gate.py",
        "gate_index.json",
        "PROJECTION_PLAN.md",
        "relation_data.py",
        "soft_record.py",
        "learned_routes.py",
        "relation_tokens.py",
        "abandonment.py",
        "universal_output.py",
        "../quotes.py",
    ]
    fixed = dict(
        sources={k: sha(k) for k in sources},
        model=hdr["model"],
        models=h["models"],
        arms=ARMS,
        rate=digest(r),
        curve=info,
        torch=str(torch.__version__),
    )
    p = out / "header.json"
    if p.exists():
        assert read(p)["fixed"] == fixed
    else:
        p.write_text(
            json.dumps(
                dict(fixed=fixed, init=clock, gate_cost=rc, cache=hdr["clock"]),
                allow_nan=False,
            )
        )
    print(info, rc, flush=True)
    for i, rec in enumerate(c.records):
        dest = out / f"row_{i:03d}.npz"
        if not dest.exists():
            times = {}
            with timer(times, "load"):
                x, v = restore(cache, c, i)
                assert torch.equal(
                    m.head(m.norm(x)).argmax(1), torch.as_tensor(c.base[i])
                )
            with timer(times, "replay"):
                row = run_row(m, bank, x, v, rec[2], r[i])
            for k in ["top", "gap", "kl"]:
                ref = d[k][i, 0][:, [0, 3]]
                z = row[k][:, :2]
                if k == "top":
                    assert np.array_equal(z, ref)
                else:
                    assert np.allclose(z, ref, atol=2e-4, rtol=1e-5)
            tmp = dest.with_suffix(".tmp.npz")
            np.savez_compressed(
                tmp, **row, times=json.dumps(times), id=rec[0], rate=digest(r[i])
            )
            tmp.replace(dest)
            if i % 12 == 0 or i == 191:
                print(i, row["n"], times["replay"], flush=True)
        else:
            with np.load(dest, allow_pickle=False) as a:
                assert int(a["id"]) == rec[0] and str(a["rate"]) == digest(r[i])


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))

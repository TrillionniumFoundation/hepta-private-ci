"""Train from desired delayed bits. The optimizer never receives the hidden correspondence."""

from hashlib import sha256
from time import process_time as cpu
import argparse
import numpy as np
import torch
import torch.nn.functional as F

import roll_fisher as field
import roll_switch as sw
from roll_decision import save, sharpen
from roll_phase import run

SEEDS = (11, 37, 83, 127, 211)
DIRECT = ("one", "corrected", "two", "two_corrected", "three", "repeat", "flips", "unpaired")
BP = ("local", "end0", "end8", "end64")
DELAYED = ("corrected", "three", "repeat", "local", "end64")


def material():
    from retrieval import inputs
    from roll_address import identities

    x, g, u, ref = inputs()
    assert ref == sw.read("roll_field")["source"]
    # Shuffle each side of training as well. Use the same external permutations as roll_switch.
    train_rng = np.random.default_rng(92488)
    idx = [
        np.vstack([train_rng.normal(size=(168, 6)).argsort(1), p.numpy()]) for p in identities(175)
    ]
    a = [q.numpy()[np.arange(len(q))[:, None], j].astype(float) for q, j in zip(x, idx)]
    match = idx[0][:, :, None] == idx[1][:, None, :]
    split, _, truth = sw.seed_data()
    assert np.array_equal(match[168:], truth[0]) and np.array_equal(split, g[168:].numpy())
    return a, match, g.numpy(), u.numpy()


def codes(truth, seed):
    rng = np.random.default_rng(seed)
    # Independent random code assignments, in the source order, never in the hidden target order.
    labels = rng.normal(size=(len(truth), 5, 6)).argsort(-1) + 1
    x = ((labels[..., None] >> np.array([2, 1, 0])) & 1) * 2.0 - 1
    y = truth[:, None] @ x
    assert (abs(y) == 1).all()
    bits = x[:, :, :, 0]
    goal = y[:, :, :, 0]
    a = bits[:, 0]
    b = goal[:, 0]
    noisy = goal * np.where(rng.random(goal.shape) < 0.1, -1.0, 1.0)
    unpaired = np.take_along_axis(b, rng.random(b.shape).argsort(-1), axis=-1)
    # Only this generator and the evaluator know truth.
    return x[:, 0], y[:, 0], bits, goal, noisy, unpaired


def memberships(x, y):
    return (y[:, :, None, :] == x[:, None, :, :]).all(-1)


def bucket(x, y, correct):
    a = memberships(x, y)
    size = a.sum(-1, keepdims=True)
    if (size == 0).any():
        raise ValueError("empty bucket")
    w = a / size
    if correct:
        if (size == 1).all():
            return w
        h = 1 + (
            (
                np.sort((x > 0) @ (1 << np.arange(x.shape[-1])), axis=1)[:, 1:]
                - np.sort((x > 0) @ (1 << np.arange(x.shape[-1])), axis=1)[:, :-1]
            )
            > 0
        ).sum(1)
        if (h < 2).any():
            raise ValueError("identical labels")
        w = (w - 1 / 6) * (5 / (h - 1))[:, None, None] + 1 / 6
    return w


def sketches(obs):
    x, y, s, t, noisy, negative = obs

    def repeat(u, attenuation):
        return (u.transpose(0, 2, 1) @ s) / (6 * attenuation) + 1 / 6

    return dict(
        one=bucket(x[:, :, :1], y[:, :, :1], False),
        corrected=bucket(x[:, :, :1], y[:, :, :1], True),
        two=bucket(x[:, :, :2], y[:, :, :2], False),
        two_corrected=bucket(x[:, :, :2], y[:, :, :2], True),
        three=bucket(x, y, True),
        repeat=repeat(t, 1),
        flips=repeat(noisy, 0.8),
        unpaired=bucket(x[:, :, :1], negative[:, :, None], True),
    )


def bit_loss(s, good):
    # Per-row marginal event. Different rows may share the same compatible columns.
    b = s.reshape(-1, 36) @ sw.orders().T
    z = good.reshape(-1, 6, 6).astype(float)
    allow = np.einsum("bij,pij->bip", z, sw.orders().reshape(720, 6, 6), optimize=True) > 0
    u = np.logaddexp.reduce(b, axis=-1)
    v = np.logaddexp.reduce(np.where(allow, b[:, None, :], -np.inf), axis=-1)
    return float((u[:, None] - v).mean())


def validate(s, mask):
    return [bit_loss(s * t, mask) for t in field.MULT]


def common(a):
    start = cpu()
    u, scale = field.prepare(*[x[:192] for x in a])
    z = field.design(*u)
    made = cpu() - start
    assert z.shape == (192, 6, 6, 1152)
    return z[:168], z[168:], scale, made


def simultaneous(z, v, train, val):
    # One shared factorization per ridge, with independent RHS. Time both the shared and individual work.
    start = cpu()
    h, _ = field.stats(z)
    cost = cpu() - start
    start = cpu()
    t = sketches(train)
    c = z.reshape(-1, z.shape[-1]).T @ np.stack([t[k].ravel() for k in DIRECT], axis=1) / len(z)
    elapsed = cpu() - start
    rhs = {name: [] for name in DIRECT}
    times = []
    for r in field.RIDGE:
        start = cpu()
        w, res = field.quadratic(h, c, float(h.trace() / len(h) * r))
        times.append(cpu() - start)
        m = h @ w + w * (h.trace() / len(h) * r)
        assert res < 1e-8
        residual = np.linalg.norm(m - c, axis=0) / np.maximum(1e-20, np.linalg.norm(c, axis=0))
        for j, k in enumerate(DIRECT):
            rhs[k].append((w[:, j], float(residual[j])))
    output = {}
    for name in DIRECT:
        n = {"two": 2, "two_corrected": 2, "three": 3}.get(name, 1)
        valid = memberships(val[0][:, :, :n], val[1][:, :, :n])
        start = cpu()
        losses = [validate(field.mm(v, w), valid) for w, _ in rhs[name]]
        duration = cpu() - start
        i, j = map(int, np.unravel_index(np.argmin(losses), np.shape(losses)))
        w = rhs[name][i][0] * field.MULT[j]
        output[name] = (
            w,
            dict(
                loss=losses,
                selection=[i, j],
                seconds=duration,
                labels=n,
                residual=[e for _, e in rhs[name]],
                draws=5 if name in ("repeat", "flips") else 1,
            ),
        )
    return output, dict(hessian=cost, rhs=elapsed, solves=times)


def train_bp(z, v, train, val, name, seed):
    mask = memberships(val[0][:, :, :1], val[1][:, :, :1])
    b, target = [torch.tensor(a[:, :, 0]) for a in train[:2]]
    data = torch.from_numpy(z.reshape(168, 36, -1))
    p = torch.tensor(sw.orders())
    rng = torch.Generator().manual_seed(seed + 193)
    w = torch.nn.Parameter(torch.zeros(z.shape[-1], dtype=torch.double))
    opt = torch.optim.AdamW([w], lr=0.01, weight_decay=0.01)
    noise = torch.rand(168, 68, 6, dtype=torch.double, generator=rng) * 0.4 - 0.2
    extended = ("atoms", "atoms_soft", "local_soft", "end64_ce")
    if name not in BP + extended:
        raise ValueError("training variant")
    delay = 64 if name in extended else (None if name == "local" else int(name[3:]))
    losses = []
    gradients = []
    best = None
    start = cpu()
    elapsed = 0.0
    for epoch in range(12):
        for ids in torch.randperm(len(data), generator=rng).split(28):
            opt.zero_grad(set_to_none=True)
            score = data[ids] @ w
            prob = ((score @ p.T).softmax(1) @ p).view(-1, 6, 6)
            a = (prob @ b[ids].unsqueeze(-1)).squeeze(-1)
            y = target[ids]
            if name in ("atoms", "atoms_soft"):
                from roll_mass import read, rollout

                pop = rollout(prob, b[ids].unsqueeze(-1), noise[ids].unsqueeze(-1))
                out = 2 * read(pop).squeeze(-1) - 1
                if name == "atoms":
                    loss = -((1 + y * out) * 0.5).clamp_min(1e-15).log().mean()
                else:
                    loss = F.softplus(-4 * y * out).mean()
            elif name == "local_soft":
                loss = F.softplus(-4 * y * a).mean()
            elif delay is None:
                # -log probability of the ideal requested bit.
                loss = -((1 + y * a) * 0.5).clamp_min(1e-15).log().mean()
            else:
                cur = F.pad(
                    (7 * torch.tanh(10 * a))[:, None, :].expand(-1, 4, -1), (0, 0, 0, delay)
                )
                out = run(cur + noise[ids, : 4 + delay], gain=9.0)[0][:, -1]
                if name == "end64_ce":
                    loss = -((1 + y * out) * 0.5).clamp_min(1e-15).log().mean()
                else:
                    loss = F.softplus(-4 * y * out).mean()
            loss.backward()
            norm = torch.nn.utils.clip_grad_norm_([w], 1.0, error_if_nonfinite=True)
            gradients.append([float(loss.detach()), float(norm)])
            opt.step()
        now = cpu()
        elapsed += now - start
        theta = w.detach().numpy()
        row = validate(field.mm(v, theta), mask)
        j = int(np.argmin(row))
        if best is None or row[j] < best[0]:
            best = (row[j], epoch, j, theta.copy() * field.MULT[j])
        losses.append(row)
        start = now
    _, i, j, w = best
    return w, dict(
        loss=losses,
        selection=[i, j],
        seconds=cpu() - start + elapsed,
        grad=gradients,
        labels=1,
        draws=1,
    )


def evaluate(a, truth, g, obs, weights, seed, scales):
    # All model selection is complete before use of the external truth here.
    assert (g[:168] == 0).all() and (g[168:192] == 1).all() and (g[192:] > 1).all()
    external = [u[192:] for u in a]
    match = truth[192:]
    rows = {}
    predictors = []
    for name in (*DIRECT, *BP):
        w, info = weights[name]
        m = w.reshape(36, 32) / np.outer(*scales)
        s = field.reapply(external, m)
        if name == "three":
            prev = sw.read("roll_field")
            assert obs["train_three_matches"] and prev["name"] == "raw"
            ref = np.array(prev["matrix"])
            e = float(abs(ref - m).max())
            discrepancy = float(abs(s - field.reapply(external, ref)).max())
            assert max(e, discrepancy) < 1e-8
            info.update(identical_weights=e, identical_scores=discrepancy)
        if name in DELAYED and seed == SEEDS[0]:
            p = sw.router(s, 1, "set")
            predictors.append(sharpen(np.stack([p, p.swapaxes(-1, -2)]), 64))
        rows[name] = dict(**info, **field.totals(s, match), matrix=sha256(m.tobytes()).hexdigest())
        print(
            seed,
            name,
            info["selection"],
            round(np.mean(rows[name]["wins"]) * 100 / 6, 5),
            flush=True,
        )
    if seed == SEEDS[0]:
        choices = [k for k in (*DIRECT, *BP) if k in DELAYED]
        t = np.stack([match, match.swapaxes(-1, -2)])
        results = sw.compact(sw.run(np.stack(predictors), t, (512, 4096)))
        save("bits_delay", dict(zip(choices, results)))
    return rows


def study(i):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    a, target, g, u = material()
    train_n = 168
    seed = SEEDS[i]
    train = codes(target[:train_n], seed)
    val = codes(target[train_n:192], seed + 5000)
    z, v, scales, elapsed = common(a)
    weights, stats = simultaneous(z, v, train, val)
    stats["design"] = elapsed
    for name in BP:
        weights[name] = train_bp(z, v, train, val, name, seed)
    checks = dict(
        train_three_matches=bool(
            np.array_equal(bucket(train[0], train[1], True), target[:train_n].astype(float))
        )
    )
    assert checks["train_three_matches"]
    out = evaluate(a, target, g, checks, weights, seed, scales)
    assert u[192:].tolist() == [
        r for k, r in zip(sw.read("roll_keys_5")["group"], sw.read("roll_keys_5")["actor"]) if k > 1
    ]
    save(
        f"bits_{i}",
        dict(seed=seed, rows=out, timing=stats, flipped=int((train[3] != train[4]).sum())),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("index", type=int, choices=range(5))
    study(p.parse_args().index)

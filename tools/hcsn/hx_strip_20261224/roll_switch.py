"""Cross-modal content addressing. Values are random and never enter the address encoder."""

import argparse
from functools import lru_cache
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path

import numpy as np
from scipy.special import logsumexp, softmax
from roll_phase import array_step, constants

TEMPS = (1, 3, 10, 30, 100, 300, 1000)
ROUTES = ("row", "set")
DIRECTIONS = ("V_to_A", "A_to_V")


def read(name):
    return json.loads(Path(name + ".json").read_text())


def seed_data():
    from roll_address import identities

    k = read("roll_keys_5")
    g = np.asarray(k["group"])
    u = np.asarray(k["actor"])
    a, v = (p.numpy() for p in identities(len(g)))
    hit = a[:, :, None] == v[:, None, :]
    return g, u, np.stack([hit, hit.transpose(0, 2, 1)])


def scores(i, name):
    a = np.load(f"roll_cache/address_{i}_{name}.npy", allow_pickle=False)
    meta = read(f"roll_keys_{i}")["models"][name]
    assert a.shape == (175, 6, 6) and sha256(a.tobytes()).hexdigest() == meta["sha"]
    return np.stack([a, a.transpose(0, 2, 1)]).astype(float)


@lru_cache(None)
def orders():
    return np.eye(6)[np.array(list(permutations(range(6))))].reshape(-1, 36)


def router(x, beta, kind):
    if kind == "row":
        return softmax(x * beta, axis=-1)
    if kind != "set":
        raise ValueError(kind)
    p = orders()
    weights = softmax(beta * (x.reshape(-1, 36) @ p.T), axis=1)
    return (weights @ p).reshape(x.shape)


def loss(x, t, beta, kind):
    if kind == "row":
        z = beta * x
        return float((logsumexp(z, axis=-1) - (z * t).sum(-1)).mean())
    p = orders()
    z = beta * (x.reshape(-1, 36) @ p.T)
    # Marginal log probabilities, including candidates that underflow in ordinary probability space.
    choice = t.reshape(-1, 6, 6).argmax(-1)
    total = logsumexp(z, axis=-1)
    selected = np.stack(
        [
            logsumexp(np.where(p[:, 6 * i + choice[:, i]].T > 0, z, -np.inf), axis=-1)
            for i in range(6)
        ],
        -1,
    )
    return float((total[:, None] - selected).mean())


def validate(index):
    g, _, truth = seed_data()
    results = {}
    for method in read(f"roll_keys_{index}")["models"]:
        x = scores(index, method)[:, g == 1]
        rows = {}
        for route in ROUTES:
            losses = [loss(x, truth[:, g == 1], c, route) for c in TEMPS]
            beta = TEMPS[np.argmin(losses)]
            p = router(x, beta, route)
            expected = -np.log(p[truth[:, g == 1]]).mean()
            assert abs(expected - min(losses)) < 1e-8
            # Separate arbitrary new relabelings of rows and columns.
            l = [2, 5, 3, 1, 0, 4]
            r = [1, 2, 5, 0, 3, 4]
            new = router(x[:, :, l][:, :, :, r], beta, route)
            assert np.allclose(p[:, :, l][:, :, :, r], new, atol=1e-11, rtol=1e-12)
            rows[route] = dict(beta=beta, loss=losses)
        results[method] = rows
    return results


def selected():
    result = [validate(i) for i in range(6)]
    # Choose one actual instance by lowest validation NLL, without seeing test scores.
    win = min(
        (min(r["loss"]), i, a, k)
        for i, z in enumerate(result)
        for a, y in z.items()
        for k, r in y.items()
    )
    return dict(winner=list(win), options=result)


def batches(index, method):
    g, u, t = seed_data()
    mask = g > 1
    val = read("roll_select")["options"][index][method]
    s = scores(index, method)[:, mask]
    return np.stack([router(s, val[r]["beta"], r) for r in ROUTES]), g[mask], u[mask], t[:, mask]


def payload(n):
    idx = np.random.default_rng(82773).random((2, n, 256)).argsort(-1)[..., :12]
    assert np.all(np.diff(np.sort(idx, axis=-1), axis=-1) > 0)
    bits = np.unpackbits(idx.astype(np.uint8)[..., None], axis=-1).astype(float) * 2 - 1
    return np.split(bits, 2, axis=-2)


def matches(y, target):
    return (y > 0) == (target > 0)


def run(gates, t, delays, *, details=False):
    assert gates.ndim == 5 and gates.shape[1:] == t.shape
    assert np.allclose(gates.sum(-1), 1, atol=2e-11, rtol=0)
    old, new = payload(t.shape[1])
    target = t @ new
    former = t @ old
    first, second = [7 * np.tanh(10 * (gates @ bits)) for bits in (old, new)]
    margin = ((gates @ new) * target).min(-1)
    assert (margin >= -1 - 1e-11).all() and (margin <= 1 + 1e-11).all()
    confident = (gates * t).sum(-1) >= 0.65
    assert ((second * target)[confident] > 6.95).all()
    rng = np.random.default_rng(3648)
    blank = np.zeros_like(first)
    q = constants()[-1]
    h = l = (blank, blank + q, blank + q, blank)
    plain = blank
    reports = {}

    def step(d, write=False):
        nonlocal h, l, plain, gate
        input = d + rng.uniform(-0.2, 0.2, d.shape[1:])
        out, h = array_step(input, h, gain=9.0)
        weak, l = array_step(input, l, gain=0.15)
        plain = np.tanh(input + 2 * plain)
        if write:
            gate = np.tanh(input)
        return dict(strong=out, weak=weak, tanh=plain, gate=gate)

    gate = blank
    for _ in range(4):
        original = step(first, True)
    for _ in range(4):
        rewrite = step(second, True)
    for k in range(1, max(delays) + 1):
        now = step(blank)
        if k in delays:
            reports[k] = now
    top = gates.argmax(-1) == t.argmax(-1)
    result = dict(
        assignment=top,
        covered=confident,
        immediate=matches(second, target).all(-1),
        initial=matches(original["strong"], former).all(-1),
        rewrite=matches(rewrite["strong"], target).all(-1),
    )
    for k, values in reports.items():
        for name, obs in values.items():
            key = f"{name}_{k}"
            ok = matches(obs, target)
            result[key] = ok.all(-1)
            result[key + "_bits"] = ok.sum(-1)
            if name == "strong":
                assert ok[confident].all()
                result[key + "_stale"] = matches(obs, former).all(-1)
                result[key + "_changed"] = ~matches(obs, second).all(-1)
        result[f"strong_{k}_lost"] = result["immediate"] & ~result[f"strong_{k}"]
        result[f"strong_{k}_rescued"] = ~result["immediate"] & result[f"strong_{k}"]
    result["margin"] = margin
    result["confident_margin"] = np.where(confident, margin, 1.0)
    assert (result["confident_margin"] >= 0.3 - 1e-11).all()
    if details:
        return result, {k: val["strong"] for k, val in reports.items()}
    return result


def compact(results):
    # Group counts or smallest signed pre-squash bit margin in each group.
    return [
        {
            direction: {
                key: (val[i, j].min(-1) if key.endswith("margin") else val[i, j].sum(-1)).tolist()
                for key, val in results.items()
            }
            for j, direction in enumerate(DIRECTIONS)
        }
        for i in range(len(next(iter(results.values()))))
    ]


def evaluate(index):
    options = read("roll_select")["options"][index]
    out = {}
    for method in options:
        p, g, u, t = batches(index, method)
        r = compact(run(p, t, (64, 512)))
        out[method] = dict(zip(ROUTES, r))
        print(
            index,
            method,
            [(int((np.array(z[DIRECTIONS[0]]["strong_512"])).sum())) for z in r],
            flush=True,
        )
    return out


def longest():
    loss, i, name, route = read("roll_select")["winner"]
    p, g, u, t = batches(i, name)
    wrong = np.roll(t, 1, axis=-1)
    assert not (wrong & t).any()
    a = np.stack([p[ROUTES.index(route)], t, wrong])
    r = compact(run(a, t, (64, 512, 4096)))
    old = read(f"roll_switch_{i}")[name][route]
    assert all(r[0][d][k] == z for d, v in old.items() for k, z in v.items())
    return dict(zip(("selected", "oracle", "wrong"), r))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["select", "longest", *map(str, range(6))])
    m = p.parse_args().mode
    if m == "select":
        data = selected()
        print(data["winner"])
        path = "roll_select"
    elif m == "longest":
        data = longest()
        path = "roll_longest"
    else:
        data = evaluate(int(m))
        path = "roll_switch_" + m
    Path(path + ".json").write_text(json.dumps(data, allow_nan=False, separators=(",", ":")) + "\n")

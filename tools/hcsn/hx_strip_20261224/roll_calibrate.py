"""Source-only calibration of set assignment scores. Targets stay outside choose()."""

import numpy as np
from scipy.special import logsumexp
from hashlib import sha256
import torch
import roll_rav as rv
import roll_switch as sw
import roll_fisher as field
import roll_bits as rb
import roll_weak as wk
from roll_decision import save
from write_bipolar import features

MODELS = ("joint_8", "adam_compact", "tuned", "full")
SCALES = (2.0 ** (np.arange(-6, 11) / 2)).tolist()
MIX = (0.0, 1 / 32, 1 / 16, 1 / 8, 1 / 4, 1 / 2)
RULES = ("base", "scale", "norm", "cap", "unit2")


def radius(s):
    # Quotient by row and column offsets before taking the permutation standard deviation.
    q = s - s.mean(axis=1, keepdims=True)
    q -= q.mean(axis=2, keepdims=True)
    return np.sqrt((q * q).sum((1, 2), keepdims=True) / 5)


def transform(s, rule, k):
    if rule == "base":
        return s
    if rule == "scale":
        return k * s
    r = radius(s)
    ratio = np.divide(k, r, out=np.ones_like(r), where=r > 0)
    if rule in ("unit2", "norm"):
        return s * ratio
    if rule == "cap":
        return s * np.minimum(1.0, ratio)
    raise ValueError("rule")


def choose(validation, x, y):
    ok = wk.codes(x, y)
    result = {}
    for rule in RULES:
        vals = []
        scales = {"base": [1.0], "unit2": [2.0]}.get(rule, SCALES)
        for k in scales:
            z = transform(validation, rule, k).reshape(len(x), 36) @ sw.orders().T
            logp = (
                logsumexp(np.where(ok, z[..., None], -np.inf), axis=1)
                - logsumexp(z, axis=1)[:, None]
            )
            joint = [
                (
                    -float(np.mean(np.logaddexp(logp + np.log1p(-e), np.log(e / 2))))
                    if e
                    else -float(logp.mean())
                )
                for e in MIX
            ]
            vals.append(joint)
        # Tune temperature without mixing, then tune the floor at this fixed temperature.
        j = int(np.argmin(np.array(vals)[:, 0]))
        result[rule] = dict(
            k=scales[j], alpha=float(MIX[np.argmin(vals[j])]), val=vals[j], best=vals[j][0], index=j
        )
    return result


def assess(s, t, ids, alpha):
    p = sw.router(s, 1, "set")
    z = s.reshape(len(t), 36) @ sw.orders().T
    ix = t.argmax(-1)
    logp = (
        np.stack(
            [
                logsumexp(np.where(sw.orders()[:, 6 * i + ix[:, i]].T > 0, z, -np.inf), axis=1)
                for i in range(6)
            ],
            axis=-1,
        )
        - logsumexp(z, axis=1)[:, None]
    )
    assert np.allclose(np.exp(logp), p[t].reshape(-1, 6), atol=1e-10)
    target = np.concatenate([t, t.transpose(0, 2, 1)], axis=1)
    info = {}
    for tag, e in (("none", 0.0), ("mix", 1 / 8), ("valid", alpha)):
        a = p * (1 - e) + e / 6
        views = np.concatenate([a, a.transpose(0, 2, 1)], axis=1)
        ties = views >= views.max(2, keepdims=True) - 1e-12
        hit = (ties * target).sum(2) / ties.sum(2)
        conf = views.max(2)
        gap = conf - hit
        ece = (
            sum(abs(gap[np.minimum((conf * 10).astype(int), 9) == j].sum()) for j in range(10))
            / gap.size
        )
        loss = -np.logaddexp(logp + np.log1p(-e), np.log(e / 6)) if e else -logp
        people = np.array([loss[ids == u].mean() for u in np.unique(ids)])
        if e:
            assert (
                loss.max() <= np.log(6 / e) + 1e-10 and np.max(loss + logp) <= -np.log1p(-e) + 1e-10
            )
        info[tag] = dict(
            alpha=e,
            fair=float(hit.mean()),
            conf=float(conf.mean()),
            gap=float(gap.mean()),
            brier=float(np.mean(np.sum((views - target) ** 2, 2))),
            ece=float(ece),
            nll=float(loss.mean()),
            people=people.tolist(),
            worst=float(loss.max()),
        )
        assert abs(info["none"]["fair"] - hit.mean()) < 1e-10
    return info


def study():
    raw, t, g, u = rb.material()
    v, h, _ = rv.data()
    frozen = sw.read("roll_rav")
    out = [{} for _ in range(5)]
    for path in wk.PATHS:
        sources, external = [features(z) for z in (raw, v)] if path == "bipolar" else [raw, v]
        for i, seed in enumerate(rb.SEEDS):
            ref = sw.read(f"roll_fast_bits_{i}")["data"][path]["rows"]
            tuned = sw.read("roll_tune")[path][i]
            bits = wk.labels(t[168:192], seed + 5000)
            pack = {}
            for k, w in rv.bit_models(path, i):
                if k not in MODELS:
                    continue
                val = field.reapply([z[168:192] for z in sources], w)
                choices = choose(val, *bits)
                data = {}
                for name, scores, truth, ids in (
                    ("source", field.reapply([z[192:] for z in sources], w), t[192:], u[192:]),
                    ("external", field.reapply(external, w), h, np.repeat(np.arange(24), 8)),
                ):
                    rows = {}
                    for r, choice in choices.items():
                        s = transform(scores, r, choice["k"])
                        rows[r] = assess(s, truth, ids, choice["alpha"])
                    a = rows["base"]["none"]
                    if name == "external":
                        p = frozen["keys"][path][k][i]
                        assert sha256(scores.tobytes()).hexdigest() == p["digest"]
                        assert np.allclose(a["people"], np.mean(p["nll"], axis=1))
                        assert abs(a["fair"] - np.mean(p["fair"]) / 48) < 1e-10
                    else:
                        p = tuned if k == "tuned" else ref[k]
                        assert (
                            abs(a["nll"] - p["nll"]) < 1e-9
                            and abs(a["fair"] - np.mean(p["fair"]) / 6) < 1e-9
                        )
                    data[name] = dict(
                        rows=rows, spread=np.quantile(radius(scores), [0.05, 0.5, 0.95]).tolist()
                    )
                print(
                    path,
                    seed,
                    k,
                    [round(data["external"]["rows"][r]["none"]["nll"], 4) for r in RULES],
                    flush=True,
                )
                pack[k] = dict(choices=choices, **data)
            out[i][path] = pack
    for i, block in enumerate(out):
        save("calibrate_" + str(i), block)


if __name__ == "__main__":
    torch.set_num_threads(1)
    study()

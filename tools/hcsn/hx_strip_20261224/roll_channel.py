"""Paired time kernels at full input width. No learned front-end projections."""

from hashlib import sha256
from pathlib import Path
from time import process_time as cpu
import argparse
import numpy as np
import torch

import roll_audio as audio
from roll_cell import run, invert
from roll_native import native, binary
import roll_fisher as field
import roll_switch as sw
from roll_decision import decision, save

RATES = (1 / 16, 1 / 4, 1.0)
BASE = ("raw", "tangent", "ssm", "exact", "undo")
SWEEP = ("roll", "call", "put", "noqueue", "compensated", "bipolar", "tanh", "lif")
ARMS = [(name, 0.25) for name in BASE] + [(name, r) for name in SWEEP for r in RATES]
BUCKETS = 5
SHOW = ("raw", "roll", "bipolar")


def key(name, gain):
    return f"{name}_{int(16*gain)}"


def transform(raw, name, gain):
    if name not in BASE + SWEEP or not gain > 0 or not np.isfinite(gain):
        raise ValueError("invalid path")
    if name == "raw":
        return raw.copy()
    drive = torch.from_numpy(np.ascontiguousarray(raw)).flatten(0, 1) * gain
    if name in ("ssm", "tanh", "lif"):
        z = native(drive.float(), mode=name)[0].double()
    elif name in ("tangent", "undo"):
        z = audio.response(drive.shape[1]) @ drive
        if name == "undo":
            z = audio.causal(z)[0]
    else:
        mode = name if name in ("call", "put", "noqueue") else "roll"
        z = run(drive, mode=mode)[0]
        if name == "exact":
            recovered, _, drops = invert(z.numpy())
            assert not drops
            z = torch.from_numpy(recovered)
        if name == "bipolar":
            z = (z - run(-drive)[0]) / 2
        if name in ("compensated", "bipolar"):
            z = audio.causal(z)[0]
    return (z / gain).numpy().reshape(raw.shape)


def material():
    from retrieval import inputs
    from roll_address import identities

    x, g, _, k = inputs()
    assert k == sw.read("roll_field")["source"]
    group, actor, t = sw.seed_data()
    assert np.array_equal(g[168:].numpy(), group) and (g[:168] == 0).all()
    raw = []
    for a, idx in zip(x, identities(len(group))):
        held = a[168:][torch.arange(len(idx))[:, None], idx]
        raw.append(torch.cat([a[:168], held]).double().numpy())
    return raw, group, actor, t


def cache(label, kind, prefix="channel"):
    return Path(f"roll_cache/{prefix}_{label}_{kind}.npy")


def setup():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    binary()
    Path("roll_cache").mkdir(exist_ok=True)


def calc(part, arms=ARMS, mapping=transform, prefix="channel"):
    raw, g, _, t = material()
    table = {}
    for name, gain in arms[part::BUCKETS]:
        label = key(name, gain)
        tic = cpu()
        y = [mapping(v, name, gain) for v in raw]
        sec = cpu() - tic
        tic = cpu()
        v, _ = field.prepare(*y)
        # A training-constant channel has no learned coefficients. Explicitly mask it
        # so a previously unseen event cannot amplify rounding via the scale floor.
        for arr in v:
            inactive = np.all(arr[:168] == 0, axis=(0, 1, 2))
            arr[..., inactive] = 0.0
        ref, _ = field.prepare(*raw)
        error = [float(np.sqrt(np.mean((a - b) ** 2))) for a, b in zip(v, ref)]
        z = field.design(*v)
        el = cpu() - tic
        tic = cpu()
        h, c = field.stats(z[:168])
        row = dict(
            transform=sec,
            design=el,
            stats=cpu() - tic,
            rmse=error,
            active=[int(np.count_nonzero(x[:168].std((0, 1, 2)) > 0)) for x in v],
            energy=float(h.trace()),
        )
        table[label] = row
        for kind in field.METHODS:
            if not row["energy"]:
                assert name == "lif" and not np.any(c)
                # No train-time activity: every score is zero at the minimum-norm solution.
                w = np.zeros_like(c)
                record = dict(
                    val=sw.loss(np.zeros_like(t[0, g == 1], dtype=float), t[0, g == 1], 1, "set"),
                    option=None,
                    costs=[],
                    total=0.0,
                    **field.totals(np.zeros_like(t[0, g > 1], dtype=float), t[0, g > 1]),
                )
            else:
                w, record = field.select(z, g, t[0], kind, h, c)
            score = field.mm(z[168:][g > 1], w)
            record["digest"] = sha256(score.tobytes()).hexdigest()
            np.save(cache(label, kind, prefix), score, allow_pickle=False)
            row[kind] = record
            print(
                label,
                kind,
                round(record["val"], 6),
                round(np.mean(record["fair"]) / 6, 5),
                row["active"],
                flush=True,
            )
        del z, h
    save(prefix + "_" + str(part), table)


def read(prefix="channel"):
    return {
        name: x
        for i in range(BUCKETS)
        for name, x in sw.read("roll_" + prefix + "_" + str(i)).items()
    }


def select(rows, kind, arms=ARMS):
    return {
        name: min((key(a, g) for a, g in arms if a == name), key=lambda q: rows[q][kind]["val"])
        for name in dict.fromkeys(a for a, _ in arms)
    }


def replay(kind):
    rows = read()
    sel = select(rows, kind)
    g, _, t = sw.seed_data()
    for name in SHOW:
        k = sel[name]
        s = np.load(cache(k, kind), allow_pickle=False)
        assert sha256(s.tobytes()).hexdigest() == rows[k][kind]["digest"]
        p = sw.router(s, 1, "set")
        p = np.stack([p, p.transpose(0, 2, 1)])
        y = decision(p, t[:, g > 1], (64, 512, 4096), (1, 64))
        print(
            k,
            kind,
            [sum(sum(a["strong_4096"]) for a in r.values()) for r in y.values()],
            flush=True,
        )
        save("channel_" + kind + "_" + name, y)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("bucket", choices=[*map(str, range(BUCKETS)), *field.METHODS])
    arg = p.parse_args().bucket
    setup()
    if arg in field.METHODS:
        replay(arg)
    else:
        calc(int(arg))

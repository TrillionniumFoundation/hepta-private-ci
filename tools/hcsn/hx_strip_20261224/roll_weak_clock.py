"""Independent fits from the same normalized input, randomized within-seed order."""

from hashlib import sha256
from time import process_time, perf_counter
import numpy as np
import torch
import roll_bits as rb
import roll_weak as wk
import roll_fisher as field
from roll_decision import save
from write_bipolar import features

ARMS = ("single", "observed", "full", "marginal", "joint", "local", "end64")


def once(a, train, val, seed, path, k):
    wall = perf_counter()
    begin = process_time()
    pair = features(a) if path == "bipolar" else a
    (u, v), sd = field.prepare(*pair)
    enc = process_time() - begin
    # Never compute the full training design in the two reduced arms.
    x, y = train
    check = field.design(u[168:], v[168:])
    if k in ("single", "observed"):
        z = f = None
        c, h = wk.reduced(u[:168], v[:168], x, y)
    else:
        z = field.design(u[:168], v[:168])
        if k in ("local", "end64"):
            c = h = f = None
        else:
            f, _ = field.stats(z)
            h = None
            if k == "full":
                c = (
                    z.reshape(-1, z.shape[-1]).T
                    @ (y[:, :, None] == x[:, None, :]).ravel().astype(float)
                ) * (5 / (3 * len(z)))
            else:
                c = np.zeros(z.shape[-1])
    built = process_time() - begin
    if k in ("local", "end64"):
        q, r = [tuple(s[:, :, None] for s in t) for t in (train, val)]
        w, row = rb.train_bp(z, check, q, r, k, seed)
    else:
        accept = wk.codes(*val)
        obs = wk.codes(x, y) if k in wk.OPT else None
        w, row = wk.fit(k, z, c, h, f, obs, check, accept)
    matrix = w.reshape(36, 32) / np.outer(*sd)
    total = process_time() - begin
    elapsed = perf_counter() - wall
    return matrix, dict(
        cpu=total,
        wall=elapsed,
        encoded=enc,
        design=built - enc,
        fit=total - built,
        selection=row["selection"],
    )


def clock():
    a, t, _, _ = rb.material()
    inputs = [np.ascontiguousarray(u[:192]) for u in a]
    rng = np.random.default_rng(18862)
    results = []
    for i, seed in enumerate(rb.SEEDS):
        train = wk.labels(t[:168], seed)
        val = wk.labels(t[168:192], seed + 5000)
        if i == 0:
            for k in ARMS:
                once(inputs, train, val, seed, "bipolar", k)
        ref = wk.sw.read("roll_weak_" + str(i))
        old = wk.sw.read("roll_mass_fit_" + str(i))
        jobs = [(path, k) for path in wk.PATHS for k in ARMS]
        rng.shuffle(jobs)
        for path, k in jobs:
            m, r = once(inputs, train, val, seed, path, k)
            if k in ("local", "end64"):
                before = old[path]["rows"][k]
                assert before["weights"] == sha256(m.tobytes()).hexdigest()
                err = 0.0
            else:
                before = ref[path]["rows"][k]
                expected = np.load(f"roll_cache/weak_{path}_{i}.npy", allow_pickle=False)[
                    (wk.DIRECT + wk.OPT).index(k)
                ]
                assert before["digest"] == sha256(expected.tobytes()).hexdigest()
                err = float(abs(m - expected).max())
                assert err < 1e-8
            assert before["selection"] == r["selection"]
            print(seed, path, k, round(r["cpu"], 5), err, flush=True)
            results.append(dict(seed=seed, path=path, method=k, error=err, **r))
    return results


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    save("weak_clock", clock())

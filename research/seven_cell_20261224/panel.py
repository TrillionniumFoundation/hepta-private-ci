"""Frozen delayed-label transfer panel. Synthetic, no user data, no network inputs.

Run without arguments in a CUDA provider. For local identical-input checks call
panel(None) explicitly. Policy selection never observes the terminal block.
"""
import json
import math
import time

import numpy as np

Q = 1 << 24
L = Q // 4
UNITS = 2048
FAMILIES = ("stable", "late_switch", "transient", "stale", "irrelevant")
METHODS = ("hold", "sum_v1", "mean", "recent8", "ewma", "robust", "adaptive", "validation",
           "contextual", "scrambled", "oracle_diagnostic")
SEED = 241226083
# Each unit gets 64 original labels (48 fit, 16 inner validation). Refit after
# choosing on validation. Charge all 64 to every non-hold policy.
ERROR = L // 32
PRIOR = 4
RADIUS = L // 2


def generate(seed, family, units):
    rng = np.random.default_rng(seed)
    parent = rng.integers(-L // 2, L // 2, (units, 1), dtype=np.int64)
    offset = rng.choice([-1, 1], (units, 1)) * rng.integers(L // 8, L // 2, (units, 1))
    # Available order is deliberately different from event order.
    event = np.broadcast_to(np.arange(64), (units, 64))
    delay = rng.integers(0, 17, event.shape)
    order = np.argsort(event + delay, axis=1, kind="stable")
    age = np.take_along_axis(event, order, axis=1)
    history = np.broadcast_to(offset, event.shape).copy()
    future = offset.copy()
    if family == "late_switch":
        history[event < 36] *= -1
    elif family == "transient":
        history[event >= 36] *= -1
    elif family == "stale":
        future *= -1
    elif family == "irrelevant":
        history[:] = 0
        future[:] = 0
    elif family != "stable":
        raise ValueError(family)
    noise = rng.integers(-L // 3, L // 3 + 1, event.shape)
    train = np.take_along_axis(np.clip(parent + history + noise, -L, L), order, axis=1)
    terminal = np.clip(parent + future + rng.integers(-L // 3, L // 3 + 1, (units, 32)), -L, L)
    return parent, train, age, terminal


def join(xp, items):
    return np.concatenate(items, axis=1) if xp is np else xp.cat(items, dim=1)


def policies(p, y, age, xp):
    # Both fit and refit receive only already delivered event labels.
    n = y.shape[1]
    rounded = xp.round((p - y) / 2.0)
    v1 = xp.round((4 * p - rounded.sum(axis=1, keepdims=True)) / 4.0).clip(-L, L)
    threshold = np.sort(age, axis=1) if xp is np else xp.sort(age, dim=1).values
    latest = age >= threshold[:, -8:-7]
    recent = xp.round((y * latest).sum(axis=1, keepdims=True) / 8.0)
    weights = 2.0 ** ((age - 63) / 8.0)
    ewma = xp.round((weights * y).sum(axis=1, keepdims=True) / weights.sum(axis=1, keepdims=True))
    total = (y - p).sum(axis=1, keepdims=True)

    def step(bound, prior, radius):
        # Exact for integer operands in this domain. Python and HIA use the
        # same smaller-displacement convention on an exact half-integer tie.
        magnitude = ((xp.abs(total) - bound).clip(0, 1 << 35) + (n + prior - 1) // 2) // (n + prior)
        return (p + xp.sign(total) * magnitude.clip(0, radius)).clip(-L, L)

    mean = step(0, 0, 2 * L)
    robust = step(n * ERROR, PRIOR, RADIUS)
    # Ordered contrast, from observations known by the decision time.
    left = age < 32
    prior = (y * left).sum(axis=1, keepdims=True) / left.sum(axis=1, keepdims=True)
    right = (y * (~left)).sum(axis=1, keepdims=True) / (~left).sum(axis=1, keepdims=True)
    change = xp.abs(right - prior) > L / 5.0
    dynamic = xp.where(change, ewma, robust)
    return join(xp, [p, v1, mean, recent, ewma, robust, dynamic])


def panel(torch, seed=SEED, units=UNITS):
    xp = np if torch is None else torch
    rows = {}
    for j, family in enumerate(FAMILIES):
        p, train, age, terminal = generate(seed + j, family, units)
        if torch is not None:
            p, train, age, terminal = [torch.as_tensor(x, device="cuda", dtype=torch.float64)
                                      for x in (p, train, age, terminal)]
        else:
            p, train, age, terminal = [x.astype(np.float64) for x in (p, train, age, terminal)]
        fit = policies(p, train[:, :48], age[:, :48], xp)
        validation = ((fit[:, :, None] - train[:, None, 48:]) / L) ** 2
        # One selection among ordinary baselines, then another allowing the
        # proposed candidates. No use of future observations for this choice.
        score = validation.mean(axis=2)
        full = policies(p, train, age, xp)
        index = xp.arange(units) if torch is None else torch.arange(units, device="cuda")
        ordinary = full[index, score[:, :5].argmin(axis=1)]
        contextual = full[index, score.argmin(axis=1)]
        sham = policies(p, train, age[:, ::-1] if torch is None else age.flip(1), xp)[:, 6]
        actions = join(xp, [full, ordinary[:, None], contextual[:, None], sham[:, None]])
        losses = (((actions[:, :, None] - terminal[:, None, :]) / L) ** 2).mean(axis=2)
        if torch is not None:
            if not losses.is_cuda:
                raise RuntimeError("GPU outcome tensor required")
            losses, actions = losses.cpu().numpy(), actions.cpu().numpy()
        if not np.isfinite(losses).all() or not np.all(actions == np.round(actions)):
            raise ValueError("nonfinite loss or non-integer action")
        # Lower envelope for diagnosis only. No access by any policy above.
        losses = np.column_stack((losses, losses[:, :7].min(axis=1)))
        comparisons = {}
        for first, second in [(2, 1), (5, 2), (6, 4), (6, 9), (8, 7), (8, 0)]:
            delta = losses[:, second] - losses[:, first]
            comparisons[METHODS[first] + "_over_" + METHODS[second]] = {
                "loss_saved": float(delta.mean()), "paired_se": float(delta.std(ddof=1) / math.sqrt(units)),
                "positive": int(np.sum(delta > 0)), "negative": int(np.sum(delta < 0))}
        rows[family] = {"mse": dict(zip(METHODS, losses.mean(axis=0).tolist(), strict=True)),
                        "comparisons": comparisons,
                        "action_sums": actions.astype(np.int64).sum(axis=0).tolist()}
    return {"seed": seed, "units_per_family": units, "train_labels": 64, "future_labels": 32,
            "scale": L, "rows": rows}


def main():
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name():
        raise RuntimeError("Colab T4 requested")
    torch.cuda.synchronize()
    start = time.perf_counter()
    result = panel(torch)
    torch.cuda.synchronize()
    result.update(device=torch.cuda.get_device_name(), backend=torch.__version__,
                  elapsed_s=time.perf_counter() - start, peak_device_bytes=torch.cuda.max_memory_allocated())
    with open("panel.json", "x", encoding="utf-8") as out:
        json.dump(result, out, allow_nan=False, sort_keys=True, separators=(",", ":"))
    print(json.dumps({k: result[k] for k in ("device", "elapsed_s", "peak_device_bytes")}))


if __name__ == "__main__":
    main()

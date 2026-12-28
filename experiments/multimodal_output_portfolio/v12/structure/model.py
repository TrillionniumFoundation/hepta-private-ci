"""Train-only tensor heads and masked evidence acquisition for the 64-state task."""

from itertools import combinations, permutations

import numpy as np
from scipy.special import logsumexp, softmax


WIDTH = np.array([32, 32, 36, 108])
PRICE = 0.005
ETA = 2.0
LEVELS = [0.5, 0.75, 0.90, 0.95, 0.98, 0.99, 0.995, 0.999, 1.0]


def rank_one(y, seen):
    """Fit rows u[a,q] and columns v[b] to a partially observed (a,q) by b matrix.

    y is [group,a,q,b]. Entire (a,b) blocks may be absent. Use a fully
    observed pivot column and estimate the remaining coefficients by complex
    least squares on observed rows only. Refresh row factors once.
    """
    full = seen.all(0)
    if not full.any() or not seen.any(1).all():
        raise ValueError("missing shared column or disconnected row")
    mask = seen[None, :, None, :]
    z = np.where(mask, y, 0)
    norms = np.square(abs(z)).sum((1, 2))
    pivot = np.where(full, norms, -1).argmax(-1)
    rows = z.transpose(0, 3, 1, 2)[np.arange(len(z)), pivot]
    den = (np.square(abs(rows))[..., None] * mask).sum((1, 2))
    num = (rows.conj()[..., None] * z).sum((1, 2))
    cols = np.divide(num, den, out=np.zeros_like(num), where=den > 1e-40)
    den = (np.square(abs(cols))[:, None, :] * seen).sum(-1)
    num = (cols.conj()[:, None, None, :] * z).sum(-1)
    rows = np.divide(num, den[..., None], out=np.zeros_like(num), where=den[..., None] > 0)
    return rows, cols


def fit_head(target, ids, mode, spectral=True):
    # Matrix of least-squares cell means. Absent rows never enter the fit.
    count = np.bincount(ids, minlength=64)
    means = np.zeros((64, target.shape[-1]))
    np.add.at(means, ids, target)
    means /= np.maximum(count, 1)[:, None]
    y = means.reshape(4, 4, 4, -1)
    if spectral and mode == 0:
        y = np.fft.rfft(y.reshape(4, 4, 4, 4, 8), axis=-1).reshape(4, 4, 4, -1)
    if spectral and mode == 1:
        y = np.fft.rfft(y, axis=-1)
    factors = []
    for c in range(4):
        block = y[:, :, c, :]
        # Audio shares one column coefficient across positive frequencies.
        if spectral and mode == 1:
            grouped = block.transpose(0, 2, 1)[None, :, :, :]
        else:
            grouped = block.transpose(2, 0, 1)[:, :, None, :]
        factors.append(rank_one(grouped, count.reshape(4, 4, 4)[:, :, c] > 0))
    return tuple(np.stack(seq) for seq in zip(*factors, strict=True))


def render(head, ids, mode, spectral=True):
    """Generate raw media from two fitted factors per conditional slice."""
    row, col = head
    a, b, c = np.unravel_index(ids, (4, 4, 4))
    val = (row[c, :, a, :] * col[c, :, b, None]).reshape(len(ids), -1)
    if mode == 0:
        if spectral:
            val = np.fft.irfft(val.reshape(len(ids), 4, 5), n=8, axis=-1)
        token = val.reshape(len(ids), 4, 8).clip(min=0) + 1e-6
        return (token / token.sum(-1, keepdims=True)).reshape(len(ids), 32)
    if spectral and mode == 1:
        val = np.fft.irfft(val, n=32, axis=-1)
    return val.clip(-1 if mode == 1 else 0, 1)


def fit_noise(residual):
    """Estimate a finite scale mixture by ML using observed training residuals."""
    n, d = residual.shape
    if n == 0:
        raise ValueError("missing training residuals")
    rms = np.sqrt((residual**2).mean(-1))
    lo, hi = np.quantile(rms, [0.01, 0.99])
    scales = np.geomspace(max(0.01, lo), max(0.02, hi), 24)
    joint = -d * (np.log(scales) + 0.5 * (rms[:, None] / scales)**2)
    weight = np.ones(len(scales)) / len(scales)
    for _ in range(60):
        weight = softmax(joint + np.log(weight), axis=1).mean(0)
    return (-0.5 / scales**2, np.log(weight) - d * np.log(scales))


def train(inputs, targets, ids, spectral=True):
    heads, noise, means = [], [], []
    for m, (x, y) in enumerate(zip(inputs, targets, strict=True)):
        head = fit_head(y, ids, m, spectral)
        table = render(head, np.arange(64), m, spectral)
        present = x.any(-1)
        heads.append(head)
        means.append(table)
        noise.append(fit_noise(x[present] - table[ids[present]]))
    return heads, means, noise


def evidence(x, centers, mixture):
    """Single-channel evidence. Missingness is handled outside this function."""
    dist = ((x*x).sum(1)[:, None] + (centers*centers).sum(1)
            - 2 * (x @ centers.T)).clip(min=0)
    slope, offset = mixture
    return logsumexp(dist[:, :, None] * slope + offset, axis=2)


def predict(inputs, model, policy):
    """Execute only purchased prefix observations, then emit one joint state."""
    order, threshold = policy
    _, means, noise = model
    n = len(inputs[0])
    score = np.zeros((n, 64))
    paid = np.zeros((n, 4), dtype=bool)
    live = np.ones(n, dtype=bool)
    for m in order:
        idx = np.flatnonzero(live)
        idx = idx[inputs[m][idx].any(-1)]
        if len(idx) == 0:
            continue
        score[idx] += evidence(inputs[m][idx], means[m], noise[m])
        paid[idx, m] = True
        if threshold <= 1:
            live[idx] = softmax(score[idx], axis=-1).max(-1) < threshold
    return softmax(score, axis=-1), paid


def cost(mask):
    return (mask @ WIDTH) / 32


def ce(correct, units):
    reward = correct.astype(float) - PRICE * units
    return -np.log(np.exp(-ETA * reward).mean()) / ETA


def select(inputs, ids, model):
    """Enumerate fixed subsets and adaptive prefix rules on selection data only."""
    n = len(ids)
    _, means, noise = model
    present = [x.any(-1) for x in inputs]
    values = []
    for m in range(4):
        score = np.zeros((n, 64))
        valid = present[m]
        score[valid] = evidence(inputs[m][valid], means[m], noise[m])
        values.append(score)
    cache = {}
    for size in range(1, 5):
        for subset in combinations(range(4), size):
            p = softmax(sum(values[m] for m in subset), axis=-1)
            units = sum(present[m] * WIDTH[m] for m in subset) / 32
            cache[subset] = (p.argmax(-1) == ids, units, p.max(-1))
    fixed = [((s, 2.0), ce(ok, units)) for s, (ok, units, _) in cache.items()]
    active = []
    for order in permutations(range(4)):
        paths = [cache[tuple(sorted(order[:k]))] for k in range(1, 5)]
        for level in LEVELS:
            ok, units, _ = paths[-1]
            for good, spent, confidence in reversed(paths[:-1]):
                stop = confidence >= level
                ok = np.where(stop, good, ok)
                units = np.where(stop, spent, units)
            active.append(((order, level), ce(ok, units)))
    return {label: max(rules, key=lambda row: row[1])
            for label, rules in [('fixed', fixed), ('active', active)]}


def losses(outputs, targets):
    """Loss matrix [request, modality, candidate truth] in the repository units."""
    text = -np.log(outputs[0]) @ targets[0].T / (4 * np.log(8))
    result = [text]
    for m in range(1, 4):
        v = outputs[m]
        z = targets[m]
        sse = ((v*v).sum(-1)[:, None] + (z*z).sum(-1) - 2*v@z.T).clip(min=0)
        result.append(sse / (WIDTH[m] * (1.0 if m == 1 else 0.25)))
    return np.stack(result, axis=1)


def utility(loss):
    q = np.exp(-loss)
    return 0.55 * q.mean(1) + 0.45 * q.prod(1)


def output_portfolio(prob, model):
    """Choose a hard or posterior-averaged rendition in each of four heads.

    Evaluate all sixteen joint actions under a fitted conditional law. All
    heads see the same latent truth during evaluation, including product terms.
    """
    heads, centers, _ = model
    ids = prob.argmax(-1)
    hard = [render(heads[m], ids, m) for m in range(4)]
    mean = [prob @ v for v in centers]
    hard_loss, mean_loss = losses(hard, centers), losses(mean, centers)
    # Enumerate all combinations, retaining the first in a tie.
    n = len(ids)
    mask = np.zeros((n, 4), dtype=bool)
    best = np.full(n, np.inf)
    for code in range(16):
        bits = ((code >> np.arange(4)) & 1).astype(bool)
        loss = np.where(bits[None, :, None], mean_loss, hard_loss)
        risk = (prob * np.exp(-ETA * utility(loss))).sum(1)
        improve = risk < best
        mask[improve] = bits
        best[improve] = risk[improve]
    chosen = [np.where(mask[:, m, None], mean[m], hard[m]) for m in range(4)]
    return hard, mean, chosen, mask


def infer_map(inputs, model, policy):
    """Inference-only path. Do not score alternatives or access any targets."""
    prob, paid = predict(inputs, model, policy)
    ids = prob.argmax(-1)
    return [render(h, ids, m) for m, h in enumerate(model[0])], paid

"""Frozen discrete readout edits. No labels in the transition or path law."""
import hashlib
import importlib.util
import json
from collections import Counter
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[3] / 'research/hcsn_main_delta2_20261228'
LEVELS = (0., 1.5, 6.)
SIZES = (1, 8, 64, 512, 4096)
R = 128
LABELS = ('stop', 'fast', 'slow', 'shrink', 'sharpen')
PANELS = {
    'online_cell_20261228': 'fb65fc1a328662a672f7bef9c340536cc50183801ddcb41f70cdcc1c2ad7612a',
    'frequency_transfer_20261228': '6a4aef62981063a8306e8658d0410face5721aac23195509d5c6c2f5f8d1e011',
    'brier_guard_20261228/reserve': 'd211952f8e68b2fb744a0fd5c3026d2499e647bfc9ea3ce582102a81bd413771'
}
CORE = '97410c49c9ce337c2984ad5e3c575b0436acf70b4243aa5850783987b7266016'


def require(ok, cause):
    if not ok:
        raise ValueError(cause)


def checked(path, digest):
    content = path.read_bytes()
    require(hashlib.sha256(content).hexdigest() == digest, path.name)
    return content


def write_read(path):
    # Small physical F32 overlay. Each 60-byte block is [5 actions, 3 features].
    raw = np.zeros((4, 5, 3), dtype='<f4')
    raw[:, 0] = [0, 2, -2]
    raw[:, 1:, 0] = 4 * np.eye(4) - 2
    bits = raw.tobytes()
    digest = hashlib.sha256(bits).hexdigest()
    path.write_bytes(bits)
    block = np.frombuffer(checked(path, digest), '<f4').reshape(raw.shape)
    return block.astype(np.float64), digest


def panel(repo):
    module = repo / 'tools/hcsn/brier_guard_20261228/reduced.py'
    checked(module, CORE)
    spec = importlib.util.spec_from_file_location('_double_clock', module)
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    items = [row for name, sha in PANELS.items()
             for row in json.loads(checked(repo / f'research/hcsn_{name}/panel.json', sha))]
    counts = Counter(item['repo'] for item in items)
    require(len({(row['repo'], row['workflow']) for row in items}) == len(items), 'duplicate stream')
    rows = []
    for item in items:
        y = item['y']
        require(set(y) <= {0, 1} and len(y) > 8, 'binary history')
        previous = np.array(list(core.clocks(y[:-1])))[7:]
        ema = []
        p = .5
        for bit in y[:-1]:
            p = (.8*p + .2*bit)
            ema.append(p)
        mass = 1. / (len(counts)*counts[item['repo']]*(len(y)-8))
        rows.append(np.column_stack((previous, ema[7:], y[8:], np.full(len(y)-8, mass))))
    result = np.vstack(rows)
    require(abs(result[:, 4].sum()-1) < 1e-12, 'context law')
    return result, len(counts), len(items)


def paths(pair, heads):
    """Global order: stop, then each first action times [stop, four other actions]."""
    fast, slow = pair.T
    mid = (fast+slow)/2
    targets = np.column_stack((fast, slow, np.full(len(mid), .5), np.clip(2*mid-.5, 0, 1)))
    first = (.25*mid[:, None]+.75*targets)
    second = .25*first[:, :, None]+.75*targets[:, None, :]
    follow = np.concatenate((first[:, :, None], second), axis=2)
    forecasts = np.column_stack((mid, follow.reshape(len(mid), 20)))
    counts = np.array([0]+4*[1, 2, 2, 2, 2])
    def law(t):
        x = np.column_stack((np.ones(len(mid)), np.full(len(mid), t), abs(fast-slow)))
        logit = x @ heads.transpose(0, 2, 1)
        z = np.exp(logit-logit.max(axis=2, keepdims=True))
        return z/z.sum(axis=2, keepdims=True)
    a, b = law(0), law(1)
    deeper = (a[:, :, 1:, None] * b[:, :, None, :]).reshape(4, len(mid), 20)
    prob = np.concatenate((a[:, :, :1], deeper), axis=2)
    require(np.min(prob) > 0 and np.max(abs(prob.sum(axis=2)-1)) < 1e-14, 'path mass')
    return forecasts, counts, prob


def moment(cost, eta):
    return np.expm1(eta*cost) if eta else cost


def risk(u, eta):
    return np.log1p(u)/eta if eta else u


def draw(cdf, context, uniform):
    """All edits use the same exogenous draw, each with its own CDF."""
    require(np.all((uniform >= 0) & (uniform < 1)), 'uniform range')
    out = [np.zeros(context.shape, dtype=np.int8)]
    for row in cdf:
        out.append((uniform[..., None] >= row[context]).sum(axis=-1))
    return np.stack(out, axis=2)


def run(repo, scratch):
    heads, digest = write_read(scratch / 'readouts.f32')
    data, repos, workflows = panel(repo)
    ema, target, mass = data[:, 2:].T
    raw = data[:, :2]
    forecast, depth, prob = paths(np.clip(raw, 0, 1), heads)
    cost = (forecast-target[:, None])**2 + .01*depth
    require(cost.min() >= 0 and cost.max() <= 1.02, 'cost support')
    cdf = prob.cumsum(axis=2)[:, :, :-1]
    relaxed = {}
    exact = []
    for eta in LEVELS:
        w = moment(cost, eta)
        per_x = np.column_stack((w[:, 0], np.einsum('kxp,xp->xk', prob, w)))
        u = mass@per_x
        ranks = risk(u, eta)
        relaxed[eta] = (per_x, ranks)
        contrast = float(u[0]-u.min())
        span = moment(1.02, eta)
        exact.append(dict(eta=eta, global_risk=ranks.tolist(),
                          conditional_average=(mass@risk(per_x, eta)).tolist(),
                          best=LABELS[int(np.argmin(u))], gain_in_moment=contrast,
                          ema=float(risk(mass@moment((target-ema)**2, eta), eta)),
                          constant=.25, moment_range=float(span)))
    rng = np.random.Generator(np.random.PCG64(281229))
    trials = []
    multiplicity = len(LEVELS)*len(SIZES)*R*2*4
    for n in SIZES:
        values = {(eta, method): [] for eta in LEVELS for method in ('path', 'integrated')}
        for _ in range(R//16):
            ids = rng.choice(len(mass), (16, n), p=mass)
            idx = draw(cdf, ids, rng.random(ids.shape))
            sampled = cost[ids[:, :, None], idx]
            for eta in LEVELS:
                values[eta, 'path'].append(moment(sampled, eta).mean(axis=1))
                values[eta, 'integrated'].append(relaxed[eta][0][ids].mean(axis=1))
        for (eta, method), parts in values.items():
            estimates = np.concatenate(parts)
            true = relaxed[eta][1]
            best = int(true.argmin())
            picked = estimates.argmin(axis=1)
            hw = float(moment(1.02, eta)*np.sqrt(2*np.log(2*multiplicity/.05)/n))
            accepted = (estimates.min(axis=1)+hw < estimates[:, 0])
            regret = true[picked]-true[best]
            trials.append(dict(eta=eta, n=n, method=method, wins=np.bincount(picked, minlength=5).tolist(),
                               incorrect=int(np.sum(picked != best)),
                               regret=float(regret.mean()), passed=int(accepted.sum()),
                               passed_worse_than_stop=int(np.sum(accepted & (true[picked] > true[0]))),
                               halfwidth=hw))
    return dict(repositories=repos, workflows=workflows, targets=len(mass), overlay_sha256=digest,
                bytes=heads.size*4, clipped_coordinates=int(np.sum((raw<0)|(raw>1))),
                laws=LABELS, max_mass_error=float(abs(prob.sum(axis=2)-1).max()),
                mean_steps=(prob@depth@mass).tolist(), exact=exact,
                repeats=R, comparisons=multiplicity, trials=trials)

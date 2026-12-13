"""Learn low-rank drives and threshold states for one four-head delivery.

All three observed prefix summaries are known at decision time. No new
observations or revised outputs are allowed. Only aggregate statistics leave
the data host. The public prediction API accepts no targets or actor IDs.
"""

from dataclasses import dataclass
from itertools import product

import media as m
from media import Path, np, sys, json


RANK = 48
DRIVE_PENALTY = .65
RIDGE = (.15, .65, 2., 8., 32.)
SCALE = (.05, .25, 1.)
THRESHOLD = (.4, .7, 1., 1.5)
LEAK = (0., .35, .7, .95)
WIDTHS = (144, 424, 424)
CUT = (4, 964, 1064)
MODES = ("ordinary", "stacked", "linear", "smooth", "event")


def prefix(words, audio, video):
    if audio.shape != (len(words), 20, 40) or video.shape != (len(words), 5, 10, 10):
        raise ValueError("expected exactly the three-stage prefix")
    x = m.encode((words, audio, video), False)
    if tuple(t.shape[1] for t in x) != WIDTHS:
        raise ValueError("unexpected input width")
    return x


def inputs(split):
    return prefix(split[1], split[3][:, :20], split[4][:, :5])


def targets(split):
    _, _, label, audio, video = split
    n = len(label)
    return [np.eye(4)[label], audio[:, 24:].reshape(n, -1),
            video[:, 12].reshape(n, -1), video[:, 6:12].reshape(n, -1)]


def offset(x):
    last = x[-1][:, 4:104]
    return np.c_[np.zeros((len(last), 964)), last, np.tile(last, (1, 6))]


def postprocess(y):
    p, *heads = np.split(y, CUT, axis=1)
    prob = np.exp(3 * (p - p.max(1, keepdims=True)))
    return [prob/prob.sum(1, keepdims=True),
            *(np.rint(np.clip(z, 0., 1.) * 255.)/255. for z in heads)]


def moment(predictions, y, scales):
    # The same four-head delivery loss as media.costs, without any revisions.
    error = np.column_stack([((a-b)**2).mean(1)/s for a,b,s in
                             zip(predictions, y, scales, strict=True)])
    error[:, 0] *= 2.
    g = np.exp(-error)
    loss = 1 - .6*g.mean(1) - .4*g.prod(1)
    return np.exp(m.ETA*loss), error


def per_actor(values, actors):
    return np.asarray([values[actors == person].mean(0) for person in np.unique(actors)])


def ce(by_actor):
    return float(np.log(by_actor.mean())/m.ETA)


def normalize(x):
    return x.mean(0), np.maximum(.035, x.std(0))


def drives(x, y, rank, regularization):
    """Whitened reduced-rank ridge. The columns of b are the trained drives."""
    ridge = len(x)*regularization
    gram = x.T @ x
    gram.flat[::gram.shape[1]+1] += ridge
    lower = np.linalg.cholesky(gram)
    matrix = np.linalg.solve(lower, x.T @ y)
    ev, u = np.linalg.eigh(matrix @ matrix.T)
    top = u[:, -rank:][:, ::-1]
    # Sign convention keeps the binary files repeatable for simple spectra.
    top *= np.where(top[np.abs(top).argmax(0), np.arange(rank)] < 0., -1., 1.)
    b = np.linalg.solve(lower.T, top)
    readout = top.T @ matrix
    residual = x @ b @ readout - y
    attained = np.square(residual).sum() + ridge*np.square(b @ readout).sum()
    optimum = np.square(y).sum() - ev[-rank:].sum()
    relative = float(abs(attained-optimum)/max(1., abs(optimum)))
    if not relative < 1.e-10:
        raise ArithmeticError("reduced-rank identity failed")
    return b, dict(relative_residual=relative, captured_fraction=float(ev[-rank:].sum()/ev.sum()),
                   rank_boundary_gap=float(ev[-rank]-ev[-rank-1]))


def recurrence(current, mode, level):
    """Three internal updates from one initial observation. No further sensing."""
    v = np.zeros_like(current[0])
    adaptation = np.zeros_like(v)
    states, gate = [], []
    for drive in current:
        if mode == "linear":
            v = level*v + drive
        elif mode in ("smooth", "event"):
            voltage = .70*v + drive
            theta = level + .18*adaptation
            fire = (np.sign(voltage)*(np.abs(voltage) > theta) if mode == "event"
                    else np.tanh(voltage/theta))
            v = voltage - .75*theta*fire
            adaptation = .8*adaptation + np.abs(fire)
            gate.append(float(np.abs(fire).mean()))
        else:
            raise ValueError(mode)
        states.append(v)
    return np.column_stack(states), gate


@dataclass
class Encoder:
    center: np.ndarray
    scale: np.ndarray
    drive: np.ndarray
    threshold: np.ndarray

    def current(self, x):
        z = (np.column_stack(x)-self.center)/self.scale
        indices = np.cumsum(WIDTHS)[:-1]
        return [a @ b for a,b in zip(np.split(z, indices, axis=1),
                                     np.split(self.drive, indices, axis=0), strict=True)]

    def embed(self, x, mode, level):
        if mode == "ordinary":
            return x[-1], []
        if mode == "stacked":
            return np.column_stack(x), []
        current = [u/self.threshold for u in self.current(x)]
        h, activity = recurrence(current, mode, level)
        return np.column_stack((x[-1], h)), activity


def train_encoder(x, y, residual, scales):
    features = np.column_stack(x)
    center, scale = normalize(features)
    norms = np.concatenate([np.full(t.shape[1], (t.shape[1]*s)**.5)
                            for t,s in zip(y, scales, strict=True)])
    centered = (residual-residual.mean(0))/norms
    b, report = drives((features-center)/scale, centered, RANK, DRIVE_PENALTY)
    enc = Encoder(center, scale, b, np.ones(RANK))
    raw, _ = recurrence(enc.current(x), "linear", .7)
    enc.threshold = np.maximum(1.e-8, np.quantile(np.abs(raw.reshape(-1, RANK)), .65, axis=0))
    return enc, report


@dataclass
class Model:
    enc: Encoder
    mode: str
    level: float
    center: np.ndarray
    scale: np.ndarray
    weights: np.ndarray
    bias: np.ndarray

    def predict(self, x):
        obs, activity = self.enc.embed(x, self.mode, self.level)
        emission = ((obs-self.center)/self.scale) @ self.weights + self.bias + offset(x)
        return postprocess(emission), activity


def candidates(mode):
    if mode in ("ordinary", "stacked"):
        return [(0., 1.)]
    return product(LEAK if mode == "linear" else THRESHOLD, SCALE)


def select(enc, mode, train, residual, dev, truth, scales, people):
    # Solver evaluates the small dual matrices for all penalty values at once.
    mean = residual.mean(0)
    centered = residual-mean
    scores, configs, winner = [], [], None
    for level, gain in candidates(mode):
        features = enc.embed(train, mode, level)[0]
        selection = enc.embed(dev, mode, level)[0]
        center, scale = normalize(features)
        if mode not in ("ordinary", "stacked"):
            scale[-3*RANK:] /= gain
        z = (features-center)/scale
        query = (selection-center)/scale
        ev, u = np.linalg.eigh(z @ z.T)
        left = (query @ z.T) @ u
        right = u.T @ centered
        for reg in RIDGE:
            eig = ev + len(z)*reg
            y = (left/eig) @ right + mean + offset(dev)
            vals, _ = moment(postprocess(y), truth, scales)
            loss = ce(per_actor(vals, people))
            if not np.isfinite(loss):
                raise ArithmeticError("non-finite validation risk")
            if winner is None or loss < min(scores):
                winner = (level, center, scale, z, reg)
            scores.append(loss)
            configs.append((level, gain, reg))
    level, center, scale, z, reg = winner
    gram = z.T @ z
    gram.flat[::len(gram)+1] += len(z)*reg
    weights = np.linalg.solve(gram, z.T @ centered)
    model = Model(enc, mode, level, center, scale, weights, mean)
    pred, _ = model.predict(dev)
    validation = ce(per_actor(moment(pred, truth, scales)[0], people))
    if abs(validation - min(scores)) > 1.e-10:
        raise ArithmeticError("dual and primal readouts disagree")
    best = int(np.argmin(scores))
    return model, dict(width=len(center), trials=len(scores), selected=best,
                       level_gain_reg=configs[best], dev_ce=validation,
                       max_dev_ce=max(scores), digest=m.sha(weights.astype("<f8").tobytes()))


def train_only(fit, dev):
    if max(fit[0]) >= 48 or min(dev[0]) < 48 or max(dev[0]) >= 64:
        raise ValueError("unexpected actor split")
    x, y = inputs(fit), targets(fit)
    residual = np.column_stack(y) - offset(x)
    scales = [1., *[max(1.e-4, np.var(t, axis=0).mean()) for t in y[1:]]]
    enc, report = train_encoder(x, y, residual, scales)
    devx, devy = inputs(dev), targets(dev)
    models, frozen = {}, {}
    for mode in MODES:
        models[mode], frozen[mode] = select(enc, mode, x, residual, devx, devy, scales, dev[0])
    report.update(fit=len(fit[0]), dev=len(dev[0]), selected=frozen,
                  drive_sha=m.sha(enc.drive.astype("<f8").tobytes()),
                  threshold_sha=m.sha(enc.threshold.astype("<f8").tobytes()))
    report["selection_sha"] = m.sha(json.dumps(report, sort_keys=True).encode())
    return models, scales, report


def evaluate(models, scales, test):
    # One forward pass per selected model and request before constructing targets.
    x = inputs(test)
    outputs = {name: model.predict(x) for name,model in models.items()}
    y, ids = targets(test), test[0]
    people = np.unique(ids)
    report = dict(rows=len(ids), actors=len(people), risks={}, contrasts={})
    actors = {}
    for name, (pred, activity) in outputs.items():
        scores, err = moment(pred, y, scales)
        actors[name] = per_actor(scores, ids)
        report["risks"][name] = dict(ce=ce(actors[name]), gate_magnitudes=activity,
                                     head_errors=per_actor(err, ids).mean(0).tolist())
    draws = np.random.default_rng(624961).integers(len(people),size=(9999,len(people)))
    for name in MODES[:-1]:
        l, r = actors["event"], actors[name]
        delta = np.log(l[draws].mean(1)/r[draws].mean(1))/m.ETA
        report["contrasts"][name] = dict(event_minus=ce(l)-ce(r), wins=int((l < r).sum()),
                                         interval=np.quantile(delta, [.025,.975]).tolist())
    return report


def run(base, extra):
    data, _ = m.load_cache(base)
    models, scales, summary = train_only(*data[:2])
    additional, _ = m.load_cache(base,extra)
    if set(data[-1][0]) != set(additional[-1][0]) or set(data[-1][1]) & set(additional[-1][1]):
        raise ValueError("expected same test actors with disjoint prompts")
    return dict(frozen=summary, numpy=np.__version__, eta=m.ETA, rank=RANK,
                reference=evaluate(models,scales,data[-1]),
                two_phrases=evaluate(models,scales,additional[-1]))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, allow_nan=False))

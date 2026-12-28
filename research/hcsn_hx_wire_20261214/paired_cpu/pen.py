"""UCI Character Trajectories. Two-view exact-pair retrieval without class labels."""
import os

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[name] = "1"

from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from time import perf_counter, thread_time
from urllib.request import urlopen

import numpy as np
import scipy
from scipy.io import loadmat
from scipy.special import softmax, logsumexp
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow
import baselines
from experiment import adam
from native_cpu import layer

REV = "0c9bfa477542c4f885370a6af05a99b45764f3af"
URL = f"https://raw.githubusercontent.com/ShuningZhao/Character-Trajectories/{REV}/trajectories_"
FILES = {
    "train": (3992287, "97fd57710818c740f411985681c1cde11fdc5ce2e05ab988121a9f82854218fb"),
    "xtest": (3950288, "d651d70c1a2f3beddd6830abbc4e79886304bcc23ef604041894e7657162a7dd"),
}
N, STEPS, H, D = 1429, 24, 16, 12
EPOCHS, BATCH, SEEDS = 12, 128, (13, 41, 97)
BP = ("hx", "linear", "leak", "no_call", "no_panic", "lif", "attention")
CCA = ("hx", "linear", "leak", "hx_time", "linear_time", "leak_time",
       "lif", "attention", "raw", "quadratic", "hx_time_wrong")


def read(key):
    path = HERE / ".inputs" / (key + ".mat")
    size, digest = FILES[key]
    if path.is_file():
        data = path.read_bytes()
    else:
        with urlopen(URL + key + ".mat", timeout=90) as f:
            data = f.read(size + 1)
    if len(data) != size or sha256(data).hexdigest() != digest:
        raise ValueError("wrong input bytes for " + key)
    return loadmat(BytesIO(data), squeeze_me=True)


def normalized_time(view):
    """Trim each view separately and average the signal over equal time bins."""
    nonzero = np.flatnonzero(np.any(view != 0, axis=0))
    a = view[:, nonzero[0]:nonzero[-1]+1]
    # Piecewise constant samples. Integrate exactly, then take bin differences.
    edges = np.linspace(0., a.shape[1], STEPS + 1)
    prefix = np.c_[np.zeros(len(a)), a.cumsum(1)]
    F = np.column_stack([np.interp(edges, np.arange(len(c)), c) for c in prefix])
    return np.diff(F, axis=0) * (STEPS / a.shape[1])


def data():
    train, test = read("train"), read("xtest")
    samples = np.r_[train["xtrain"], test["xtest"]]
    if len(samples) != 2*N or not all(x.ndim == 2 and x.shape[0] == 3 and
                                      np.isfinite(x).all() for x in samples):
        raise ValueError("unexpected trajectories")
    widths = np.array([x.shape[1] for x in samples])
    counts = Counter(widths[N:].tolist())
    if min(counts.values()) < 10:
        raise ValueError("gallery too small")
    labels = train["ytrain"]
    fixed = [np.unique(widths[:N][labels == k]).size == 1 for k in np.unique(labels)]
    views = []
    for cols in (slice(0, 2), slice(2, 3)):
        matrix = np.stack([normalized_time(x[cols]) for x in samples])
        if len({sha256(x.tobytes()).digest() for x in matrix}) != len(matrix):
            raise ValueError("duplicate normalized view")
        train_part = matrix[:N]
        views.append((matrix - train_part.mean((0, 1))) / (train_part.std((0, 1)) + 1e-6))
    meta = dict(source=REV, sha256=[t[1] for t in FILES.values()], split=[N, N],
                train_labels=len(set(labels)), labels_with_constant_padded_width=int(sum(fixed)),
                test_padded_width_counts=dict(sorted(counts.items())), duplicate_view_counts=[0, 0])
    return tuple(views), widths, meta


def dynamics(mode):
    def kernel(x):
        if mode in ("linear", "leak"):
            dc, dp = (flow.DC0, flow.DP0) if mode == "linear" else (0., 0.)
            return (flow.C0 + dc * (x-flow.D), flow.P0 + dp * (x-flow.D), dc, dp)
        c, p, dc, dp = layer.indexed(x)
        if mode == "no_call":
            c, dc = flow.C0, 0.
        if mode == "no_panic":
            p, dp = flow.P0, 0.
        return c, p, dc, dp
    return layer.CachedNumpy(kernel)


class Tower:
    def __init__(self, kind, d, seed):
        rng = np.random.default_rng(seed)
        self.hx = kind in flow.KINDS
        self.mode = "transformer" if kind == "attention" else kind
        self.p = (flow if self.hx else baselines).init(self.mode, d, H, D, rng)
        if self.hx:
            self.op = dynamics(kind)
        if kind == "attention":
            # Q,K,V widths 2 and FFN width 4. Match the 16x16 recurrent matrix.
            for key in ("qkv", "proj"):
                self.p[key] = self.p[key][:, :6] if key == "qkv" else self.p[key][:2, :] * np.sqrt(2.)

    def forward(self, x):
        if self.hx:
            scores, self.tape, self.stats = layer.forward(self.op, self.p, x)
            self.hidden = self.tape[3]
            return scores
        self.x = x
        pred, self.hidden, _, self.stats = baselines.run(self.mode, self.p, x)
        return pred

    def backward(self, grad):
        if self.hx:
            return layer.backward(self.op, self.p, self.tape, grad)
        return baselines.run(self.mode, self.p, self.x, grad)[2]


def normalize(x):
    length = np.sqrt((x*x).sum(1, keepdims=True) + 1e-8)
    return x/length, length


def contrastive(x, y):
    u, a = normalize(x)
    v, b = normalize(y)
    logits = u @ v.T / .1
    n = len(x)
    loss = (logsumexp(logits, axis=1).mean() + logsumexp(logits, axis=0).mean())/2 - logits.trace()/n
    ds = (softmax(logits, axis=1) + softmax(logits, axis=0) - 2*np.eye(n)) / (2*n*.1)
    def reverse(g, f, denom):
        return (g - f * (f*g).sum(1, keepdims=True)) / denom
    return float(loss), (reverse(ds @ v, u, a), reverse(ds.T @ u, v, b))


def topk(scores):
    target = scores.diagonal()[:, None]
    ahead = (scores > target).sum(1)
    tied = (scores == target).sum(1)
    return np.clip((np.array([1, 5, 10]) - ahead[:, None]) / tied[:, None], 0., 1.)


def evaluate(x, y, groups):
    cosine = normalize(x)[0] @ normalize(y)[0].T
    if not np.isfinite(cosine).all():
        raise ValueError("invalid score")
    same = np.where(groups[:, None] == groups[None, :], cosine, -np.inf)
    return np.column_stack([topk(q) for q in (cosine, cosine.T, same, same.T)])


def pct(values):
    return np.round(values.mean(0) * 100, 6).tolist()


def paired(scores):
    output = {}
    for target in ("bp/hx", "cca/hx_time"):
        a = np.mean(scores[target], axis=0).reshape(N, 2, 6).mean(2)
        methods = sorted(scores)
        d = np.stack([a - np.mean(scores[key], axis=0).reshape(N, 2, 6).mean(2)
                      for key in methods]) * 100
        # Paired query resampling, fixed fitted models and fixed galleries.
        weights = np.random.default_rng(598).multinomial(N, np.full(N, 1/N), size=2000)
        samples = (weights @ d.transpose(1, 0, 2).reshape(N, -1) / N).reshape(-1, len(methods), 2)
        ci = np.quantile(samples, [.025, .975], axis=0)
        output[target] = {key: np.round(np.column_stack([d[i].mean(0), ci[:, i].T]), 6).tolist()
                          for i, key in enumerate(methods) if key != target}
    return output


def start():
    return perf_counter(), thread_time()


def timing(clock):
    return [round(perf_counter()-clock[0], 5), round(thread_time()-clock[1], 5)]


def towers(mode, seed):
    return [Tower(mode, d, seed+100*side) for side, d in enumerate((2, 1))]


def train(mode, seed, views, widths):
    clock = start()
    nets = towers(mode, seed)
    buffers = [[{k: np.zeros_like(v) for k, v in net.p.items()} for _ in range(2)] for net in nets]
    order = np.random.default_rng(seed + 7000)
    step = 0
    trace = []
    for epoch in range(EPOCHS):
        total = 0.
        for ix in np.array_split(order.permutation(N), (N+BATCH-1)//BATCH):
            value, grads = contrastive(*(net.forward(z[ix]) for net, z in zip(nets, views)))
            total += len(ix)*value
            step += 1
            for net, grad, state in zip(nets, grads, buffers):
                adam(net.p, net.backward(grad), *state, step, lr=.005)
        trace.append(round(total/N, 6))
    elapsed = timing(clock)
    params = sum(v.size for t in nets for v in t.p.values())
    xt, yt = [net.forward(x[N:]) for net, x in zip(nets, views)]
    result = evaluate(xt, yt, widths[N:])
    row = dict(params=params, seconds=elapsed, ce=[trace[0], trace[-1]], recall=pct(result))
    if nets[0].hx:
        row["down_pct"] = [round(float(net.stats[0]/(N*STEPS*H))*100, 6) for net in nets]
    if mode in ("hx", "attention"):
        row["reverse_force"] = pct(evaluate(xt, nets[1].forward(views[1][N:, ::-1]), widths[N:]))
    return row, result


def maps(x, y, ridge=.1):
    stats = []
    for matrix in (x, y):
        mu, sd = matrix.mean(0), matrix.std(0) + 1e-6
        z = (matrix-mu)/sd
        eye = np.eye(matrix.shape[1])
        L = np.linalg.cholesky(z.T @ z / len(z) + ridge*eye)
        w = np.linalg.solve(L, eye).T
        stats.append((mu, sd, w, z @ w))
    U, S, Vt = np.linalg.svd(stats[0][3].T @ stats[1][3] / len(x), full_matrices=False)
    heads = []
    for axis, (mu, sd, w, _) in zip((U, Vt.T), stats):
        proj = (w @ axis[:, :D]) / sd[:, None]
        heads.append((proj, -mu @ proj))
    return heads, float(S[:D].mean())


def encode(net, x, mode):
    if mode == "raw":
        return x.reshape(len(x), -1)
    if mode == "quadratic":
        return np.concatenate((x, abs(x), x*x), axis=-1).reshape(len(x), -1)
    net.forward(x)
    if "_time" in mode:
        # Retain the phase of the response in six disjoint temporal blocks.
        return net.tape[1][:, 1:].reshape(len(x), 6, STEPS//6, H).mean(2).reshape(len(x), -1)
    return net.hidden


def derange(groups, seed):
    rng = np.random.default_rng(1729 + seed)
    idx = np.empty(len(groups), int)
    for group in np.unique(groups):
        ids = rng.permutation(np.flatnonzero(groups == group))
        idx[ids] = np.roll(ids, 1)
    if (idx == np.arange(len(groups))).any() or not np.array_equal(groups[idx], groups):
        raise ValueError("invalid within-length shuffle")
    return idx


def direct(mode, seed, views, widths):
    clock = start()
    nets = [None, None] if mode in ("raw", "quadratic") else towers(mode.split("_")[0], seed)
    a, b = [encode(net, x[:N], mode) for net, x in zip(nets, views)]
    if mode.endswith("_wrong"):
        b = b[derange(widths[:N], seed)]
    heads, corr = maps(a, b)
    elapsed = timing(clock)
    test = [encode(net, x[N:], mode) @ w + bias for net, x, (w, bias) in zip(nets, views, heads)]
    result = evaluate(*test, widths[N:])
    return dict(fitted=sum(w.size+b.size for w,b in heads), train_corr=round(corr, 6),
                seconds=elapsed, recall=pct(result)), result


def run():
    views, widths, meta = data()
    setup = dict(numpy=np.__version__, scipy=scipy.__version__, seeds=SEEDS, epochs=EPOCHS,
                 max_batch=BATCH, steps=STEPS, width=H, embedding=D, ridge=.1,
                 time_fields="wall_s thread_s", retrieval_pct="global then same-width, xy->force then force->xy, R@1,5,10")
    out = dict(setup=setup, data=meta, rows=[])
    out["chance_pct"] = pct(evaluate(np.zeros((N, 1)), np.zeros((N, 1)), widths[N:]))
    scores = defaultdict(list)
    for seed in SEEDS:
        rng = np.random.default_rng(seed + 303)
        for method, modes, function in [("bp", BP, train), ("cca", CCA, direct)]:
            for mode in rng.permutation(modes).tolist():
                if mode in ("raw", "quadratic") and seed != SEEDS[0]:
                    continue
                row, matrix = function(mode, seed, views, widths)
                key = method + "/" + mode
                scores[key].append(matrix)
                out["rows"].append(dict(method=key, seed=seed, **row))
                print(key, seed, np.round(matrix.mean(0).reshape(2, 6).mean(1)*100, 3), row["seconds"], flush=True)
    if len({r["params"] for r in out["rows"] if r["method"].startswith("bp/")}) != 1:
        raise ValueError("BP parameter mismatch")
    out["paired_mR_pp"] = paired(scores)
    out["mean_pct"] = {k: pct(np.mean(v, axis=0)) for k, v in sorted(scores.items())}
    (HERE / "result.json").write_text(json.dumps(out, allow_nan=False, ensure_ascii=False, indent=1)+"\n")


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run()

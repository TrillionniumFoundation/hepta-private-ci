"""Public, ordered digits development study. GPU distance computation / CPU decisions."""
import argparse
import ctypes
from hashlib import sha256
import json
import math
import sys
from pathlib import Path
import time

import numpy as np

S = 32768
OFFSET = 1 << 22
NAMES = ("stop", "buy", "constant", "vote", "margin", "empirical", "pooled", "hierarchical")
MASKS = ("top", "bottom", "left", "checker")
DIGEST = "87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826"


def load_data():
    from sklearn.datasets import load_digits
    x, y = load_digits(return_X_y=True)
    if sha256(x.astype("u1").tobytes() + y.astype("u1").tobytes()).hexdigest() != DIGEST:
        raise ValueError("dataset bytes")
    return x.astype("int64"), y.astype("int64")


def votes(x, y, mask, torch):
    # Never pass a query label to the classifier. Exactly 800 exemplars.
    if y.shape != (800,):
        raise ValueError("exemplar labels")
    part = x[:, mask]
    if torch is None:
        base, query = part[:800], part[800:]
        dist = (query**2).sum(1)[:, None] + (base**2).sum(1)[None, :] - 2*query@base.T
        rank = dist*800 + np.arange(800)
        nn = np.argpartition(rank, 6, axis=1)[:, :7]
        return np.eye(10, dtype=np.int64)[y[nn]].sum(axis=1)
    g = torch.as_tensor(part, device="cuda", dtype=torch.float64)
    base, query = g[:800], g[800:]
    dist = (query**2).sum(1)[:, None] + (base**2).sum(1)[None, :] - 2*query@base.T
    rank = dist*800 + torch.arange(800, device="cuda")
    nn = torch.topk(rank, 7, largest=False).indices
    labels = torch.as_tensor(y, device="cuda", dtype=torch.int64)
    counts = torch.nn.functional.one_hot(labels[nn], 10).sum(dim=1)
    if not counts.is_cuda:
        raise RuntimeError("missing device classification")
    return counts.cpu().numpy()


def loss(v, labels):
    return ((v - 7*np.eye(10, dtype=np.int64)[labels])**2).sum(axis=-1)


class Fit:
    def __init__(self, library):
        self.entry = None
        self.calls = 0
        if library:
            self.entry = ctypes.CDLL(str(library.resolve(strict=True))).mem_credit_step
            self.entry.argtypes = [ctypes.c_uint64]*6
            self.entry.restype = ctypes.c_uint64

    def update(self, observations, prior=0, weight=0):
        n = int(observations.size)
        if not n:
            return prior
        total = int(observations.sum())*S
        signal = total-n*prior
        change = (abs(signal)+(n+weight-1)//2)//(n+weight)
        proposal = prior + (change if signal >= 0 else -change)
        if self.entry is not None:
            got = self.entry(OFFSET+prior, n, total+n*OFFSET, 0, weight, 2*OFFSET)-OFFSET
            self.calls += 1
            if got != proposal:
                raise ValueError((n, total, prior, weight, got, proposal))
            return got
        return proposal

    def actions(self, old_features, benefits, current_features, price):
        # Only the cheap features enter the current decision.
        top, margin = old_features
        query_vote, query_margin = current_features
        nviews, size = query_vote.shape
        gates = np.zeros((len(NAMES), nviews, size), dtype=bool)
        gates[1] = True
        for view in range(nviews):
            net = benefits[view]-price
            gates[2, view] = net.sum() > 0
            for idx, (train, query) in enumerate(((top, query_vote), (margin, query_margin)), 3):
                cutoff = max(range(-1, 8), key=lambda t: net[train[view] <= t].sum())
                gates[idx, view] = query[view] <= cutoff
            for count in range(1, 8):
                mask = top == count
                here = benefits[view, mask[view]]
                rest = mask.copy()
                rest[view] = False
                away = self.update(benefits[rest])
                table = (self.update(here), self.update(benefits[mask]), self.update(here, away, 16))
                gates[5:, view, query_vote[view] == count] = (np.array(table)[:, None] > price*S)
        return gates


def features(counts):
    order = np.sort(counts, axis=-1)
    return order[..., -1], order[..., -1] - order[..., -2]


def policies(fit, cheap, full_train, train_y, price):
    if full_train.shape[0] != 500 or train_y.shape != (500,):
        raise ValueError("fit split")
    old_loss = loss(cheap[:, :500], train_y)
    gain = old_loss-loss(full_train, train_y)
    val = fit.actions(features(cheap[:, :300]), gain[:, :300], features(cheap[:, 300:500]), price)
    risks = (val * (price-gain[:, 300:500])).sum(axis=(1, 2))
    selected = [int(np.argmin(risks[:6])), int(np.argmin(risks))]
    raw = fit.actions(features(cheap[:, :500]), gain, features(cheap[:, 500:]), price)
    return selected, np.concatenate([raw, raw[selected]], axis=0)


def score(selected, gates, partial, full, truth, price):
    risks = np.where(gates, loss(full, truth)+price, loss(partial, truth))
    paired = (risks[-2]-risks[-1])/98
    cluster = paired.mean(axis=0)
    mean = float(cluster.mean())
    se = float(cluster.std(ddof=1)/math.sqrt(len(truth)))
    views = paired.mean(axis=1)
    return {"price_units": price, "selection": [NAMES[i] for i in selected],
            "queries": gates.sum(axis=(1,2)).tolist(), "sum_loss_units": risks.sum(axis=(1,2)).tolist(),
            "mean_paid_loss": (risks.mean(axis=(1,2))/98).tolist(),
            "delta": mean, "paired_se": se, "view_delta": views.tolist(),
            "passes_at_this_price": bool(mean-1.96*se > 0 and min(views) >= 0),
            "per_image_four_view_sum_delta_units": (risks[-2]-risks[-1]).sum(axis=0).tolist(),
            "decision_sha256": sha256(gates.astype("u1").tobytes()).hexdigest()}


def run(torch=None, library=None):
    x, y = load_data()
    fit = Fit(library)
    row, col = np.indices((8, 8))
    masks = (row < 4, row >= 4, col < 4, (row+col)%2 == 0)
    cheap = np.stack([votes(x, y[:800], m.ravel(), torch) for m in masks])
    all_pixels = np.ones(64, dtype=bool)
    train = votes(x[:1300], y[:800], all_pixels, torch)
    choices = {c: policies(fit, cheap, train, y[800:1300], c) for c in (2, 7, 15, 32)}
    # Score all policies only after all purchases are determined.
    full = votes(np.concatenate([x[:800], x[1300:]]), y[:800], all_pixels, torch)
    result = {"dataset": DIGEST, "views": list(MASKS), "methods": list(NAMES)+["ordinary","expanded"],
              "votes_sha256": sha256(b"".join(a.astype("u1").tobytes() for a in (cheap,train,full))).hexdigest(),
              "images": len(full), "records": len(full)*len(masks),
              "results": [score(s, g, cheap[:, 500:], full, y[1300:], c) for c,(s,g) in choices.items()]}
    if library:
        result.update(native_checks=fit.calls, native_sha256=sha256(library.read_bytes()).hexdigest())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-check", type=Path)
    # The Colab adapter can repeat this script's absolute path as argv[1].
    argv = sys.argv[1:]
    if len(argv) == 1 and Path(argv[0]).resolve() == Path(__file__).resolve():
        argv = []
    args = parser.parse_args(argv)
    if args.local_check:
        print(json.dumps(run(library=args.local_check), separators=(",", ":")))
    else:
        import torch
        if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name():
            raise RuntimeError("T4 requested")
        torch.cuda.synchronize()
        start = time.perf_counter()
        result = run(torch)
        torch.cuda.synchronize()
        result.update(device=torch.cuda.get_device_name(), backend=torch.__version__,
                      elapsed_s=time.perf_counter()-start, peak_device_bytes=torch.cuda.max_memory_allocated())
        with open("views.json", "x", encoding="utf-8") as out:
            json.dump(result, out, allow_nan=False, sort_keys=True, separators=(",", ":"))
        print(json.dumps({k: result[k] for k in ("device", "elapsed_s", "peak_device_bytes")}))

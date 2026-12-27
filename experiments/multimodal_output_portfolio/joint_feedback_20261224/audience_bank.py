"""No actor contributes to the ridge predictions used to train that actor's policy."""
import json
import os
from pathlib import Path
import sys
import numpy as np
from audience_data import dates, read
from audience_utility import SPANS, check, distance, gram, project, target
from av_data import digest, dump, identity, weights
from dates_data import SIG
from dates_live import Content
from joint_dates_data import normalized, stats
from resource_opt import require


class Predictor(Content):
    def __init__(self, train, w, y):
        super().__init__(train.reshape(len(train), -1), w, y)
        self.size = train.shape[1]
        lookup = {}
        for bits, truth in zip(train[:, :, :27].argmax(2), y[:, :216], strict=True):
            key = tuple(bits)
            if key in lookup and not np.array_equal(lookup[key], truth):
                lookup[key] = None
            else:
                lookup[key] = truth
        self.lookup = {k: v for k, v in lookup.items() if v is not None}

    def __call__(self, raw):
        require(raw.shape[1:] == (self.size, 111), "prefix length")
        z = self.project(raw.reshape(len(raw), -1))
        p = project(self.base+(z-self.mu) @ self.coef)
        hard = p.copy()
        hits = np.zeros(len(raw), bool)
        for j, bits in enumerate(raw[:, :, :27].argmax(2)):
            val = self.lookup.get(tuple(bits))
            if val is not None:
                hard[j, :216] = val
                hits[j] = True
        return p, hard, hits


def forecasters(data):
    x, y, w = data["x"], target(data), weights(data["ids"])
    return w @ y, [Predictor(x[:, :t], w, y) for t in dates()]


def propose(source, x):
    prior, models = forecasters(source)
    a, b, flags = zip(*(obj(x[:, :t]) for t, obj in zip(dates(), models, strict=True)))
    base = np.broadcast_to(prior, (len(x), 378))
    return np.stack([*a, base], 1), np.stack([*b, base], 1), np.stack(flags, 1)


def heldout(train):
    ids = train["ids"]
    p = np.full((len(ids), 5, 378), np.nan)
    corrected = p.copy()
    matched = np.zeros((len(ids), 4), bool)
    seen = np.zeros(len(ids), bool)
    for who in np.array_split(list(dict.fromkeys(ids.tolist())), 7):
        ix = np.isin(ids, who)
        require(len(who) == 8 and not seen[ix].any(), "partition")
        seen[ix] = True
        sample = {k: v[~ix] for k, v in train.items()}
        p[ix], corrected[ix], matched[ix] = propose(sample, train["x"][ix])
    require(seen.all(), "out of fold")
    return p, corrected, matched


def history(p, scale, cuts=None):
    previous = p[:, 4]
    n = len(p)
    labels, cut = [], []
    current = np.zeros(n, int)
    for t in range(4):
        s = distance(p[:, t], previous, scale).sum(1)
        previous = p[:, t]
        if cuts is None:
            threshold = [float(np.median(s[current == i] if np.any(current == i) else s))
                         for i in range(2**t)]
        else:
            threshold = cuts[t]
        require(len(threshold) == 2**t, "thresholds")
        current = 2*current+(s > np.asarray(threshold)[current])
        labels.append(current)
        cut.append(threshold)
    return np.stack(labels, 1), cut


def environment(d, kind="lookup"):
    return dict(w=weights(d["ids"]), q=gram(d[kind], d["y"], d["scale"]),
                **{k: d["dist"] for k in SIG})


def binding(stage):
    return {k: digest(k) for k in sorted({"audience_data.py", "audience_bank.py", "AUDIENCE_FIT.md",
        "audience_utility.py", "dates_live.py", "joint_dates_data.py", "audience-train.json",
        f"audience-{stage}.json"} | ({"audience-train-bank.json"} if stage != "train" else set()))}


def prepare(root, stage):
    train = read(root, "train")
    panel = train if stage == "train" else read(root, stage)
    y = target(panel)
    w = weights(panel["ids"])
    if stage == "train":
        ridge, lookup, matched = heldout(panel)
        scale = np.array([4.*(w @ ((ridge[:, 4, l:r-6]-y[:, l:r-6])**2).mean(1))
                          for l, r in SPANS[1:]])
        norm = stats(panel["x"], w)
        dist, cuts = history(lookup, scale)
    else:
        ridge, lookup, matched = propose(train, panel["x"])
        table = load(root, "train")
        scale, norm = table["scale"], table["norm"]
        dist, cuts = history(lookup, scale, read_meta("train")["cuts"])
    check(ridge)
    check(lookup)
    require(scale.min() > 0. and np.array_equal(lookup[:, 4], ridge[:, 4])
            and np.array_equal(lookup[:, :, 216:], ridge[:, :, 216:]), "only ordered text")
    d = dict(ids=panel["ids"], x=normalized(panel["x"], norm), y=y, ridge=ridge, lookup=lookup,
             matched=matched, dist=dist, scale=scale, norm=norm)
    file = root/"audience"/(stage+"-bank.npz")
    np.savez(file, **d)
    return dict(stage=stage, data=identity(d), sources=binding(stage), rows=len(y),
                people=len(np.unique(panel["ids"])), scale=scale.tolist(),
                matched=matched.sum(0).tolist(), cuts=cuts if stage == "train" else None,
                counts=np.bincount(dist[:, 3], minlength=16).tolist())


def read_meta(stage):
    meta = json.loads(Path(f"audience-{stage}-bank.json").read_bytes())
    require(meta["sources"] == binding(stage), "feature construction")
    return meta


def load(root, stage):
    with np.load(root/"audience"/(stage+"-bank.npz"), allow_pickle=False) as z:
        data = dict(z)
    require(read_meta(stage)["data"] == identity(data), "feature archive")
    return data


if __name__ == "__main__":
    os.umask(0o077)
    stage = sys.argv[1]
    info = prepare(Path(os.environ["AV_CACHE"]), stage)
    dump(Path(f"audience-{stage}-bank.json"), info)
    print(info["rows"], info["matched"], info["counts"], info["scale"])

"""Edit new offers only. Never use a future point, a target or a recording identifier."""
from pathlib import Path
import json
import os
import time

import numpy as np
import torch

from audience_data import read, dates
from audience_utility import SPANS, check
from av_data import digest, dump
from ewt_blend import BODIES, mix
from ewt_count import propose, prior, code
from ewt_fit import Language, fingerprint
from ewt_score import corpus
from joint_dates import SEEDS
from resource_opt import require

ARMS = ("original", "count", "blend", "last", "mean", "joint", "all")
HOLDINGS = ("neural", "adaptive")


def shift(raw, center):
    brightness = raw[:, :, 27:91].mean((1, 2))
    movement = (raw[:, :, 95:]**2).mean((1, 2))
    return np.column_stack(((brightness-center)**2, movement))


def markers(x):
    result = []
    for end in dates():
        raw = x[:, :end]
        center = float(raw[:, :, 27:91].mean())
        levels = np.quantile(shift(raw, center), .99, axis=0, method="higher")
        result.append(dict(center=center, limits=levels.tolist()))
    return result


def encode(raw):
    letters = raw[:, :, :27]
    require(raw.shape[2] == 111 and raw.shape[1] in dates() and (letters.max(-1) == 1.).all()
            and (letters.sum(-1) == 1.).all() and np.isfinite(raw).all(), "one-hot input")
    return letters.argmax(-1)


def source():
    return {k: digest(k) for k in ("FALLBACK.md", "fallback_offer.py", "ewt-data.json", "ewt-fits.json",
      "ewt-blend.json", "ewt_count.py", "ewt_fit.py", "ewt_blend.py", "audience-train.json")}


class Forecaster:
    def __init__(self, train, ewt, data):
        self.train = data
        self.base = prior(data)
        self.cuts = markers(train)
        self.known = [np.unique(code(encode(train[:, :end]))) for end in dates()]
        self.models = {}
        fits = json.loads(Path("ewt-fits.json").read_bytes())
        rules = json.loads(Path("ewt-blend.json").read_bytes())
        require(all(digest(k) == v for r in (fits, rules) for k, v in r["sources"].items()), "forecasters")
        self.w = {k: np.array(v["weights"]) for k, v in rules["arms"].items()}
        for b in BODIES:
            for seed in SEEDS:
                name = f"{b}_log_{seed}"
                model = Language(b, seed)
                model.load_state_dict(torch.load(ewt/(name+".pt"), map_location="cpu", weights_only=True))
                require(fingerprint(model) == fits["models"][name]["final"] and
                        torch.equal(model.knots, Language(b, seed).knots) and
                        torch.equal(model.date, torch.eye(4, dtype=model.date.dtype)), "parameters")
                self.models[b, seed] = model.eval()

    @torch.inference_mode()
    def query(self, t, symbols):
        require(symbols.shape[1] == dates()[t], "clock")
        count = propose(self.train, symbols)
        result = dict(count=count)
        for (b, s), model in self.models.items():
            v = model(torch.as_tensor(symbols, dtype=torch.long)).softmax(-1)[:, -1].numpy()
            result[f"{b}_{s}"] = mix(self.w[b][t], self.base, count, v)
        return result


class Reader:
    def __init__(self, cache, b, seed):
        self.cuts = cache["cut"]
        self.keys = {}
        self.forecasts = {}
        self.known = {}
        for t in range(4):
            self.keys[t] = cache[f"keys{t}"]
            self.known[t] = cache[f"known{t}"]
            self.forecasts[t] = (cache[f"count{t}"], cache[f"{b}_{seed}_{t}"])

    def inspect(self, raw):
        t = dates().index(raw.shape[1])
        symbols = code(encode(raw))
        keys = self.keys[t]
        unknown = ~np.isin(symbols, self.known[t])
        ix = keys.searchsorted(symbols[unknown])
        require((ix < len(keys)).all() and np.array_equal(keys[ix], symbols[unknown]), "cache miss")
        center, a, b = self.cuts[t]
        picture, move = (shift(raw, center) > np.array([a, b])).T
        return t, unknown, ix, picture, move

    def edit(self, tag, raw, old, state=None):
        require(tag in ARMS and len(raw) == len(old), "arm")
        t, use, ix, image, motion = self.inspect(raw) if state is None else state
        proposal = old.copy()
        if tag in ("count", "blend", "joint", "all"):
            forecast = self.forecasts[t][int(tag != "count")]
            proposal[use, :216] = forecast[ix].reshape(len(ix), 216)
        if tag in ("last", "mean", "joint", "all"):
            if tag == "all":
                image = motion = np.ones(len(old), bool)
                proposal[:, 286:302] = np.tile(raw[:, -1, 91:95], (1, 4))
            proposal[image, 216:280] = raw[image, -1, 27:91]
            value = raw[motion, :, 95:]
            value = value[:, -1] if tag in ("last", "all") else value.mean(1)
            proposal[motion, 308:372] = np.tile(value, (1, 4))
        for _, r in SPANS[1:]:
            require(np.array_equal(old[:, r-6:r], proposal[:, r-6:r]), "votes")
        return proposal

    def trace(self, tag, x, c):
        z = np.stack([self.edit(tag, x[:, :end], c[:, i]) for i, end in enumerate(dates())], 1)
        check(z)
        return z


def build(root, dest):
    from rebalance_live import panel
    from rebalance_eval import CORPORA
    torch.set_num_threads(1)
    begun = time.monotonic()
    train = read(root, "train")["x"]
    model = Forecaster(train, dest, corpus()["train"])
    cache = dict(cut=np.array([[r["center"], *r["limits"]] for r in model.cuts]))
    data = [panel(root, part)[0] for part in CORPORA]
    records = []
    for t, last in enumerate(dates()):
        symbols = np.unique(np.vstack([encode(x[:, :last]) for x in data]), axis=0)
        ordered = code(symbols)
        seen = np.isin(ordered, model.known[t])
        require((np.diff(ordered) > 0).all() and (~seen).any(), "distinct prefixes")
        symbols = symbols[~seen]
        pred = model.query(t, symbols)
        # Recompute after discarding all other queries. This is the uncached path.
        trial = model.query(t, symbols[:1])
        err = max(float(abs(pred[k][:1]-trial[k]).max()) for k in trial)
        require(err < 1.e-12, "irrelevant queries")
        cache[f"keys{t}"], cache[f"known{t}"] = ordered[~seen], model.known[t]
        for k, v in pred.items():
            cache[k+str(t) if k == "count" else k+"_"+str(t)] = v
        records.append(dict(date=last, seen=int(seen.sum()), new=int((~seen).sum()), difference=err))
    file = dest/"offer.npz"
    np.savez(file, **cache)
    result = dict(seconds=time.monotonic()-begun, stages=records, markers=model.cuts, sources=source(),
                  cache=digest(file))
    print(dump(Path("fallback-offer.json"), result))


def load(dest):
    book = json.loads(Path("fallback-offer.json").read_bytes())
    path = dest/"offer.npz"
    require(digest(path) == book["cache"] and book["sources"] == source(), "lookup")
    with np.load(path, allow_pickle=False) as z:
        return dict(z)


if __name__ == "__main__":
    build(Path(os.environ["AV_CACHE"]), Path(os.environ["EWT_ROOT"]))

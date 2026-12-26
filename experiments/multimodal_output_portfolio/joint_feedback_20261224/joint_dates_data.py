"""Recreate the proposal bank privately, binding its geometry to the four-date study."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import numpy as np

from av_data import digest, dump, identity, load, weights
from dates_data import SUBSETS, generate, geometry, predict, test_data
from resource_opt import require


def stats(x, w):
    m = np.repeat(w/8, 8)
    a = x.reshape(-1, 111)
    center = m @ a
    sd = np.sqrt(m @ (a-center)**2)
    return np.stack([center, np.where(sd < 1.e-12, 1., sd)])


def normalized(x, params):
    return ((x-params[0])/params[1]).clip(-5., 5.)


def prepare(root):
    meta = json.loads(Path("dates-data.json").read_bytes())
    scales = np.array(json.loads(Path("av-training.json").read_bytes())["scale"])
    require(meta["code"] == digest("dates_data.py") and digest("av-training.json") == meta["panel"],
            "experts")
    folder = root/"joint-dates"
    folder.mkdir(mode=0o700, exist_ok=True)
    people, x, y = load(root, 0)
    params = stats(x, weights(people))
    norm = normalized(x, params)
    np.save(folder/"stats.npy", params, allow_pickle=False)
    rows = {}
    with ProcessPoolExecutor(max_workers=3) as pool:
        for subset in SUBSETS:
            p = np.full((len(people), 5, 171), np.nan)
            for ix, pred in pool.map(predict, generate(root, subset)):
                require(np.isnan(p[ix]).all(), "fold")
                p[ix] = pred
            with np.load(root/"dates"/(subset+".npz"), allow_pickle=False) as f:
                data = dict(f)
            require(identity(data) == meta["sets"][subset]["data"] and
                    np.array_equal(people, data["ids"]), "records")
            gap = float(abs(data["q"]-geometry(p, y, scales)).max())
            require(gap < 1.e-12, "expert match")
            archive = dict(x=norm, p=p, y=y)
            np.savez(folder/(subset+".npz"), **archive)
            rows[subset] = dict(archive=identity(archive), data=identity(data), gram_error=gap)
    return dict(parent=digest("dates-data.json"), source=digest(__file__), branches=rows,
                stats=digest(folder/"stats.npy"), scale=scales.tolist())


def training(root, meta):
    folder = root/"joint-dates"
    require(digest(__file__) == meta["source"] and digest("dates-data.json") == meta["parent"]
            and meta["stats"] == digest(folder/"stats.npy"), "data")
    for subset in SUBSETS:
        with np.load(folder/(subset+".npz"), allow_pickle=False) as z:
            obs = dict(z)
        with np.load(root/"dates"/(subset+".npz"), allow_pickle=False) as z:
            data = dict(z)
        d = meta["branches"][subset]
        require(d["archive"] == identity(obs) and d["data"] == identity(data), "bank")
        yield subset, data, obs


def testing(root, key, meta):
    from novel_eval import scenario
    folder = root/"joint-dates"
    require(meta["stats"] == digest(folder/"stats.npy") and meta["source"] == digest(__file__),
            "normalization")
    stats = np.load(folder/"stats.npy", allow_pickle=False)
    panel = json.loads(Path("novel-panel.json").read_bytes())
    lock = json.loads(Path("dates-data.json").read_bytes())
    subset, data, _, proposals, y = test_data(root, key, panel, lock)
    people, x, target = scenario(root, key, panel)
    require(np.array_equal(people, data["ids"]) and np.array_equal(target, y), "alignment")
    return subset, data, dict(x=normalized(x, stats), p=proposals, y=y)


if __name__ == "__main__":
    os.umask(0o077)
    result = prepare(Path(os.environ["AV_CACHE"]))
    print(dump(Path("joint-dates-data.json"), result))

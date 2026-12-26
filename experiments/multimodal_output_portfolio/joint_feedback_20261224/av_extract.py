"""Causal windows of licensed CREMA-D, with no media or individual records in git."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

import numpy as np
from clips import COMMIT, additional, assignments, pointers, verify
from media import DEFECTS, GROUPS
from resource_opt import require


def scripts(repo, codes):
    text = subprocess.check_output(["git", "-C", str(repo), "show", "HEAD:README.md"]).decode()
    lookup = {}
    for line, code in re.findall(r"^- (.+?) \(([A-Z]{3})\)\.?$", text, re.M):
        if code in codes:
            chars = [26 if c == " " else ord(c) - 97 for c in line.lower()
                     if "a" <= c <= "z" or c == " "]
            lookup[code] = np.eye(27)[chars]
    require(lookup.keys() == codes, "script table")
    return lookup


def decode(path):
    # Match the decoder of tools/hcsn/hx_strip_20261224/media.py before pooling.
    common = ["ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "1",
              "-i", str(path), "-filter_threads", "1"]
    video = subprocess.check_output(common + [
        "-map", "0:v:0", "-vf", "fps=20,crop=280:300:100:20,scale=32:32:flags=area",
        "-pix_fmt", "gray", "-f", "rawvideo", "-"], timeout=20)
    speech = subprocess.check_output(common + [
        "-map", "0:a:0", "-ar", "16000", "-ac", "1", "-f", "f32le", "-"], timeout=20)
    return np.frombuffer(video, dtype=np.uint8).reshape(-1, 32, 32), np.frombuffer(speech, "<f4")


def windows(c, v, y, n):
    x = v[:2*n].astype(float).reshape(n, 2, 32, 32) / 255
    still = x[:, 1].reshape(n, 8, 4, 8, 4).mean((2, 4))
    motion = abs(x[:, 0] - x[:, 1]).reshape(n, 4, 8, 4, 8).mean((2, 4))
    rms = np.sqrt((y[:1600*n].astype(float).reshape(n, 4, 400)**2).mean(2))
    sound = np.log1p(1000*rms.clip(0., 1.)) / np.log(1001.)
    return np.column_stack((c[:n], still.reshape(n, 64), sound, motion.reshape(n, 16)))


def record(c, v, y):
    if len(c) < 16 or len(v) < 24 or len(y) < 19200:
        return None
    w = windows(c, v, y, 12)
    for k in (4, 8):
        # Replace the suffix with different values, then remove it completely.
        cp, vp, yp = c.copy(), v.copy(), y.copy()
        cp[k:] = 1.
        vp[2*k:] = 255 - vp[2*k:]
        yp[1600*k:] = 0.
        req = windows(cp, vp, yp, 12)[:k]
        short = windows(c[:k], v[:2*k], y[:1600*k], k)
        require(np.array_equal(w[:k], req) and np.array_equal(w[:k], short), "suffix")
    target = np.r_[c[8:16].mean(0), w[11, 27:91], w[8:, 91:95].ravel(), w[8:, 95:].ravel()]
    require(w.shape == (12, 111) and target.shape == (171,) and
            np.isfinite(w).all() and w.min() >= 0 and w.max() <= 1.00000001, "feature")
    return w[:8], target


def extract(partial=False):
    root = Path(os.environ["AV_CACHE"])
    repo = os.environ["CREMA"]
    indexes = [pointers(repo, followup=f) for f in (False, True)]
    index = indexes[0] | indexes[1]
    rows = assignments() + additional()
    require(len(index) == len(rows) == 2064 and DEFECTS <= index.keys(), "source manifest")
    text = scripts(repo, {row[2] for row in rows})
    version = subprocess.check_output(["ffmpeg", "-version"]).decode().splitlines()[0]
    tag = sha256(Path(__file__).read_bytes() + version.encode() + COMMIT.encode()).hexdigest()
    cache = root / ("prefix-" + tag[:16])
    cache.mkdir(exist_ok=True)

    def prepare(pair):
        name, (split, who, script, label) = pair
        require(name == f"{who}_{script}_{label}_XX.flv", "source order")
        path = root / "files" / name
        if partial and not path.exists():
            return None
        require(verify(path, index[name]), "original")
        if name in DEFECTS:
            return "defect"
        scratch = cache / (index[name][0] + "-" + script + ".npz")
        if not scratch.exists():
            row = record(text[script], *decode(path))
            if row is None:
                return "short"
            tmp = scratch.with_suffix(".tmp.npz")
            np.savez(tmp, x=row[0], y=row[1])
            tmp.replace(scratch)
        with np.load(scratch, allow_pickle=False) as a:
            return a["x"], a["y"], GROUPS.index(split), who, script

    with ThreadPoolExecutor(max_workers=3) as pool:
        data = list(pool.map(prepare, zip(index, rows, strict=True)))
    ok = [r for r in data if isinstance(r, tuple)]
    if partial:
        return dict(ready=len(ok), pending=data.count(None), short=data.count("short"))
    require(data.count("defect") == 2 and len(ok) + data.count("short") == 2062, "count")
    panel = dict(zip(("x", "y", "group", "actor", "script"), map(np.stack, zip(*ok)), strict=True))
    group, actor, script = (panel[k] for k in ("group", "actor", "script"))
    actors = [set(actor[group == k]) for k in range(4)]
    require([len(a) for a in actors] == [56, 8, 27, 27] and actors[2] == actors[3] and
            len(set.union(*actors)) == 91, "exclusive actors")
    require(set(script[group == 2]) <= set(script[group == 0]) and
            not set(script[group == 3]) & set(script[group < 3]), "script transfer")
    np.savez(root / "prefix.npz", **panel)
    return dict(source=COMMIT, decoder=version, code=tag, originals=len(index),
                defects=2, short=data.count("short"), prefixes_checked=2*len(ok),
                people=list(map(len, actors)), rows=np.bincount(group).tolist(),
                shape={k: list(v.shape) for k, v in panel.items()},
                digests={k: sha256(v.tobytes()).hexdigest() for k, v in panel.items()})


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--partial", action="store_true")
    print(json.dumps(extract(parser.parse_args().partial), indent=2, allow_nan=False))

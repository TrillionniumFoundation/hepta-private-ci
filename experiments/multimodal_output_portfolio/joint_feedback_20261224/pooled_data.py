"""Build the anonymous scalar study from GRID CC BY 4.0. Never emit raw examples to the repo."""
import base64
import hashlib
import json
import lzma
import os
from pathlib import Path
import numpy as np
from av_data import digest, dump
from filtered_data import DATES, load
from resource_opt import require
from syntax_law import grammar


def indices(d):
    # One public grammar-state index for the observable 16 characters. The final word
    # and any letters beyond the target horizon are neither read nor encoded.
    g = grammar()
    result = np.empty(len(d["x"]), dtype=np.uint16)
    for i, (k, target, colors) in enumerate(zip(d["first"], d["text"], d["colors"], strict=True)):
        require(colors[-1].sum() == 1, "color")
        u = colors[-1].argmax()
        j = g.index[k][tuple(target)]
        candidates = np.flatnonzero(g.lookup[k][u].ravel() == j)
        require(len(candidates) > 0, "legal")
        result[i] = 4000*k+1000*u+candidates[0]
    return result


def words16(v):
    u = np.ascontiguousarray(v, dtype="<u2")
    return u.view(np.uint8).reshape(len(u), -1)


def quantize(d, positions):
    x = d["x"][positions][:, np.array(DATES)-1].astype(float)
    y = d["y"][positions].astype(float)
    a = np.column_stack((x[..., 27:91].mean(2), y[:, :64].mean(1)))
    b = np.column_stack((x[..., 91:95].mean(2), y[:, 64:80].mean(1)))
    c = np.column_stack((x[..., 95:111].mean(2), y[:, 80:].mean(1)))
    code = indices(d)[positions]
    return np.column_stack((words16(code), words16(np.rint(a*65535.)), np.rint(b*255.).astype(np.uint8),
                  np.rint(np.log1p(1000.*c)/np.log(1001.)*255.).astype(np.uint8)))


def sample(root, part, size, rng):
    require(part in ("train", "dev"), "no transfer data")
    d = load(root, part)
    order = np.concatenate([rng.choice(np.flatnonzero(d["ids"] == i), size=size, replace=False)
                           for i in np.unique(d["ids"])])
    rng.shuffle(order)
    return quantize(d, order)


def build(root):
    rng = np.random.default_rng(90271)
    raw = np.vstack((sample(root, "train", 384, rng), sample(root, "dev", 768, rng)))
    require(raw.shape == (10752, 22) and raw.dtype == np.uint8, "anonymous rows")
    data = raw.T.copy().tobytes()
    packed = base64.b64encode(lzma.compress(data, preset=6))
    require(lzma.decompress(base64.b64decode(packed)) == data, "storage")
    script = Path("pooled.py")
    target = root/"pooled_public.py"
    sources = ["POOLED.md", "pooled_data.py", "spoken-train-panel.json", "spoken-dev-panel.json",
               "filtered_data.py", "syntax_law.py", "syntax_data.py"]
    meta = dict(samples=[7680, 3072], array=hashlib.sha256(data).hexdigest(), bytes=len(packed))
    if script.is_file():
        sources.append(script.name)
        code = script.read_bytes()
        require(code.count(b"PUBLIC_NUMBERS = b''") == 1, "placeholder")
        code = code.replace(b"PUBLIC_NUMBERS = b''", b"PUBLIC_NUMBERS = b'"+packed+b"'")
        require(len(code) <= 256*1024, "size")
        target.write_bytes(code)
        meta.update(program=digest(target), length=len(code))
    return dict(sources={k: digest(k) for k in sources}, **meta)


if __name__ == "__main__":
    os.umask(0o077)
    record = build(Path(os.environ["GRID_ROOT"]))
    print(dump(Path("pooled-source.json"), record))

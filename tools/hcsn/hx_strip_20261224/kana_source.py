"""Read a pinned Kuzushiji-MNIST mirror and run the existing class-addition baselines."""

import argparse
from hashlib import sha256
import importlib.util
import io
import json
from pathlib import Path
import sys
from urllib.request import urlopen

import numpy as np

REV = "6b345bef535b98131f1d945d552906452d19b2f9"
DIGESTS = {
    "train": "e9eb80e7baa826bbe4bdc3f34302bd7a3ec4c9ef115f5b19472438b93f440842",
    "test": "6a0b2095400a7816350bb46b79425d822f37c0f16bad93cc7fefcfe793a8d472",
}


def read(root, name):
    from PIL import Image
    import pyarrow.parquet as pq

    p = root / (name + ".parquet")
    if not p.exists():
        url = f"https://huggingface.co/datasets/tanganke/kmnist/resolve/{REV}/kmnist/{name}-00000-of-00001.parquet"
        with urlopen(url, timeout=180) as stream:
            raw = stream.read(32 * 1024 * 1024)
        if sha256(raw).hexdigest() != DIGESTS[name]:
            raise ValueError("unexpected download")
        p.write_bytes(raw)
    if sha256(p.read_bytes()).hexdigest() != DIGESTS[name]:
        raise ValueError("unexpected input")
    data = pq.read_table(p)
    labels = np.asarray(data["label"], dtype=np.int64)

    def decode(v):
        with Image.open(io.BytesIO(v["bytes"])) as im:
            if im.size != (28, 28):
                raise ValueError("bad image")
            return np.array(im.convert("L"))

    frames = np.stack([decode(v) for v in data["image"].to_pylist()])
    n = {"train": 6000, "test": 1000}[name]
    if not np.array_equal(np.bincount(labels), np.full(10, n)):
        raise ValueError("unexpected class counts")
    return frames, labels


def images(root):
    root.mkdir(parents=True, exist_ok=True)
    x, y = read(root, "train")
    e, z = read(root, "test")
    v = np.zeros(len(x), dtype=bool)
    for c in range(10):
        v[np.flatnonzero(y == c)[:500]] = True
    return x[~v], y[~v], x[v], y[v], e, z


def inputs(module, root):
    spec = importlib.util.spec_from_file_location("source_kana", module)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.DOMAIN = "kana"
    data = images(root)
    m.DATA = [sha256(a.tobytes()).hexdigest() for a in data]
    print("source", m.DATA, file=sys.stderr, flush=True)
    return m, data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("module", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--inspect", action="store_true")
    args = parser.parse_args()
    m, data = inputs(args.module, args.root)
    if not args.inspect:
        from rehearsal import rehearse

        print(json.dumps(rehearse(m, lambda: data, False), separators=(",", ":"), allow_nan=False))

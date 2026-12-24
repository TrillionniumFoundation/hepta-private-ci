"""Decode the new intensity panel with the first-stage extractor and verify all files."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

import numpy as np
import torch

from clips import intensities, pointers, verify
import media


def root():
    return Path(os.environ["AV_CACHE"])


def prepare():
    index = pointers(os.environ["CREMA"], intensity=True)
    manifest = sha256()
    for name, (digest, length) in index.items():
        manifest.update(name.encode() + b"\0" + bytes.fromhex(digest))

    def extract(name):
        path = root() / "files" / name
        if not verify(path, index[name]):
            raise ValueError("missing or different file " + name)
        a, _, v, l = media.decode(path)
        return a, v, l

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(extract, index))
    audio, motion, length = map(np.stack, zip(*rows))
    actors = np.array([u for u, _, _ in intensities()])
    assert actors.size == 405 and np.unique(actors).size == 27
    assert np.isfinite(audio).all() and np.isfinite(motion).all()
    arrays = dict(audio=audio.astype("f4"), motion=motion.astype("f4"), length=length, actor=actors)
    record = dict(
        commit=media.COMMIT,
        manifest=manifest.hexdigest(),
        inputs=len(rows),
        actors=len(np.unique(actors)),
        bytes=sum(v[1] for v in index.values()),
        decoder=sha256(Path(media.__file__).read_bytes()).hexdigest()[:16],
        ffmpeg=subprocess.check_output(["ffmpeg", "-version"]).decode().splitlines()[0],
        audio_seconds=float(length[:, 1].sum() / 16000),
        frames=int(length[:, 0].sum()),
        digests={k: sha256(v.tobytes()).hexdigest() for k, v in arrays.items()},
    )
    np.savez(root() / "intensity.npz", **arrays)
    return record


def load(u):
    info = json.loads(Path(__file__).with_name("intensity_data.json").read_text())
    with np.load(root() / "intensity.npz", allow_pickle=False) as f, np.load(
        root() / "panel.npz", allow_pickle=False
    ) as ref:
        assert set(f) == set(info["digests"])
        for k, d in info["digests"].items():
            if sha256(f[k].tobytes()).hexdigest() != d:
                raise ValueError(k)
        assert np.array_equal(f["actor"], u.numpy().repeat(15))
        z = []
        for k in ["audio", "motion"]:
            train = torch.from_numpy(ref[k][ref["group"] == 0]).double()
            # Use the same reduction order as the original single-query preprocessing.
            sd = train.std((0, 1), correction=0)
            mean = train.mean((0, 1))
            kept = sd > 1e-6
            a = ((torch.from_numpy(f[k]) - mean) / sd.clamp_min(1e-6)).clamp(-5, 5) * kept
            a = a * (34 / int(kept.sum())) ** 0.5
            z.append(a.float().unflatten(0, (-1, 3)))
    return z, info["manifest"]


if __name__ == "__main__":
    print(json.dumps(prepare(), indent=2, allow_nan=False))

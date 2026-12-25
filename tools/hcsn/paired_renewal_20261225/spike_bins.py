"""Bin the SHD timestamps with a fixed physical clock. Speaker IDs only define splits."""

import gzip
import shutil
import tempfile
import hashlib
import json
from pathlib import Path
import sys

import h5py
import numpy as np

ARCHIVES = {
    "train": "e95bdc00c03c36537ff587d85d14efeee14a01b3846e14a70defc7e8a14e387c",
    "test": "bfd3d30d08a1eab1e9549f1b7f08d36044f38efa260f32241bafdf6e42bd2326",
}


def extract(root):
    summary = {}
    features = {}
    for name, digest in ARCHIVES.items():
        path = root / ("shd_" + name + ".h5.gz")
        with path.open("rb") as archive:
            if hashlib.file_digest(archive, "sha256").hexdigest() != digest:
                raise ValueError("SHD archive mismatch")
        with tempfile.NamedTemporaryFile(dir=root) as temp, gzip.open(path, "rb") as g:
            shutil.copyfileobj(g, temp, length=1 << 20)
            temp.flush()
            with h5py.File(temp.name, "r") as data:
                label = data["labels"][:].astype(np.int64)
                speaker = data["extra/speaker"][:].astype(np.int64)
                counts = np.zeros((len(label), 16, 70), dtype=np.int32)
                latest = 0.0
                for start in range(0, len(label), 256):
                    batch = slice(start, start + 256)
                    for j, (t, u) in enumerate(
                        zip(
                            data["spikes/times"][batch],
                            data["spikes/units"][batch],
                            strict=True,
                        )
                    ):
                        if not (
                            len(t) == len(u)
                            and t.min() >= 0
                            and t.max() < 1.6
                            and u.min() >= 0
                            and u.max() < 700
                        ):
                            raise ValueError("event outside fixed observation range")
                        latest = max(latest, float(t.max()))
                        frame = (t.astype(float) * 10).astype(np.int64)
                        keys = 70 * frame + (u.astype(np.int64) // 10)
                        counts[start + j] = np.bincount(
                            keys, minlength=16 * 70
                        ).reshape(16, 70)
                summary[name] = dict(
                    samples=len(label),
                    events=int(counts.sum()),
                    latest=latest,
                    archive_sha256=digest,
                    count_sha256=hashlib.sha256(counts.tobytes()).hexdigest(),
                    labels_sha256=hashlib.sha256(label.tobytes()).hexdigest(),
                    speaker_sha256=hashlib.sha256(speaker.tobytes()).hexdigest(),
                )
                features[name + "_x"] = counts
                features[name + "_y"] = label
                features[name + "_speaker"] = speaker
    np.savez(root / "bins.npz", **features)
    return summary


if __name__ == "__main__":
    print(json.dumps(extract(Path(sys.argv[1])), indent=2, allow_nan=False))

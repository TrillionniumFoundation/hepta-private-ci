"""UCI HAR windows, following the existing subject split, processed with fit-only moments."""

import hashlib
import io
import urllib.request
import zipfile

import numpy as np
import torch

URL = "https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip"
ARCHIVE = "c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031"


def frame_features(windows):
    a = np.asarray(windows, dtype=np.float64)
    if a.ndim != 3 or a.shape[1:] != (128, 6) or not len(a) or not np.isfinite(a).all():
        raise ValueError("expected finite N x 128 x 6 recordings")
    a = a.reshape(len(a), 8, 16, 6)
    return np.concatenate((a.mean(2), np.log(a.std(2) + 0.00001)), -1)


def raw_windows(raw=None):
    if raw is None:
        with urllib.request.urlopen(URL, timeout=90) as f:
            raw = f.read(70000000)
    if hashlib.sha256(raw).hexdigest() != ARCHIVE:
        raise ValueError("UCI HAR source mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as outer:
        source = outer.read("UCI HAR Dataset.zip")

    def read(split):
        def arr(field):
            name = f"UCI HAR Dataset/{split}/{field}_{split}.txt"
            return np.fromstring(z.read(name).decode("ascii"), sep=" ")

        who, y = arr("subject").astype(np.int64), arr("y").astype(np.int64) - 1
        a = np.stack(
            [
                arr(f"Inertial Signals/{sensor}_{axis}").reshape(len(y), 8, 16)
                for sensor in ("total_acc", "body_gyro")
                for axis in "xyz"
            ],
            -1,
        )
        return a.reshape(len(y), 128, 6), y, who

    with zipfile.ZipFile(io.BytesIO(source)) as z:
        x, y, who = read("train")
        t, labels, people = read("test")
    val = np.isin(who, [1, 3, 5])
    if (len(x), len(t)) != (7352, 2947) or set(who) & set(people):
        raise ValueError("partition")
    return (x, y, who), (t, labels, people), val


def moments(train_features):
    return train_features.mean((0, 1)), train_features.std((0, 1))


def data(device, raw=None):
    (train, y, _), (test, labels, people), val = raw_windows(raw)
    x, t = frame_features(train), frame_features(test)
    center, std = moments(x[~val])

    def batch(a, b):
        return (
            torch.as_tensor((a - center) / std, dtype=torch.float32, device=device),
            torch.as_tensor(b, device=device),
        )

    return batch(x[~val], y[~val]), batch(x[val], y[val]), batch(t, labels), people

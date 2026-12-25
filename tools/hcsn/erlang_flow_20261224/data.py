"""Three independent sequence tasks, plus optional cross-speaker splits."""
from pathlib import Path
import hashlib

import numpy as np
from scipy.io import wavfile
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
import torch


def audio_bank(root):
    rows, labels, people = [], [], []
    digest = hashlib.sha256()
    files = sorted((Path(root) / "recordings").glob("*.wav"))
    if len(files) != 3000:
        raise ValueError("expected the 3000 FSDD recordings at 26eb9aaf")
    mel = 2595*np.log10(1 + np.fft.rfftfreq(256, 1/8000)/700)
    bands = np.linspace(0, mel.max(), 26)
    filters = np.maximum(1 - abs(mel[:, None]-bands[1:-1]) / bands[1], 0.)
    for path in files:
        digit, speaker, _ = path.stem.split("_")
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
        rate, x = wavfile.read(path)
        if rate != 8000 or x.ndim != 1 or x.dtype != np.int16:
            raise ValueError(path.name)
        x = x.astype(float) / 32768
        frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, 100), 200)[::80]
        energy = abs(np.fft.rfft(frames*np.hanning(200), 256))**2 @ filters
        log_bands = np.log(energy + 1e-7)
        pooled = np.array([g.mean(0) for g in np.array_split(log_bands, 8)])
        rows.append(pooled - pooled.mean())
        labels.append(int(digit))
        people.append(speaker)
    _, ids = np.unique(people, return_inverse=True)
    if not np.array_equal(np.bincount(ids), np.full(6,500)):
        raise ValueError("unexpected speaker groups")
    return np.array(rows), np.array(labels), ids, digest.hexdigest()


def tensors(x, y, parts):
    fit = x[parts[0]]
    x = (x-fit.mean((0,1))) / np.maximum(fit.std((0,1)), 1e-4)
    return [(torch.as_tensor(x[idx], dtype=torch.float32),
             torch.as_tensor(y[idx], dtype=torch.long)) for idx in parts]


def split(task, fold, audio=None):
    if task == "pen":
        a = np.load(Path(__file__).resolve().parent.parent / "fixed_upper_pilot_20261222/data/DATA.npz")
        x = np.concatenate((a["fit_x"], a["development_x"]))
        y = np.concatenate((a["fit_y"], a["development_y"]))
        # Hold 32 fit rows out for model selection. Development was exposed by earlier work.
        fit, val = train_test_split(np.arange(128), test_size=32, random_state=fold, stratify=y[:128])
        return tensors(x, y, [fit, val, np.arange(128,len(x))])
    if task == "digits":
        ds = load_digits()
        fit, rest = train_test_split(np.arange(len(ds.target)),test_size=0.4,random_state=fold,
                                     stratify=ds.target)
        val, test = train_test_split(rest, test_size=0.5, random_state=fold,
                                     stratify=ds.target[rest])
        return tensors(ds.images, ds.target, [fit,val,test])
    if task == "audio":
        x, y, groups = audio[:3]
        test, val = fold, (fold+1)%6
        return tensors(x, y, [(groups != test)&(groups != val),groups == val,groups == test])
    raise ValueError(task)

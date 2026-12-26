"""Sentence-level features from authentic SHD timestamps, independent of query order."""

from pathlib import Path
import gzip, hashlib, json, shutil, sys, tempfile
import numpy as np
import h5py
from spike_bins import ARCHIVES
from vocab_model import timer
from relation_data import sha

N = 4096
FREQ = np.fft.rfftfreq(N, 1e-3)
SELECT = (FREQ >= 60) & (FREQ <= 450)
GROUP = ((FREQ[SELECT] - 60) // 4).astype(int)
BINS = np.r_[0, np.where(GROUP[1:] > GROUP[:-1])[0] + 1]
assert len(BINS) == 98 and np.unique(GROUP).size == 98


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-18)


def features(times, units):
    t = times.astype(np.float64)
    channel = units.astype(np.int64)
    assert 0 < len(t) == len(channel) and 0 <= t.min() <= t.max() < 1.6
    assert 0 <= channel.min() <= channel.max() < 700
    hist = np.bincount(channel, minlength=700)
    idx = (channel // 100) * 1600 + (t * 1000).astype(np.int64)
    band = np.bincount(idx, minlength=7 * 1600).reshape(7, 1600)
    whole = band.sum(axis=0, keepdims=True)
    assert np.array_equal(
        whole[0], np.bincount((t * 1000).astype(np.int64), minlength=1600)
    )
    assert hist.sum() == band.sum() == whole.sum() == len(times)
    assert np.array_equal(hist.reshape(7, 100).sum(1), band.sum(1))
    v = np.concatenate([whole, band], axis=0).astype(float)
    power = np.abs(np.fft.rfft(v, n=N, axis=1)) ** 2
    amp = np.sqrt(np.add.reduceat(power[:, SELECT], BINS, axis=1))
    ac = np.fft.irfft(power, n=N, axis=1)[:, :25]
    assert np.allclose(ac[:, 0], (v * v).sum(1), rtol=1e-10, atol=1e-9)
    corr = ac[:, 1:] / np.maximum(ac[:, :1], 1.0)
    assert (corr >= -1e-9).all() and (corr <= 1 + 1e-9).all()
    # Unit-block mass, no weighting by event count across different speakers.
    periodic = unit(np.concatenate((unit(amp).ravel(), unit(corr).ravel())))
    return hist, periodic, v


def run(root, out):
    out.mkdir(exist_ok=True)
    counts = np.load(root / "mass.npz", allow_pickle=False)
    fixed = {
        k: sha(k) for k in ("voice_events.py", "VOICE_PLAN.md", "../spike_bins.py")
    }
    for name, digest in ARCHIVES.items():
        p = root / f"shd_{name}.h5.gz"
        with p.open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == digest
        dest = out / (name + ".npz")
        if dest.exists():
            with np.load(dest, allow_pickle=False) as data:
                assert (
                    json.loads(str(data["sources"])) == fixed
                    and str(data["pin"]) == digest
                )
            continue
        clock = {}
        with tempfile.NamedTemporaryFile(dir=out) as tmp:
            with timer(clock, "decompress"), gzip.open(p, "rb") as raw:
                shutil.copyfileobj(raw, tmp, length=1 << 20)
                tmp.flush()
            with timer(clock, "features"), h5py.File(tmp.name, "r") as f:
                y = f["labels"][:].astype(np.int64)
                sp = f["extra/speaker"][:].astype(np.int64)
                assert np.array_equal(y, counts[name + "_y"]) and np.array_equal(
                    sp, counts[name + "_speaker"]
                )
                h = np.empty((len(sp), 700), dtype="<i4")
                a = np.empty((len(sp), len(BINS) * 8 + 24 * 8), dtype="<f4")
                for start in range(0, len(sp), 128):
                    sl = slice(start, start + 128)
                    for j, (t, u) in enumerate(
                        zip(f["spikes/times"][sl], f["spikes/units"][sl], strict=True)
                    ):
                        hist, period, x = features(t, u)
                        if j == 0:
                            assert np.array_equal(period, features(t[::-1], u[::-1])[1])
                            for lag in (1, 6, 11, 24):
                                fft = np.fft.rfft(x, n=N, axis=1)
                                ac = np.fft.irfft(np.abs(fft) ** 2, n=N, axis=1)
                                assert np.allclose(
                                    ac[:, lag],
                                    (x[:, lag:] * x[:, :-lag]).sum(1),
                                    atol=1e-8,
                                )
                        h[start + j] = hist
                        a[start + j] = period
                    if start % 1024 == 0:
                        print(name, start, flush=True)
                assert (
                    np.isfinite(a).all()
                    and (np.abs(np.linalg.norm(a, axis=1) - 1) < 1e-5).all()
                )
                assert (
                    np.max(
                        np.abs(
                            h.reshape(len(h), 70, 10).sum(-1)
                            - counts[name + "_x"].sum(1)
                        )
                    )
                    < 1e-8
                )
        tmpname = dest.with_suffix(".tmp.npz")
        np.savez(
            tmpname,
            hist=h,
            period=a,
            who=sp,
            y=y,
            pin=digest,
            times=json.dumps(clock),
            sources=json.dumps(fixed),
        )
        tmpname.replace(dest)
        print(name, len(h), int(h.sum()), clock, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))

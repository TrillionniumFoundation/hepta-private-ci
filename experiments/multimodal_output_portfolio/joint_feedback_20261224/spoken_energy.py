"""Causal 25 kHz to 16 kHz resampling of existing speech and aggregate window features only."""
from pathlib import Path
from zipfile import ZipFile
import io
import os
import re
import wave

import numpy as np
from scipy.signal import firwin, upfirdn
from av_data import identity, digest, dump
from resource_opt import require
from spoken_source import get, references

# A symmetric kernel applied with its full positive delay. No samples to the right of the cut.
KERNEL = 16.*firwin(501, 1./25., window=("kaiser", 5.))
HANN = np.hanning(400)


def features(x, n=12):
    require(x.shape[-1] >= 2500*n and x.dtype == np.dtype("<i2"), "PCM")
    v = upfirdn(KERNEL, x[..., :2500*n].astype(float)/32768., up=16, down=25, axis=-1)
    frame = v[..., :1600*n].reshape(*x.shape[:-1], n, 4, 400)
    rms = (frame**2).mean(-1)**.5
    energy = np.log1p(1000*rms.clip(0., 1.))/np.log(1001.)
    # Sixteen contiguous frequency bins for possible later fits. None enter the frozen 111 inputs.
    power = abs(np.fft.rfft(frame*HANN, n=512, axis=-1)[..., 1:])**2
    band = np.log1p(power.reshape(*energy.shape, 16, 16).mean(-1))
    return energy, band.astype(np.float32)


def read(source):
    with wave.open(io.BytesIO(source), "rb") as w:
        require(w.getframerate() == 25000 and w.getnchannels() == 1 and w.getsampwidth() == 2
                and w.getcomptype() == "NONE", "published 25k speech")
        count = w.getnframes()
        pcm = np.frombuffer(w.readframes(count), dtype="<i2")
    require(len(pcm) == count, "truncated speech")
    return pcm



def clocks(root, refs, roster):
    from spoken_text import alignment
    from rav_reader import verify
    file = root/"alignments.zip"
    verify(file, *refs["alignments.zip"])
    book = {i: {} for i in range(1, 35)}
    with ZipFile(file) as z:
        for info in z.infolist():
            m = re.fullmatch(r"alignments/s([0-9]{1,2})/([a-z0-9]{6})[.]align", info.filename)
            if not m:
                continue
            k, name = int(m[1]), m[2]
            raw = z.read(info)
            alignment(name, raw)
            rows = raw.splitlines()
            a, b = int(rows[0].split()[1]), int(rows[-1].split()[0])
            require(250 <= a < b and b+250 < 75000 and name not in book[k], "word extent")
            book[k][name] = (a-250, b+250)
    permutation = {}
    for i, names in roster.items():
        candidates = [j for j, b in book.items() if b.keys() == names.keys()]
        require(len(candidates) == 1 and len(names) == 1000, "unique set")
        permutation[i] = candidates[0]
    require(set(permutation.values()) == set(roster), "one-to-one")
    return permutation, book


def timed(items, ticks, n):
    # Only *observed* samples are copied into the analysis buffer. Any feature whose
    # finite filter support could touch a missing sample is marked unavailable.
    size = 2500*n
    signal = np.zeros((len(items), size), dtype="<i2")
    bounds = np.zeros((len(items), 2), dtype=int)
    for j, (x, (start, last)) in enumerate(zip(items, ticks, strict=True)):
        right = min(last+1, size)
        if start < right:
            signal[j, start:right] = x[:right-start]
        bounds[j] = start, right
    begin = np.arange(n*4)*625
    valid = ((begin[None] >= bounds[:, :1]+32) & (begin[None]+625 <= bounds[:, 1:])).reshape(-1, n, 4)
    energy, band = features(signal, n)
    energy[~valid] = 0.
    band[~valid] = 0.
    return energy, band, valid


def block(names, data, clock, link, folder, i, ref):
    ticks = [clock[k] for k in names]
    require(all(len(x) == b-a+1 for x, (a, b) in zip(data, ticks)), "excerpt length")
    batches = [timed(data[a:a+32], ticks[a:a+32], 12) for a in range(0, len(names), 32)]
    ene, band, valid = (np.concatenate(z) for z in zip(*batches))
    require(np.isfinite(ene).all() and np.isfinite(band).all(), "energy")
    for t in (4, 5, 6, 8):
        visible = [(a, min(t*2500-1, b)) for a, b in ticks[::32]]
        values = [x[:max(0, b+1-a)] for x, (a, b) in zip(data[::32], visible)]
        cells = timed(values, visible, t)
        require(all(np.array_equal(v, w[::32, :t]) for v, w in zip(cells, (ene, band, valid))), "cut")
    ok = valid[:, 8:].all((1, 2))
    pack = dict(names=np.array(names), alignment=np.array(link), clean=ok, valid=valid,
                length=np.array(list(map(len, data))), energy=ene, band=band)
    dst = folder/f"speech-{i:02}.npz"
    np.savez_compressed(dst, **pack, source=digest(__file__), ref=ref, arrays=identity(pack))
    check = load(folder, i, ref)
    require(all(np.array_equal(check[k], v) for k, v in pack.items()), "record integrity")
    return dict(samples=len(names), eligible=int(ok.sum()), unavailable=int((~ok).sum()),
                absent_input=int((~valid[:, :8]).sum()), total_input=32*len(names),
                min=int(pack["length"].min()), max=int(pack["length"].max()), checks=len(values)*4)


def load(root, i, ref):
    with np.load(root/f"speech-{i:02}.npz", allow_pickle=False) as z:
        p = {k: z[k] for k in ("names", "alignment", "clean", "valid", "length", "energy", "band")}
        require(str(z["arrays"]) == identity(p) and str(z["source"]) == digest(__file__)
                and str(z["ref"]) == ref, "audio pin")
    return p


def run(root, folder):
    refs = references(root)
    key = "audio_25k.zip"
    ref = refs[key][1]
    file = get(folder, key, refs)
    stats = []
    with ZipFile(file) as z:
        people = {i: {} for i in range(1, 35)}
        for member in z.infolist():
            found = re.fullmatch(r"audio_25k/s([0-9]{1,2})/([a-z0-9]{6})[.]wav", member.filename)
            if not found:
                continue
            i, label = int(found[1]), found[2]
            require(label not in people[i] and 0 < member.file_size <= (1 << 20), "audio file")
            people[i][label] = member
        perm, book = clocks(root, refs, people)
        print("mapped", len(perm), sum(k != v for k, v in perm.items()), flush=True)
        for i, lookup in people.items():
            names = sorted(lookup)
            data = [read(z.read(lookup[k])) for k in names]
            r = block(names, data, book[perm[i]], perm[i], root, i, ref)
            print("GRID speech", i, r, flush=True)
            stats.append(r)
    return dict(source=digest(__file__), archive=refs[key], delay_seconds=250./(25000.*16),
                displacement=sum(k != v for k, v in perm.items()), timing=digest("SPOKEN_TIMING.md"),
                speakers=len(stats), minimum=min(v["min"] for v in stats), maximum=max(v["max"] for v in stats),
                totals={k: sum(v[k] for v in stats) for k in
                ("samples", "eligible", "unavailable", "absent_input", "total_input", "checks")})


if __name__ == "__main__":
    os.umask(0o077)
    root = Path(os.environ["GRID_ROOT"])
    out = run(root, Path(os.environ.get("GRID_AUDIO", root)))
    print(dump(Path("spoken-energy.json"), out))

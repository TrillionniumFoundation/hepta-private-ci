"""Keep GRID video speaker ids, bind audio/alignments by sentence, audit signal agreement."""

import argparse
import io
import json
import os
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import correlate, resample_poly

import catalogue as c


def directory(home):
    data = json.loads((home / "record.json").read_text())
    (r,) = [t for t in data["files"] if t["key"] == "audio_25k.zip"]
    total = r["size"]
    url = r["links"]["self"]
    if url != f"{c.BASE}/files/audio_25k.zip/content":
        raise ValueError("audio source")
    start = total - 8388608
    tail = home / "audio_25k.tail"
    if not tail.exists():
        with tail.open("xb") as out:
            out.write(c.get(url, (start, total, total)))
    with zipfile.ZipFile(io.BytesIO(tail.read_bytes())) as z:
        audio = {}
        for e in z.infolist():
            if e.filename.startswith("audio_25k/s") and e.filename.endswith(".wav"):
                key = Path(e.filename).stem.lower()
                if key in audio or not 0 < e.file_size <= 256000:
                    raise ValueError("audio names")
                e.header_offset += start
                audio[key] = e
    return url, total, audio


def catalog(home, audio):
    import hashlib

    doc = json.loads((home / "record.json").read_text())
    (d,) = [e for e in doc["files"] if e["key"] == "alignments.zip"]
    f = home / "alignments.zip"
    if not f.exists():
        import urllib.request

        url = d["links"]["self"]
        if url != f"{c.BASE}/files/alignments.zip/content":
            raise ValueError("alignment source")
        with urllib.request.urlopen(url, timeout=100) as r:
            buf = r.read(d["size"] + 1)
        if len(buf) != d["size"]:
            raise ValueError("partial download")
        with f.open("xb") as out:
            out.write(buf)
    if "md5:" + hashlib.md5(f.read_bytes()).hexdigest() != d["checksum"]:
        raise ValueError("archive checksum")
    align = defaultdict(set)
    with zipfile.ZipFile(f) as z:
        for t in z.namelist():
            if t.startswith("alignments/s") and t.endswith(".align"):
                p = Path(t)
                align[int(p.parent.name[1:])].add(p.stem.lower())
        mapping = {}
        seen = set()
        endings = []
        for n in c.ACTORS:
            keys = set(c.members(home, n))
            if len(keys) != 1000 or seen & keys:
                raise ArithmeticError("overlap")
            seen.update(keys)
            if not all(Path(audio[t].filename).parent.name == f"s{n}" for t in keys):
                raise ArithmeticError("audio mismatch")
            (m,) = [k for k, v in align.items() if keys == v]
            mapping[n] = m
            if n not in c.GROUPS["train"]:
                continue
            for group in c.selected(home, n):
                for it in group:
                    key = Path(it.filename).stem.lower()
                    raw = z.read(f"alignments/s{m}/{key}.align")
                    lines = [
                        r.split()
                        for r in raw.decode().splitlines()
                        if len(r.split()) == 3 and r.split()[-1] not in ("sil", "sp")
                    ]
                    if not (
                        len(lines) >= 2
                        and lines[0][-1][0] == key[0]
                        and lines[1][-1][0] == key[1]
                    ):
                        raise ValueError("training text mismatch")
                    endings.append(
                        [[int(s) / 25000 for s in row[:2]] for row in lines[:2]]
                    )
    return mapping, np.quantile(np.array(endings), [0.05, 0.5, 0.95], axis=0).tolist()


def prepare(home):
    url, total, audio = directory(home)
    mapping, train = catalog(home, audio)
    print("map", mapping, train, flush=True)
    for n in c.ACTORS:
        f = home / f"match-{n}.wav"
        e = audio[Path(c.selected(home, n)[0][0].filename).stem.lower()]
        if f.exists():
            if c.zlib.crc32(f.read_bytes()) != e.CRC:
                raise ValueError("stale")
            continue
        a, b = c.span(e)
        raw = c.extract(c.get(url, (a, min(b, total), total)), a, e)
        with f.open("xb") as out:
            out.write(raw)
        print(n, len(raw), flush=True)


def correlate_all(home, work):
    values = []
    for n in c.ACTORS:
        f = home / f"match-{n}.wav"
        batch = work / f"speaker{n:02d}" / "batch00.npz"
        if not (f.exists() and batch.exists()):
            continue
        rate, s = wavfile.read(f)
        with np.load(batch) as d:
            y = d["wav"][0].astype(float).reshape(-1)
        if rate != 25000 or s.ndim != 1:
            raise ValueError("format")
        x = resample_poly(s.astype(float), 8, 25)[: len(y)]
        size = min(len(x), len(y))
        x = x[:size] - x[:size].mean()
        y = y[:size] - y[:size].mean()
        r = correlate(x, y, method="fft") / (np.linalg.norm(x) * np.linalg.norm(y))
        j = int(np.argmax(np.abs(r)))
        values.append((n, j - size + 1, float(r[j])))
    return values


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("home", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--prepare", action="store_true")
    a = parser.parse_args()
    os.umask(0o077)
    if a.prepare:
        prepare(a.home)
    print(correlate_all(a.home, a.work))

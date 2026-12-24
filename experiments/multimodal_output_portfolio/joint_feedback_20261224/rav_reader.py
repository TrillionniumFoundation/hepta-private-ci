"""External AV speech benchmarks. Keep material outside the repository and discard verified archives."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import md5, sha256
from itertools import product
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import numpy as np

from av_data import identity, digest, dump
from av_extract import record
from resource_opt import require

SOURCE = "https://zenodo.org/api/records/1188976"
MANIFEST = "f0dd836ca145d09d994ed0aaee7b8109ce17ccc339409fd625b1b7d7ae7731ab"
OFFSETS = (0, 1)
LINES = ("kids are talking by the door", "dogs are sitting by the door")


def fetch(url, file, size, resume=False):
    args = ["curl", "--silent", "--show-error", "--fail", "--location", "--max-time", "2400",
            "--connect-timeout", "30", "--max-filesize", str(size), "--retry", "2",
            "--retry-delay", "10", "--output", str(file)]
    if resume:
        args += ["--continue-at", "-"]
    subprocess.run([*args, url], check=True)


def release(root):
    index = root/"meta.json"
    if not index.is_file():
        fetch(SOURCE, index, 1 << 20)
    d = json.loads(index.read_bytes())
    items = sorted((q["key"], q["size"], q["checksum"]) for q in d["files"]
                   if q["key"].startswith("Video_Speech_Actor_"))
    encoded = json.dumps(items, separators=(",", ":")).encode()
    require(str(d["id"]) == "1188976" and d["metadata"]["license"]["id"] == "cc-by-nc-sa-4.0"
            and sha256(encoded).hexdigest() == MANIFEST and len(items) == 24, "official speech release")
    return items


def members(i):
    return [(f"01-01-{e:02}-{l:02}-{s:02}-{r:02}-{i:02}.mp4", s-1)
            for e, l, s, r in product(range(1, 9), (1, 2), (1, 2), (1, 2)) if e != 1 or l == 1]


def verify(path, size, checksum):
    require(path.stat().st_size == size, "release length")
    # Zenodo's published file identifier, for comparing the released data, not for authentication.
    h = md5(usedforsecurity=False)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    require("md5:"+h.hexdigest() == checksum, "release identity")


def decoder(path):
    common = ["ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "1", "-i", str(path),
              "-filter_threads", "1"]
    v = subprocess.check_output(common+["-map", "0:v:0", "-vf",
        "fps=20,crop=960:720:160:0,scale=480:360:flags=area,crop=280:300:100:20,scale=32:32:flags=area",
        "-pix_fmt", "gray", "-f", "rawvideo", "-"], timeout=90)
    a = subprocess.check_output(common+["-map", "0:a:0", "-ar", "16000", "-ac", "1",
                                "-f", "f32le", "-"], timeout=90)
    return np.frombuffer(v, np.uint8).reshape(-1, 32, 32), np.frombuffer(a, "<f4")


def extract(archive, i, root):
    def one(path, s):
        video, voice = decoder(path)
        codes = np.eye(27)[[26 if c == " " else ord(c)-97 for c in LINES[s]]]
        out = []
        for t in OFFSETS:
            item = record(codes, video[t*20:], voice[t*16000:])
            if item is not None:
                x, y = item
                out.append((t, x, np.r_[codes[8:16].ravel(), y[27:]]))
        return out
    data = []
    errors = 0
    with TemporaryDirectory(dir=root) as folder, ZipFile(archive) as z:
        tmp = Path(folder)/"trial.mp4"
        for name, s in members(i):
            entries = [v for v in z.infolist() if Path(v.filename).name == name]
            require(len(entries) == 1 and 0 < entries[0].file_size <= (128 << 20), "source member")
            tmp.write_bytes(z.read(entries[0]))
            try:
                data.extend(one(tmp, s))
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                errors += 1
    require(len(data) > 0, "no decoded speech")
    t, x, y = (np.array(a) for a in zip(*data))
    require(x.shape == (len(t), 8, 111) and y.shape == (len(t), 360) and np.isfinite(y).all(),
            "response dimensions")
    return dict(t=t, x=x, y=y, failed=np.array(errors))


def output(root, i):
    return root/f"panel-{i:02}.npz"


def actor(root, i, info):
    name, size, chk = info
    require(name == f"Video_Speech_Actor_{i:02}.zip", "release order")
    path = output(root, i)
    if path.exists():
        with np.load(path, allow_pickle=False) as d:
            require(str(d["checksum"]) == chk and str(d["source"]) == digest(__file__), "saved panel")
        return
    archive = root/(name+".partial")
    if not archive.is_file() or archive.stat().st_size < size:
        fetch(SOURCE+"/files/"+name+"/content", archive, size, archive.is_file())
    verify(archive, size, chk)
    d = extract(archive, i, root)
    buf = root/(path.stem+".part.npz")
    np.savez(buf, **d, checksum=chk, source=digest(__file__))
    buf.replace(path)
    with np.load(path, allow_pickle=False) as saved:
        require(all(np.array_equal(saved[k], v) for k, v in d.items()), "stored")
    archive.unlink()
    print("panel", i, len(d["t"]), int(d["failed"]), flush=True)


def load(root):
    refs = release(root)
    rows = []
    for i, (_, size, chk) in enumerate(refs, 1):
        with np.load(output(root, i), allow_pickle=False) as f:
            require(str(f["checksum"]) == chk and str(f["source"]) == digest(__file__), "source")
            rows.append((f["t"], f["x"], f["y"], np.full(len(f["t"]), i), int(f["failed"])))
    t, x, y, ids = (np.concatenate(k) for k in list(zip(*rows))[:4])
    return dict(t=t, x=x, y=y, ids=ids), sum(row[4] for row in rows)


def run(root, first, last, workers):
    refs = release(root)
    require(1 <= first <= last <= 24 and 1 <= workers <= 3, "speech batches")
    def job(i):
        try:
            actor(root, i, refs[i-1])
            return 0
        except (subprocess.CalledProcessError, ValueError, OSError) as e:
            print("incomplete", i, type(e).__name__, flush=True)
            return 1
    with ThreadPoolExecutor(max_workers=workers) as pool:
        failed = sum(pool.map(job, range(first, last+1)))
    require(not failed, "incomplete sources")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--last", type=int, default=24)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    root = Path(os.environ["RAV_ROOT"])
    root.mkdir(mode=0o700, exist_ok=True)
    run(root, args.first, args.last, args.workers)

"""Read only GRID speech video, keeping compact private sums for 12 windows per recording."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile
import os
import re
import subprocess
import sys
import numpy as np
from av_data import identity, digest
from resource_opt import require
from spoken_source import PEOPLE, get, references
from rav_reader import verify


def frame(data):
    proc = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "1",
             "-i", "pipe:0", "-filter_threads", "1", "-map", "0:v:0",
             "-vf", "fps=20,crop=268:288:46:0,scale=32:32:flags=area",
             "-pix_fmt", "gray", "-f", "rawvideo", "-"], input=data, capture_output=True, timeout=60)
    if proc.returncode or len(proc.stdout) % 1024 or proc.stderr:
        return None, "decode"
    v = np.frombuffer(proc.stdout, np.uint8).reshape(-1, 32, 32)
    if len(v) < 24:
        return None, "short"
    return v, ""


def pool(v):
    short = v[:24].astype(np.int32).reshape(12, 2, 32, 32)
    image = short[:, 1].reshape(12, 8, 4, 8, 4).sum((2, 4))
    motion = abs(short[:, 0]-short[:, 1]).reshape(12, 4, 8, 4, 8).sum((2, 4))
    return np.column_stack((image.reshape(12, 64), motion.reshape(12, 16))).astype(np.uint16)


def restore(q):
    return q[..., :64]/(16.*255.), q[..., 64:]/(64.*255.)


def path(root, i):
    return root/f"video-{i:02}.npz"


def load(root, i, refs):
    with np.load(path(root, i), allow_pickle=False) as d:
        values = {k: d[k] for k in ("names", "features", "length", "error", "short")}
        require(str(d["source"]) == digest(__file__) and str(d["archive"]) == refs[f"s{i}.zip"][1]
                and str(d["arrays"]) == identity(values), "video content")
    return values


def one(root, i, file, refs, workers):
    require(i in PEOPLE, "subject")
    verify(file, *refs[f"s{i}.zip"])
    with ZipFile(file) as z:
        names = sorted(n for n in z.namelist() if re.fullmatch(f"s{i}/[a-z0-9]{{6}}[.]mpg", n))
        require(0 < len(names) <= 1000 and len(set(names)) == len(names) and
                all(0 < z.getinfo(k).file_size <= (16 << 20) for k in names), "video list")
        def extract(k):
            try:
                v, reason = frame(z.read(k))
            except subprocess.TimeoutExpired:
                return None, "decode"
            if v is None:
                return None, reason
            value = pool(v)
            require(np.array_equal(value, pool(v[:24])), "future frames")
            return (Path(k).stem, value, len(v)), ""
        with ThreadPoolExecutor(workers) as executor:
            items = list(executor.map(extract, names))
    records, errors = zip(*items)
    good = [r for r in records if r is not None]
    require(len(good), "valid frames")
    label, features, size = (np.stack(k) for k in zip(*good))
    pack = dict(names=label, features=features, length=size,
                error=np.array(errors.count("decode")), short=np.array(errors.count("short")))
    tmp = root/f"video-{i:02}.work.npz"
    np.savez_compressed(tmp, **pack, arrays=identity(pack), archive=refs[f"s{i}.zip"][1], source=digest(__file__))
    tmp.replace(path(root, i))
    loaded = load(root, i, refs)
    require(all(np.array_equal(v, loaded[k]) for k, v in pack.items()), "video cache")
    print("GRID video", i, len(names), len(good), int(pack["error"]), int(pack["short"]),
          int(size.min()), int(size.max()), flush=True)


def run(root, actors, workers, remove):
    refs = references(root)
    for i in actors:
        require(i in PEOPLE, "declared set")
        if path(root, i).exists():
            load(root, i, refs)
            continue
        file = get(root, f"s{i}.zip", refs)
        one(root, i, file, refs, workers)
        if remove:
            file.unlink()


if __name__ == "__main__":
    os.umask(0o077)
    work = Path(os.environ["GRID_ROOT"])
    run(work, [int(v) for v in sys.argv[2:]], int(sys.argv[1]), os.environ.get("GRID_DISCARD") == "1")

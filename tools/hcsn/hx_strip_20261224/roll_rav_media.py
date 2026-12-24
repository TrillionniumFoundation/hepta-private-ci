"""RAVDESS evaluation inputs (Livingstone & Russo, 2018). Keep all media outside the source tree."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import md5, sha256
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile
import numpy as np
from media import speech, visual

ZENODO = "https://zenodo.org/api/records/1188976"
HF = "https://huggingface.co/datasets/HoangPhuc7679/RAVDESS/resolve/e3f099809547495f7f3861e7aa3e642edd680534"
DESIGN = list(product((1, 2), (1, 2), (1, 2), range(3, 9)))


def names(i):
    return [f"01-01-{e:02}-{l:02}-{s:02}-{r:02}-{i:02}.mp4" for l, s, r, e in DESIGN]


def fetch(path, url):
    subprocess.run(
        [
            "curl",
            "--fail",
            "--silent",
            "--show-error",
            "--location",
            "--connect-timeout",
            "25",
            "--max-time",
            "3600",
            "--retry",
            "2",
            "--retry-delay",
            "15",
            "--output",
            str(path),
            url,
        ],
        check=True,
    )


def verify(path, v):
    # Check against the existing public data release manifest, including mirror transfers.
    if not path.is_file() or path.stat().st_size != v["size"]:
        raise ValueError("wrong file size")
    h = md5(usedforsecurity=False)
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    if "md5:" + h.hexdigest() != v["checksum"]:
        raise ValueError("mismatched source release")


def unpack(archive, clip, folder):
    file = folder / clip
    with zipfile.ZipFile(archive) as z:
        entries = [v for v in z.infolist() if Path(v.filename).name == clip]
        if len(entries) != 1 or entries[0].file_size > 128 * 1024 * 1024:
            raise ValueError("invalid RAVDESS member")
        file.write_bytes(z.read(entries[0]))
    common = [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-i",
        str(file),
        "-filter_threads",
        "1",
    ]
    video = subprocess.check_output(
        common
        + [
            "-map",
            "0:v:0",
            "-vf",
            "fps=20,crop=960:720:160:0,scale=480:360:flags=area,crop=280:300:100:20,scale=32:32:flags=area",
            "-pix_fmt",
            "gray",
            "-f",
            "rawvideo",
            "-",
        ],
        timeout=60,
    )
    raw = subprocess.check_output(
        common + ["-map", "0:a:0", "-ar", "16000", "-ac", "1", "-f", "f32le", "-"], timeout=60
    )
    x = np.frombuffer(video, dtype=np.uint8).reshape(-1, 32, 32)
    y = np.frombuffer(raw, dtype="<f4")
    if not (8 <= len(x) <= 400 and 1600 <= len(y) <= 320000 and y.std() > 1e-6):
        raise ValueError("invalid speech or video")
    a = speech(y)
    m = visual(x)[1]
    return a, m, [len(x), len(y)]


def actor(i, source, local=None, mirror=False):
    title = f"Video_Speech_Actor_{i:02}.zip"
    (meta,) = [z for z in source["files"] if z["key"] == title]
    out = Path(f"rav_{i:02}.npz")
    if out.exists():
        with np.load(out, allow_pickle=False) as item:
            assert item["checksum"].item() == meta["checksum"] and item["audio"].shape == (
                48,
                8,
                36,
            )
        return
    with tempfile.TemporaryDirectory(dir=".") as temp:
        root = Path(temp)
        if local is not None:
            archive = local
        else:
            archive = root / title
            url = f"{HF}/{title}?download=true" if mirror else f"{ZENODO}/files/{title}/content"
            fetch(archive, url)
        verify(archive, meta)
        with ThreadPoolExecutor(max_workers=2) as pool:
            data = list(pool.map(lambda clip: unpack(archive, clip, root), names(i)))
        audio, motion, frames = [np.array(v) for v in zip(*data)]
        assert audio.shape == (48, 8, 36) and motion.shape == (48, 8, 32)
        assert np.isfinite(audio).all() and np.isfinite(motion).all()
        tmp = root / out.name
        np.savez_compressed(
            tmp, audio=audio, motion=motion, frames=frames, checksum=meta["checksum"]
        )
        os.replace(tmp, out)
    print(i, meta["checksum"], sha256(audio.tobytes() + motion.tobytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("actors", type=int, choices=range(1, 25), nargs="+")
    p.add_argument("--mirror", action="store_true")
    p.add_argument("--local", type=Path)
    args = p.parse_args()
    if args.local and len(args.actors) != 1:
        p.error("give a single actor for a local archive")
    path = Path("source.json")
    if not path.exists():
        fetch(path, ZENODO)
    release = json.loads(path.read_text())
    if int(release["id"]) != 1188976:
        raise ValueError("release id")
    for i in args.actors:
        actor(i, release, args.local, args.mirror)

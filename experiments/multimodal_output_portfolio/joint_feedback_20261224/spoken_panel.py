"""Join independent GRID speech, fixed text and vision by recording key. Do not export keys."""
import json
import os
from pathlib import Path
import sys
import numpy as np
from av_data import digest, dump, identity
from resource_opt import require
import spoken_energy
import spoken_text
import spoken_prefix
from spoken_video import restore
from spoken_source import SPLIT, references


def fetch(root, i, refs, extras=False):
    video, quality = spoken_prefix.load(root, i, refs)
    audio = spoken_energy.load(root, i, refs["audio_25k.zip"][1])
    key, text = spoken_text.load(root, int(audio["alignment"]))
    def align(source):
        idx = key.searchsorted(source["names"])
        require(np.array_equal(key[idx], source["names"]) and len(idx) == len(np.unique(idx)),
                "modality identity")
        return idx
    all_audio = align(audio)
    require(len(all_audio) == 1000, "roster")
    valid = audio["clean"]
    audio = {k: audio[k][valid] for k in ("names", "valid", "energy", "band")}
    a, v = align(audio), align(video)
    who, ai, vi = np.intersect1d(a, v, assume_unique=True, return_indices=True)
    require(len(who) > 0 and np.array_equal(audio["names"][ai], video["names"][vi]), "usable")
    letters = np.eye(27)[text[who]]
    image, motion = restore(video["features"][vi])
    energy = audio["energy"][ai]
    x = np.concatenate((letters[:, :8], image[:, :8], energy[:, :8], motion[:, :8]), 2)
    y = np.column_stack((letters[:, 8:16].reshape(-1, 216), image[:, 11],
                         energy[:, 8:].reshape(-1, 16), motion[:, 8:].reshape(-1, 64)))
    require(x.shape == (len(who), 8, 111) and y.shape == (len(who), 360) and
            all(np.isfinite(d).all() and d.min() >= 0 and d.max() <= 1. for d in (x, y)), "model data")
    meta = dict(audio=len(a), video=len(v), paired=len(who), unavailable=int((~valid).sum()), gap=int((~audio["valid"][ai, :8]).sum()), **quality)
    out = dict(x=x, y=y)
    if extras:
        out["valid"] = audio["valid"][ai, :8]
        out["band"] = audio["band"][ai, :8].astype(float)
    return out, meta


def sources():
    return {k: digest(k) for k in ("SPOKEN.md", "SPOKEN_TIMING.md", "spoken_panel.py", "spoken_source.py", "spoken_video.py",
        "spoken_prefix.py", "spoken_energy.py", "spoken-energy.json", "spoken_text.py", "spoken-text.json")}


def build(root, stage):
    refs = references(root)
    counts = []
    public = []
    for i in SPLIT[stage]:
        d, meta = fetch(root, i, refs)
        counts.append(meta)
        public.append(identity(d))
        print("matched", i, meta["paired"], flush=True)
    q = {k: sum(v[k] for v in counts) for k in counts[0] if k != "frames"}
    total = len(counts)*1000
    require(q["full"]+q["short"]+q["errors"]+q["absent"] == total and q["video"] == q["full"]+q["recovered"]
            and q["failed"]+q["recovered"] == q["short"]+q["errors"] and q["paired"] <= min(q["video"], q["audio"])
            and q["absent"] >= 0 and q["failed"] >= 0, "publication coverage")
    from hashlib import sha256
    return dict(stage=stage, people=len(counts), counts=q, total=total, sources=sources(),
                aggregate=sha256("".join(public).encode()).hexdigest(),
                smallest=min(v["paired"] for v in counts), largest=max(v["paired"] for v in counts),
                duration_frames=[min(v["frames"][0] for v in counts), max(v["frames"][1] for v in counts)],
                archives=sum(refs[f"s{i}.zip"][0] for i in SPLIT[stage]))


def confirm(root, stage):
    book = json.loads(Path(f"spoken-{stage}-panel.json").read_bytes())
    require(book == build(root, stage), "locked speech panel")
    return book


if __name__ == "__main__":
    stage = sys.argv[1]
    print(dump(Path(f"spoken-{stage}-panel.json"), build(Path(os.environ["GRID_ROOT"]), stage)))

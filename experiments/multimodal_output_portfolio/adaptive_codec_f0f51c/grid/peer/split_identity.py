"""Bind public media in two roots to immutable selections, audio and train labels."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import catalogue as c
import resume_range
import roster_grid as roster
import witness
from second_reader import link_checked


def fetch(home, train_meta, probe_meta):
    home.mkdir(parents=True, mode=0o700, exist_ok=True)
    for src in (train_meta, probe_meta):
        link_checked(src / "record.json", home / "record.json")
    c.get = resume_range.read_range
    record = json.loads((home / "record.json").read_text())
    if record["metadata"]["doi"] != "10.5281/zenodo.3625687":
        raise ValueError("citation")
    (alignment,) = [m for m in record["files"] if m["key"] == "alignments.zip"]
    uri = alignment["links"]["self"]
    if uri != c.BASE + "/files/alignments.zip/content":
        raise ValueError("alignment URL")
    path = home / "alignments.zip"
    total = alignment["size"]
    if not path.exists():
        data = c.get(uri, (0, total, total))
        if "md5:" + hashlib.md5(data).hexdigest() != alignment["checksum"]:
            raise ValueError("alignment checksum")
        with path.open("xb") as dest:
            dest.write(data)
    print("alignment", roster.sha(path), flush=True)
    lookup = home / "audio_25k.tail"
    if not lookup.exists():
        (wave,) = [m for m in record["files"] if m["key"] == "audio_25k.zip"]
        extent = wave["size"]
        payload = c.get(
            c.BASE + "/files/audio_25k.zip/content",
            (extent - 8388608, extent, extent),
        )
        with lookup.open("xb") as dest:
            dest.write(payload)
    print("audio directory", roster.sha(lookup), flush=True)
    for n in c.ACTORS:
        saved = train_meta if n in c.GROUPS["train"] else probe_meta
        name = f"directory{n}.zip.tail"
        if (saved / name).exists():
            link_checked(saved / name, home / name)
        c.members(home, n)
        print("directory", n, roster.sha(home / name), flush=True)
    witness.prepare(home)


def audit(home, train_meta, probe_meta, train_work, probe_work):
    def offline(*args, **kwargs):
        raise RuntimeError("missing required bytes")

    c.get = offline
    if not (home / "alignments.zip").is_file():
        raise ValueError("missing alignment file")
    join = home / "standardized"
    join.mkdir(mode=0o700, exist_ok=True)
    for n in c.ACTORS:
        in_train = n in c.GROUPS["train"]
        work = train_work if in_train else probe_work
        meta = train_meta if in_train else probe_meta
        name = f"directory{n}.zip.tail"
        if roster.sha(home / name) != roster.sha(meta / name):
            raise ValueError("different ZIP directory")
        d = f"speaker{n:02d}"
        (join / d).mkdir(mode=0o700, exist_ok=True)
        for i in range(16):
            p = Path(d) / f"batch{i:02d}.npz"
            link_checked(work / p, join / p)
    pins = json.loads((roster.HERE / "warm_v1.json").read_text())["panel"]
    _,info,_ = roster.roster(home, join, c.GROUPS["train"])
    if any(pins[k] != v for k,v in info.items()):
        raise ValueError("training identity")
    roster.audit(home, join)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("fetch", "audit"))
    for name in ("home", "train_meta", "probe_meta", "train_work", "probe_work"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    if a.mode == "fetch":
        fetch(a.home, a.train_meta, a.probe_meta)
    else:
        audit(a.home, a.train_meta, a.probe_meta, a.train_work, a.probe_work)

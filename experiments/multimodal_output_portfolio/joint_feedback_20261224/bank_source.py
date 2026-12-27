"""Unused recordings on the calibration and evaluation actors. Verified against upstream git."""
from concurrent.futures import ThreadPoolExecutor
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import numpy as np
from av_data import digest, dump, identity, load
from av_extract import decode, record, scripts
from clips import COMMIT, assignments, additional, pointers, verify
from media import DEFECTS
from novel_train import unfamiliar
from resource_opt import require


def source(stage):
    repo = os.environ["CREMA"]
    old = {**pointers(repo), **pointers(repo, followup=True), **pointers(repo, intensity=True)}
    require(len(old) == 2469, "existing sources")
    actors = {u for group, u, _, _ in assignments()+additional()
              if group == ("valid" if stage == "cal" else "test")}
    require(len(actors) == (8 if stage == "cal" else 27), "actors")
    tree = subprocess.check_output(["git", "-C", repo, "ls-tree", "-z", "-r", "HEAD", "VideoFlash"])
    entries = {}
    for item in tree.split(b"\0")[:-1]:
        meta, full = item.split(b"\t")
        name = Path(full.decode()).name
        require(re.fullmatch(r"[0-9]{4}_[A-Z]{3}_[A-Z]{3}_[A-Z]{2}\.flv", name), "format")
        if name not in old and int(name[:4]) in actors:
            entries[name] = meta.split()[2]
    require(len(entries) == (512 if stage == "cal" else 883), "eligible count")
    batch = subprocess.check_output(["git", "-C", repo, "cat-file", "--batch"],
                                    input=b"".join(k+b"\n" for k in entries.values()))
    reader = io.BytesIO(batch)
    index = {}
    prior = {v[0] for v in old.values()}
    for name, blob in entries.items():
        oid, kind, size = reader.readline().split()
        require(oid == blob and kind == b"blob" and int(size) <= 400, "pointer")
        magic, target, n = reader.read(int(size)).decode().splitlines()
        require(magic == "version https://git-lfs.github.com/spec/v1" and reader.read(1) == b"\n"
                and re.fullmatch(r"oid sha256:[0-9a-f]{64}", target) and n.startswith("size "), "LFS")
        key = target.split(":")[1]
        require(key not in prior, "disjoint content")
        prior.add(key)
        index[name] = (key, int(n[5:]))
    return index


def acquire(root, stage):
    index = source(stage)
    folder = root/"files"
    folder.mkdir(mode=0o700, exist_ok=True)
    def get(name):
        path = folder/name
        expected = index[name]
        if verify(path, expected):
            return True
        tmp = path.with_suffix(".bank.part")
        for rev in (COMMIT, "master"):
            base = "https://media.githubusercontent.com/media/CheyneyComputerScience/CREMA-D"
            r = subprocess.run(["curl", "--silent", "--fail", "--location", "--retry", "1",
                                "--max-time", "40", "--max-filesize", str(expected[1]+1),
                                base+"/"+rev+"/VideoFlash/"+name, "-o", str(tmp)])
            if r.returncode == 0 and verify(tmp, expected):
                tmp.replace(path)
                return True
        tmp.unlink(missing_ok=True)
        return False

    with ThreadPoolExecutor(max_workers=7) as pool:
        failed = 0
        for i, ok in enumerate(pool.map(get, index), 1):
            failed += int(not ok)
            if i % 100 == 0 or i == len(index):
                print(stage, i, failed, flush=True)
        require(not failed, "missing content")


def extract(root, stage):
    index = source(stage)
    bad = DEFECTS | {"1064_TIE_SAD_XX.flv", "1064_IEO_DIS_MD.flv"}
    codes = scripts(os.environ["CREMA"], {k.split("_")[1] for k in index})
    decoder = subprocess.check_output(["ffmpeg", "-version"]).decode().splitlines()[0]
    def row(name):
        path = root/"files"/name
        require(verify(path, index[name]), "source")
        if name in bad:
            return "known"
        try:
            clip = decode(path)
        except subprocess.CalledProcessError:
            return "broken"
        data = record(codes[name.split("_")[1]], *clip)
        if data is None:
            return "short"
        return int(name[:4]), *data

    with ThreadPoolExecutor(max_workers=3) as pool:
        values = list(pool.map(row, index))
    selected = [z for z in values if isinstance(z, tuple)]
    ids, x, y = map(np.stack, zip(*selected))
    train, raw, _ = load(root, 0)
    require(set(ids).isdisjoint(train) and len(np.unique(ids)) == (8 if stage == "cal" else 27),
            "population")
    new = unfamiliar(x, raw)
    folder = root/"bank"
    folder.mkdir(mode=0o700, exist_ok=True)
    d = dict(ids=ids, x=x, y=y, novel=new)
    np.savez(folder/(stage+".npz"), **d)
    return dict(stage=stage, inputs=len(index), bytes=sum(v[1] for v in index.values()),
                rows=len(ids), people=len(np.unique(ids)), new=int(new.sum()), cutoffs=2*len(ids),
                known=values.count("known"), broken=values.count("broken"), short=values.count("short"),
                data=identity(d), source=COMMIT, decoder=decoder, previous=2469,
                code=digest(__file__), extraction=digest("av_extract.py"),
                protocol=digest("PORTFOLIO_BANK.md"))


if __name__ == "__main__":
    os.umask(0o077)
    op, group = sys.argv[1:]
    require(group in ("cal", "outer"), "panel")
    root = Path(os.environ["AV_CACHE"])
    if op == "acquire":
        acquire(root, group)
    else:
        require(op == "extract", "action")
        print(dump(Path("bank-"+group+".json"), extract(root, group)))

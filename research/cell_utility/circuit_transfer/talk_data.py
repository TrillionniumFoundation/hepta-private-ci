"""Recreate pinned public TicketTalk encodings in a private scratch directory."""
from hashlib import sha1, sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
INFO = json.loads((HERE/"talk_manifest.json").read_bytes())


def need(ok):
    if not ok:
        raise ValueError("talk projection or alignment")


def blob(data):
    return sha1(b"blob %d\0" % len(data)+data).hexdigest()


def encoder(path):
    need(blob(Path(path).read_bytes()) == INFO["encoder"])
    spec = importlib.util.spec_from_file_location("ticket_encoder", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    need(module.REV == INFO["commit"] and module.TREE == INFO["tree"])
    return module


def check(data, i):
    fingerprint = sha256(b"".join(data[k].tobytes() for k in sorted(data))).hexdigest()
    need(fingerprint == INFO["files"][i]["projection"])
    offsets = data["offset"]
    need(offsets[0] == 0 and offsets[-1] == len(data["x"]) == len(data["y"])
         and np.all(np.diff(offsets) > 0) and len(offsets) == 1+len(data["keys"]))
    need(data["x"].shape[1] == 257 and data["y"].shape[1] == 2
         and data["y"].min() >= 0 and data["y"].max() < 10)


def prepare(repo, source, target, indices=range(20)):
    module = encoder(source)
    root = Path(target)
    root.mkdir(mode=0o700, exist_ok=True)
    need(not root.is_symlink() and root.stat().st_mode & 0o077 == 0)
    ids = module.index(repo)
    for i in indices:
        path = root/f"{i}.npz"
        if path.exists():
            load(root,i)
            continue
        spec = INFO["files"][i]
        need(ids[i] == spec["sha"] and not path.is_symlink())
        raw = subprocess.check_output(["git","--no-lazy-fetch","-C",repo,"cat-file","blob",ids[i]])
        need(blob(raw) == ids[i] and len(raw) == spec["size"])
        data = module.parse(json.loads(raw))
        check(data,i)
        with path.open("xb") as out:
            np.savez(out,**data)
        print(i,len(data["keys"]),len(data["y"]),flush=True)


def load(root,i):
    with np.load(Path(root)/f"{i}.npz", allow_pickle=False) as archive:
        result = {k:archive[k] for k in archive.files}
    check(result,i)
    return result


def unique(root):
    known = set()
    for i in range(20):
        data = load(root,i)
        take = []
        for key in data["keys"]:
            take.append(i<16 or key not in known)
            known.add(key)
        yield i, data, np.asarray(take)


if __name__ == "__main__":
    prepare(*sys.argv[1:])

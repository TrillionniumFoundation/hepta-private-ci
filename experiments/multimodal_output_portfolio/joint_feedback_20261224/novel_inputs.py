"""Separate intensity stress panel on a new script, same held-out actors."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
import numpy as np

from av_extract import scripts, decode, record
from av_data import dump, identity, digest, load
from clips import intensities, pointers, verify, COMMIT
from novel_train import unfamiliar
from resource_opt import require


def prepare(root):
    index = pointers(os.environ["CREMA"], intensity=True)
    c = scripts(os.environ["CREMA"], {"IEO"})["IEO"]
    manifest = sha256()
    for name, (oid, _) in index.items():
        manifest.update(name.encode()+b"\0"+bytes.fromhex(oid))

    def one(pair):
        name, (actor, emotion, strength) = pair
        require(name == f"{actor}_IEO_{emotion}_{strength}.flv", "order")
        file = root / "files" / name
        require(verify(file, index[name]), "input identity")
        sample = record(c, *decode(file))
        if sample is None:
            return None
        return actor, *sample, ("LO", "MD", "HI").index(strength)

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(one, zip(index, intensities(), strict=True)))
    valid = [r for r in rows if r is not None]
    data = dict(zip(("people", "x", "y", "strength"), map(np.stack, zip(*valid)), strict=True))
    people, support, _ = load(root, 0)
    require(not set(data["people"]) & set(people) and
            set(data["people"]) == set(load(root, 3)[0]), "actors")
    groups = np.bincount(data["strength"], minlength=3)
    require(len(index) == len(rows) == 405 and groups.min() > 0, "panel")
    np.savez(root / "novel" / "intensity.npz", **data)
    return dict(commit=COMMIT, code=digest(__file__), decoder=digest("av_extract.py"),
                manifest=manifest.hexdigest(), size=sum(b for _, b in index.values()),
                rows=len(valid), inputs=len(rows), groups=groups.tolist(), actors=len(set(data["people"])),
                unseen=int(unfamiliar(data["x"], support).sum()), data=identity(data))


if __name__ == "__main__":
    os.umask(0o077)
    print(dump(Path("novel-panel.json"), prepare(Path(os.environ["AV_CACHE"]))))

"""Pinned public FSDD WAV acquisition for a local, aggregate-only evaluation.

Source: Free Spoken Digit Dataset contributors, CC BY-SA 4.0
https://github.com/Jakobovski/free-spoken-digit-dataset
Indices 5..14 from the upstream train split are exclusively evaluation data here. Keep the cache out of source control.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
from pathlib import Path
import json
import re
import sys
import time
import urllib.request

REPO = "Jakobovski/free-spoken-digit-dataset"
PIN = "26eb9aaf76e81b692f806f9140c2d2777410d7a1"
SET = "01a76ce0d3eb3608d2f79a0c45c9e474f504f2e02626c2ddcd799f48a522311d"


def get(url):
    for delay in (0, 1, 3, 6, 9):
        time.sleep(delay)
        try:
            with urllib.request.urlopen(url, timeout=25) as r:
                body = r.read(3_000_000)
            if body:
                return body
        except OSError:
            pass
    raise RuntimeError("upstream unavailable")


def catalog(root):
    manifest = root/"upstream-tree.json"
    tree = json.loads(manifest.read_bytes())
    if tree["sha"] != PIN or tree["truncated"]:
        raise ValueError("incomplete or wrong tree")
    groups = {}
    for entry in tree["tree"]:
        path = entry["path"]
        m = re.fullmatch(r"recordings/([0-9])_([A-Za-z0-9]+)_([0-9]{1,2})\.wav", path)
        if m:
            k, group, j = m.groups()
            groups.setdefault(group, []).append((path[11:], int(k), int(j), entry))
    if len(groups) != 6 or any(len(rows) != 500 for rows in groups.values()):
        raise ValueError("unexpected FSDD inventory")
    chosen = []
    for g, (identity, rows) in enumerate(sorted(groups.items())):
        # Overexclude all six groups' first 80 and next 12 per class under
        # the old branch ordering, without exporting identities or audio.
        order = sorted(rows, key=lambda row: (
            sha256(("hepta-fsdd-subset-v1:2961:"+identity+":"+row[0]).encode()).digest(),
            row[0]))
        seen = [0]*10
        for rank, (_, digit, i, item) in enumerate(order):
            outside = rank >= 80 and seen[digit] >= 12
            if rank >= 80:
                seen[digit] += 1
            if 5 <= i < 15:
                chosen.append((item["sha"], digit, g, i, outside, item))
    if len({(d,g,i) for _,d,g,i,_,_ in chosen}) != 600 or len(chosen) != 600:
        raise ValueError("test coverage")
    digest = sha256("".join(sorted(row[0] for row in chosen)).encode()).hexdigest()
    if digest != SET:
        raise ValueError("test object set changed")
    chosen.sort()
    mapping = "".join(str(r[1])+str(r[2])+str(r[3])+str(int(r[4]))+r[0] for r in chosen)
    if sha256(mapping.encode()).hexdigest() != "d60e9a54d5f9657badb2e77cfc82ee37910cc31fe8e37c8bf5356d9dbfd550af":
        raise ValueError("assignment changed")
    from voice_source import catalog as previous
    keys = {x[0] for x in chosen}
    if len(keys) != 600 or keys.intersection(r[0] for r in previous(root)):
        raise ValueError("overlap with earlier test set")
    return chosen


def verify(blob, expected, n):
    oid = sha1(b"blob "+str(len(blob)).encode()+b"\0"+blob).hexdigest()
    if oid != expected or len(blob) != n:
        raise ValueError("source byte mismatch")
    return blob


def acquire(root):
    root.mkdir(exist_ok=True, parents=True)
    manifest = root/"upstream-tree.json"
    if not manifest.exists():
        tree = get(f"https://api.github.com/repos/{REPO}/git/trees/{PIN}?recursive=1")
        manifest.write_bytes(tree)
    rows = catalog(root)
    def fetch(row):
        oid, *_, item = row
        path = root/(oid+".wav")
        if path.exists():
            verify(path.read_bytes(), oid, item["size"])
        else:
            wav = get(f"https://raw.githubusercontent.com/{REPO}/{PIN}/"+item["path"])
            path.write_bytes(verify(wav, oid, item["size"]))
        return item["size"]
    with ThreadPoolExecutor(max_workers=16) as pool:
        print("verified bytes", sum(pool.map(fetch, rows)), "test recordings", len(rows))


if __name__ == "__main__":
    acquire(Path(sys.argv[1]))

"""Acquisition restricted to the first preregistered panel, using the authors' per-talker archives.

Najwa Alghamdi, Steve Maddock, Ricard Marxer, Jon Barker and Guy J. Brown (2018).
https://doi.org/10.1121/1.5042758, CC BY 4.0. Only derived aggregate signals are evaluated.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json
import os
import random
import shutil
import subprocess
import time

BASE = "https://spandh.dcs.shef.ac.uk/avlombard/data/lombardgrid_"
CHANNELS = ("audio","front","side")
LISTS = [(i,29) if i==6 else (i,26) if i==25 else (i,) for i in range(2,56) if i not in (26,29)]
GROUPS = random.Random(71225).sample(LISTS,26)
PEOPLE = tuple(sorted(i for group in GROUPS for i in group))
if PEOPLE != (2,3,4,5,6,7,12,14,15,16,18,19,22,23,24,29,30,31,32,34,38,39,40,42,45,46,49):
    raise ValueError("list split")


def digest(path):
    with path.open("rb") as f:
        return __import__("hashlib").file_digest(f,"sha256").hexdigest()


def check(g,msg):
    if not g:
        raise ValueError(msg)


def save(path,record):
    with path.open("x") as f:
        print(json.dumps(record, sort_keys=True, allow_nan=False, indent=2), file=f)


def archive(root, i, kind):
    check(i in PEOPLE and kind in CHANNELS,"release scope")
    name = f"{kind}_s{i}.zip"
    path = root/name
    if not path.is_file():
        temp = root/(name+".part")
        check(not temp.exists(), "partial archive")
        try:
            subprocess.run(["curl","-fsSL","--retry","2","--retry-delay","3","--max-time","240",
                            "--connect-timeout","30","--max-filesize","50000000","-o",str(temp),BASE+name],
                           check=True, timeout=780)
            temp.rename(path)
        except Exception:
            temp.unlink(missing_ok=True)
            raise
    check(0 < path.stat().st_size <= 50000000,"size")
    with ZipFile(path) as z:
        check(0 < len(z.infolist()) < 260 and all(0 <= p.file_size <= 6000000 for p in z.infolist())
              and sum(p.file_size for p in z.infolist()) < 150000000, "release sizes")
        check(z.testzip() is None, "zip check")
    return dict(size=path.stat().st_size,sha256=digest(path))


def acquire(root):
    start = time.monotonic()
    for i in PEOPLE:
        done = root/f"source-{i}.json"
        if done.exists():
            continue
        while shutil.disk_usage(root).free < 360*1024**2:
            time.sleep(5)
        with ThreadPoolExecutor(3) as executor:
            v = list(executor.map(lambda k:archive(root,i,k),CHANNELS))
        save(done,dict(zip(CHANNELS,v)))
        print("archive",i,sum(r["size"] for r in v),round(time.monotonic()-start,2),flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    acquire(Path(os.environ["LOMBARD"]))

"""Public GRID release 3625687, CC BY 4.0. Verify exact archive identifiers before reads."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from rav_reader import verify
from resource_opt import require

SOURCE = "https://zenodo.org/api/records/3625687"
PIN = "b2487b674ca01e651426c161cd66e576aa8f9c971efc7144995409b91d78adbf"
SPLIT = dict(train=tuple(range(1, 21)), dev=tuple(range(22, 26)), test=tuple(range(26, 35)))
PEOPLE = tuple(j for r in SPLIT.values() for j in r)


def references(root):
    path = root/"zenodo.json"
    if not path.is_file():
        subprocess.run(["curl", "-fsSL", "--max-filesize", "1000000", "--max-time", "90",
                        "-o", str(path), SOURCE], check=True)
    doc = json.loads(path.read_bytes())
    rows = sorted((e["key"], e["size"], e["checksum"]) for e in doc["files"] if e["key"].endswith(".zip"))
    raw = json.dumps(rows, separators=(",", ":")).encode()
    require(str(doc["id"]) == "3625687" and doc["metadata"]["license"]["id"] == "cc-by-4.0"
            and sha256(raw).hexdigest() == PIN, "archive manifest")
    return {k: (n, digest) for k, n, digest in rows}


def get(target, name, ref, wait=0):
    size, mark = ref[name]
    path = target/name
    for trial in range(3):
        old = path.stat().st_size if path.exists() else 0
        if old == size:
            break
        require(0 <= old < size and shutil.disk_usage(target).free > size-old+(160 << 20), "archive space")
        cmd = ["curl", "-fsSL", "--max-filesize", str(size), "--connect-timeout", "30",
               "--max-time", "9000", "--speed-time", "180", "--speed-limit", "10240",
               "--output", str(path)]
        if old:
            cmd += ["--continue-at", "-"]
        r = subprocess.run([*cmd, SOURCE+"/files/"+name+"/content"])
        if r.returncode == 0:
            break
        if trial != 2:
            time.sleep(10*(trial+1)+wait)
    verify(path, size, mark)
    return path


if __name__ == "__main__":
    os.umask(0o077)
    root = Path(os.environ["GRID_ROOT"])
    root.mkdir(parents=True, exist_ok=True)
    ref = references(root)
    def one(key):
        path = get(root, key, ref)
        print(key, path.stat().st_size, flush=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, sys.argv[1:]))

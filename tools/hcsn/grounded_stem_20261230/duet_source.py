"""AudioMNIST upstream, MIT, Copyright (c) 2018 soerenab. Local evaluation only."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import time
from urllib.request import urlopen

from voice_source import verify

PIN = "630d7dab4c040882834de6fa21baf9a60372accd"
REPO = "soerenab/AudioMNIST"
SET = "60d212f150d1e98a027810a967532e1995e559d16ffe0f7d2b18eeeed4197a3c"
MAPPING = "597dabacf8f4b59b04ebdf94242553432532a6101b711df939362c40e2d02bc2"
RULE = r"data/([0-9]{2})/([0-9])_\1_0\.wav"


def catalog(root):
    tree = json.loads((root/"upstream.json").read_bytes())
    if tree["truncated"] or tree["sha"] != PIN:
        raise ValueError("upstream identity")
    rows = sorted((t["sha"], t["path"], t["size"]) for t in tree["tree"]
                  if re.fullmatch(RULE, t["path"]))
    if (len(rows) != 600 or sum(z[2] for z in rows) != 36951886 or
            sha256("".join(t[0] for t in rows).encode()).hexdigest() != SET or
            sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest() != MAPPING):
        raise ValueError("subset")
    return rows


def get(url, limit):
    for delay in (0, 2, 5, 10):
        time.sleep(delay)
        try:
            with urlopen(url, timeout=35) as handle:
                data = handle.read(limit+1)
            if 0 < len(data) <= limit:
                return data
        except OSError:
            pass
    raise OSError("upstream unavailable")


def acquire(root):
    root.mkdir(exist_ok=True, parents=True)
    tree = root/"upstream.json"
    if not tree.exists():
        tree.write_bytes(get(f"https://api.github.com/repos/{REPO}/git/trees/{PIN}?recursive=1",
                             16_000_000))
    rows = catalog(root)
    def read(row):
        oid, name, size = row
        path = root/(oid+".wav")
        if not path.exists():
            raw = get(f"https://raw.githubusercontent.com/{REPO}/{PIN}/{name}", size)
            path.write_bytes(verify(raw, oid, size))
        verify(path.read_bytes(), oid, size)
        return size
    with ThreadPoolExecutor(max_workers=8) as pool:
        print("checked bytes", sum(pool.map(read, rows)))


if __name__ == "__main__":
    acquire(Path(sys.argv[1]))

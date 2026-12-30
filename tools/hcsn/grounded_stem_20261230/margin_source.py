"""Second takes from AudioMNIST and held-out UCI 80 writer groups. Local evaluation."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import duet_source as src

URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/optdigits/optdigits.tra"
RULE = r"data/([0-9]{2})/([0-9])_\1_1\.wav"
MAPPING = "822748c5588ed1a306acdda92fdfd962ac7af7ed61d458c39b41f67c57531ec2"
SET = "7a817e56db4ebc601c82f130086e793596baae9976e96f01ea37323aad1891f3"
DIST = [376,389,380,389,387,376,377,387,380,382]


def catalog(root):
    previous = {a for a,_,_ in src.catalog(root)}
    entries = json.loads((root/"upstream.json").read_bytes())["tree"]
    rows = sorted((z["sha"],z["path"],z["size"]) for z in entries if re.fullmatch(RULE, z["path"]))
    ids = [t[0] for t in rows]
    if (len(rows) != len(set(ids)) or len(rows) != 600 or previous.intersection(ids)
            or sum(r[2] for r in rows) != 36834092
            or sha256("".join(ids).encode()).hexdigest() != SET
            or sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest() != MAPPING):
        raise ValueError("changed audio inventory")
    return rows


def acquire(root):
    root.mkdir(exist_ok=True,parents=True)
    tree = root/"upstream.json"
    if not tree.exists():
        tree.write_bytes(src.get(f"https://api.github.com/repos/{src.REPO}/git/trees/{src.PIN}?recursive=1",
                                 16_000_000))
    image = root/"optdigits.tra"
    if not image.exists():
        image.write_bytes(src.get(URL,1_000_000))
    print("image sha256",sha256(image.read_bytes()).hexdigest(),flush=True)
    def transfer(row):
        oid,path,size = row
        local = root/(oid+".wav")
        if not local.exists():
            raw = src.get(f"https://raw.githubusercontent.com/{src.REPO}/{src.PIN}/{path}",size)
            local.write_bytes(src.verify(raw,oid,size))
        src.verify(local.read_bytes(),oid,size)
        return size
    with ThreadPoolExecutor(max_workers=16) as pool:
        print("verified audio bytes",sum(pool.map(transfer,catalog(root))))


if __name__ == "__main__":
    acquire(Path(sys.argv[1]))

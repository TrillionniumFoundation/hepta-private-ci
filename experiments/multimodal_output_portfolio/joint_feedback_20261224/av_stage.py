"""Extract the exact boundary operator and panel definition from their original commit."""
import argparse
import json
from hashlib import sha256
import os
from pathlib import Path
import subprocess

PIN = "1775ba7c931283bdecd896090a3a467d0c8bf0dd"
FOLDER = "tools/hcsn/hx_strip_20261224"
FILES = {
    "clips.py": "e08e2cb7d96faa9e25ee09d641fef44e36c459c1",
    "cohort.py": "90fc197d7cebfdf1da34912512fd476950a35c53",
    "contracts.py": "e2bd905485864adec4357b9372a50781dd9757f4",
    "followup.json": "a0ef34ec6c7bced26fd82b80da5205caf45e5da5",
    "hepta_flow.py": "8f3117513637d5d24a7edbcbf919545e3a87022e",
    "killed.py": "138f8b16dfdc10348a11a58920fe13bd5f8114ef",
    "media.json": "a02c5c036a77d0843f73f3b53f67887c2feab54e",
    "media.py": "9a622570caccb4d538182130444ddc474bc3d958",
    "strip.py": "5b1bc200a46b6ce7710f09ff7f080982253f51e3"
}


def check(path):
    blobs = {}
    for name, expected in FILES.items():
        data = (path / name).read_bytes()
        oid = subprocess.check_output(["git", "hash-object", "--stdin"], input=data)
        if oid.decode().strip() != expected:
            raise ValueError("version " + name)
        blobs[name] = sha256(data).hexdigest()
    return blobs


def stage(path):
    path.mkdir(mode=0o700, exist_ok=True)
    for name in FILES:
        raw = subprocess.check_output(["git", "show", f"{PIN}:{FOLDER}/{name}"])
        dest = path / name
        if dest.exists():
            if raw != dest.read_bytes():
                raise ValueError("conflicting path")
        else:
            with dest.open("xb") as f:
                f.write(raw)
    return check(path)


def replay(root):
    outcomes = {}
    for local, original in (("panel-result", "media"), ("extra-result", "followup")):
        left = json.loads((root / (local + ".json")).read_bytes())
        right = json.loads((root / "hx" / (original + ".json")).read_bytes())
        fields = sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
        if fields:
            raise ValueError(fields)
        outcomes[original] = dict(matched=sorted(left), manifest=left["manifest"],
                                  records=left["inputs"], bytes=left["bytes"])
    return outcomes


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--replay", action="store_true")
    args = ap.parse_args()
    root = Path(os.environ["AV_CACHE"])
    files = (check if args.check or args.replay else stage)(root / "hx")
    out = dict(revision=PIN, files=files)
    if args.replay:
        out["reproduction"] = replay(root)
    print(json.dumps(out, indent=2))

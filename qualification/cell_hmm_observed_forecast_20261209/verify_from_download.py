"""Verify the retained original packets, all committed members, and the six population endpoints."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile


def extract(archive, target):
    with tarfile.open(archive) as members:
        for item in members:
            if not item.isfile() or not item.name or Path(item.name).is_absolute() or ".." in Path(item.name).parts:
                raise ValueError("unexpected archive member")
            out=target/item.name
            out.parent.mkdir(parents=True,exist_ok=True)
            with out.open("xb") as stream:
                stream.write(members.extractfile(item).read())


def agree(a,b):
    if type(a) is not type(b):return False
    if isinstance(a,float):return math.isclose(a,b,rel_tol=5e-13,abs_tol=5e-13)
    if isinstance(a,dict):return a.keys()==b.keys() and all(agree(a[k],b[k]) for k in a)
    if isinstance(a,list):return len(a)==len(b) and all(agree(x,y) for x,y in zip(a,b))
    return a==b


def main():
    root=Path(__file__).resolve().parent
    roster=json.loads((root/"PUBLICATION_MANIFEST.json").read_bytes())
    for name,v in roster["files"].items():
        b=(root/name).read_bytes()
        if hashlib.sha256(b).hexdigest()!=v["sha256"] or len(b)!=v["bytes"]:
            raise ValueError("invalid publication file "+name)
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        for bundle in ("source-and-protocol.tar.gz","original-data.tar.gz","recovered-members.tar.gz"):
            extract(root/bundle,d)
        extract(d/"source-payload.tar.gz",d/"source")
        env=dict(os.environ,PYTHONPATH=str(d/"source"),PYTHONDONTWRITEBYTECODE="1")
        commands=[("primary",[sys.executable,str(d/"verify_committed_science.py"),str(d)]),
                  ("secondary",[sys.executable,str(d/"rog_population_readback.py"),str(d/"readback"/"verified-members")])]
        for name,command in commands:
            done=subprocess.run(command,capture_output=True,cwd=d,env=env,check=True,timeout=90)
            actual=json.loads(done.stdout);expected=json.loads((root/("VERIFIED_SCIENCE.json" if name=="primary" else "POPULATION.json")).read_bytes())
            if not agree(actual,expected):
                raise ValueError("different JSON for "+name+"; inspect interpreter/libm precision and recorded artifact")
            print(name,"verified")
    return 0


if __name__=="__main__":
    raise SystemExit(main())

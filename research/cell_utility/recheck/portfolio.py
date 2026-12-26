"""Extend the two original tests with upstream portfolio and an independent endpoint check."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from .hcsn051 import HERE,inventory
from .verify import require

REV = "afd15ec5ee5519ae1fc864301c030e931c9d7f42"


def run(repo,lock):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        files = {}
        for name,raw in inventory(repo,REV,"point|trace|portfolio"):
            files[name] = sha256(raw).hexdigest()
            p = root/name
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(raw)
        require(len(files)==181,"input tree")
        out = root/"probe"
        out.mkdir()
        manifest = (HERE/"hcsn.toml").read_bytes()+b"""
[[test]]
name = "portfolio"
path = "../codex-rs/hepta-neuron/tests/hcsn_pen_portfolio.rs"
[[test]]
name = "endpoint"
path = "reference.rs"
"""
        reference = (HERE/"portfolio_reference.rs").read_bytes()
        (out/"reference.rs").write_bytes(reference)
        (out/"Cargo.toml").write_bytes(manifest)
        (out/"Cargo.lock").write_bytes(lock)
        cmd = ["cargo","test","--offline","--locked","--release","--tests","-j2","--","--test-threads=1"]
        log = subprocess.check_output(cmd,cwd=out).decode()
        names = re.findall(r"^test (\w+) \.\.\. ok$",log,re.M)
        require(len(names)==len(set(names))==10 and "every_budget_and_every_state" in names,"missing test")
        return dict(commit=REV,inputs=sha256(json.dumps(files,sort_keys=True).encode()).hexdigest(),
                    compiler=subprocess.check_output(["rustc","--version"]).decode().strip(),
                    cases=names,files=len(files),lock=sha256(lock).hexdigest(),reference=sha256(reference).hexdigest(),
                    manifest=sha256(manifest).hexdigest(),profiles=972,states=97200)


if __name__=="__main__":
    lock = Path(sys.argv[2]) if len(sys.argv)==3 else HERE.parent/"native"/"Cargo.lock"
    print(json.dumps(run(Path(sys.argv[1]),lock.read_bytes()),indent=2,sort_keys=True))

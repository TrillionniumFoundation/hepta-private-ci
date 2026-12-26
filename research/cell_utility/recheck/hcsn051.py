"""Rebuild a pair of new Rust test targets from a fixed tree and no untracked inputs."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from .verify import require

REV = "cade3c749fc74e166b74b0f5a5afa80e51c7f455"
HERE = Path(__file__).parent
PARTS = ["codex-rs/"+k for k in ("Cargo.toml","hepta-neuron","hepta-types","hepta-infer-core")]


def inventory(repo,rev=REV,targets="trace|point"):
    git = ["git","--no-lazy-fetch","-C",str(repo)]
    files = subprocess.check_output([*git,"ls-tree","-rz",rev,"--",*PARTS])
    for row in files.split(b"\0")[:-1]:
        obj,path = row.decode().split("\t",1)
        mode,kind,oid = obj.split()
        if ((path.endswith(".rs") and "/src/" in path) or path.endswith("Cargo.toml") or
                re.fullmatch(rf"codex-rs/hepta-neuron/(?:fixtures/hcsn-pen-phase.*bin|tests/hcsn_pen_(?:{targets})\.rs)",path)):
            require(kind=="blob" and mode in {"100644","100755"} and ".." not in Path(path).parts,"ordinary file")
            yield path,subprocess.check_output([*git,"cat-file","blob",oid])


def build(repo,lock):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        files = {}
        for name,raw in inventory(repo):
            files[name] = sha256(raw).hexdigest()
            p = root/name
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(raw)
        require(len(files)==178,"snapshot")
        folder = root/"probe"
        folder.mkdir()
        manifest = (HERE/"hcsn.toml").read_bytes()
        (folder/"Cargo.toml").write_bytes(manifest)
        (folder/"Cargo.lock").write_bytes(lock)
        cmd = ["cargo","test","--offline","--locked","--release","--tests","-j2","--","--test-threads=1"]
        out = subprocess.check_output(cmd,cwd=folder).decode()
        cases = re.findall(r"^test (\w+) \.\.\. ok$",out,re.M)
        require(len(set(cases))==len(cases)==6 and out.count("3 passed; 0 failed; 0 ignored")==2,"case totals")
        return dict(commit=REV,files=len(files),inputs=sha256(json.dumps(files,sort_keys=True).encode()).hexdigest(),
                    manifest=sha256(manifest).hexdigest(),lock=sha256(lock).hexdigest(),passed=cases,
                    compiler=subprocess.check_output(["rustc","--version"]).decode().strip())


if __name__=="__main__":
    lock = Path(sys.argv[2]) if len(sys.argv)==3 else HERE.parent/"native"/"Cargo.lock"
    print(json.dumps(build(Path(sys.argv[1]),lock.read_bytes()),sort_keys=True,indent=2))

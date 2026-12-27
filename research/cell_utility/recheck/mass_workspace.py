"""Materialize unmodified crates from fixed git objects in an isolated Cargo workspace."""
from hashlib import sha1,sha256
from pathlib import Path
import subprocess as sp
import sys

REF = "fa24ba17912cf340026b16662e2a3682af198858"
PACKAGES = ("hepta-neuron","hepta-types","hepta-infer-core")
WORK = """[workspace]
members = ["hepta-neuron","hepta-infer-core","hepta-types"]
resolver = "2"

[workspace.package]
version = "0.0.0"
edition = "2024"
license = "Apache-2.0"

[workspace.dependencies]
pretty_assertions = "1.4.1"
serde = { version = "1", features = ["rc"] }
serde_json = "1"
sha2 = "0.10"

[workspace.lints]
rust = {}
"""


def stage(repo,storage,where):
    root = Path(where)
    root.mkdir()
    files = sp.check_output(["git","--no-lazy-fetch","-C",repo,"ls-tree","-rz",REF,
                             *("codex-rs/"+p+"/" for p in PACKAGES),"codex-rs/Cargo.lock"])
    for row in files.split(b"\0")[:-1]:
        head,name = row.split(b"\t")
        mode,kind,key = head.split()
        path = Path(name.decode())
        if (kind!=b"blob" or mode not in (b"100644",b"100755") or path.parts[0]!="codex-rs"
                or ".." in path.parts):
            raise ValueError("unexpected path")
        b = sp.check_output(["git","--no-lazy-fetch","-C",storage,"cat-file","blob",key])
        if sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()!=key.decode():
            raise ValueError("bad object")
        dest = root/path.relative_to("codex-rs")
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open("xb") as out:
            out.write(b)
    (root/"Cargo.toml").write_text(WORK)
    print(REF,sha256(files).hexdigest(),len(files.split(b"\0"))-1)


if __name__=="__main__":
    stage(*sys.argv[1:])

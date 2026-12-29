"""Run the unchanged Native24 tests in an isolated offline crate using pinned source files."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile

FILES = {
    "digest.rs":"76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1",
    "hcsn_native24_cyclic.rs":"aaadbfaaf9449de6b092007ce07a004548ba77df07bd73b9574d8b24203bfa05",
    "hcsn_native24_cyclic_tests.rs":"10e90ec985faf55aaa191479d90fb8c3d643d49af53a0b563244a40cc75c3d1f",
}


def check(src):
    with tempfile.TemporaryDirectory(prefix="hepta-native24-") as temp:
        root = Path(temp)
        sub = root/"types"
        sub.mkdir()
        for k,v in FILES.items():
            data = src[k].encode()
            if sha256(data).hexdigest()!=v:
                raise ValueError(k)
            ((sub if k=="digest.rs" else root)/k).write_bytes(data)
        (root/"lib.rs").write_text("pub mod hcsn_native24_cyclic;\n")
        (root/"Cargo.toml").write_text("""
[package]
name = "hepta-native24-isolated-test"
version = "0.0.0"
edition = "2024"
[lib]
path = "lib.rs"
[dependencies]
codex-hepta-types = { path = "types" }
[dev-dependencies]
pretty_assertions = "=1.4.1"
""")
        (sub/"Cargo.toml").write_text("""
[package]
name = "codex-hepta-types"
version = "0.0.0"
edition = "2024"
[lib]
path = "digest.rs"
[dependencies]
sha2 = "=0.10.9"
""")
        env = dict(os.environ,CARGO_NET_OFFLINE="true",CARGO_TARGET_DIR=str(root/"target"))
        result = subprocess.run(["cargo","test","--lib","--offline","-j","2"],cwd=root,env=env,
                                capture_output=True,text=True,timeout=300)
        print(result.stdout,flush=True)
        if result.returncode:
            raise RuntimeError(result.stderr[-1200:])
        if "3 passed; 0 failed" not in result.stdout:
            raise AssertionError('test count')
        print(json.dumps(dict(source=FILES,lock=sha256((root/"Cargo.lock").read_bytes()).hexdigest(),
                              rustc=subprocess.check_output(["rustc","--version"],text=True).strip())))


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    a = p.parse_args()
    check({k:(a.source/k).read_text() for k in FILES})

"""Build a text-only input for the isolated three-crate Rust replay. No network operations."""
from base64 import b64encode
from hashlib import sha1,sha256
import json
import lzma
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PIN = '90d2443e22798182cc4f27e0ea1963d6d574ded172d7da9ae0d732ba0ff163e6'


def bundle(root):
    inventory = (HERE/"rust_inputs.json").read_bytes()
    if sha256(inventory).hexdigest()!=PIN:
        raise ValueError("inventory")
    files = {}
    for path,key,size in json.loads(inventory)["sources"]:
        raw = (root/path).read_bytes()
        if len(raw)!=size or sha1(b"blob %d\0"%len(raw)+raw).hexdigest()!=key:
            raise ValueError(path)
        if path!="rust-toolchain.toml":
            files[path]=raw.decode("utf-8")
    original = files["Cargo.toml"]
    dependencies = [s for s in original.splitlines() if s.partition(" = ")[0] in
                    ("sha2","serde","serde_json","pretty_assertions")]
    if len(dependencies)!=4:
        raise ValueError("workspace")
    lints = original[original.index("[workspace.lints]"):original.index("[workspace.metadata.")]
    files["Cargo.toml"] = """[workspace]
members = ["hepta-types","hepta-infer-core","hepta-neuron"]
resolver = "2"
[workspace.package]
version = "0.0.0"
edition = "2024"
license = "Apache-2.0"
[workspace.dependencies]
"""+"\n".join(dependencies)+"\n"+lints
    return files


def build(root,target,example=None,packet=None):
    files = bundle(root)
    if example is not None:
        if example.name!="rust_transfer.rs" or packet is None:
            raise ValueError("example")
        files["hepta-neuron/examples/rust_transfer.rs"]=example.read_text()
        files["evidence.dat"]=b64encode(packet.read_bytes()).decode()
    body = json.dumps(files,separators=(",",":"),sort_keys=True).encode()
    archive = b64encode(lzma.compress(body,preset=5)).decode()
    digest = sha256(body).hexdigest()
    program = (HERE/"rust_device.py").read_text()
    script = (program+"\nmain('"+archive+"','"+digest+"')\n").encode("ascii")
    if len(script)>=1048576:
        raise ValueError("input capacity")
    with target.open("xb") as f:
        f.write(script)
    print(len(script),digest,sha256(script).hexdigest())


if __name__=="__main__":
    build(*map(Path,sys.argv[1:]))

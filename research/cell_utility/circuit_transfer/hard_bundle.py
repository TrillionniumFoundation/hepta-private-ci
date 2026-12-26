"""Use the same isolated Rust example build path for a different research-only entry point."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from rust_bundle import build, HERE

PACKET="1bc88ef2ad672c227404b14d5c919b184c90023157d5b06fd25a7eaafbc6ec4c"


if __name__=="__main__":
    root,packet,dest=map(Path,sys.argv[1:])
    if sha256(packet.read_bytes()).hexdigest()!=PACKET:
        raise ValueError("request packet")
    with TemporaryDirectory() as d:
        path=Path(d)/"rust_transfer.rs"
        path.write_bytes((HERE/"hard_compiler.rs").read_bytes())
        build(root,dest,path,packet)

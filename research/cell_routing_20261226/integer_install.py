"""Extend a disposable pinned example with the deterministically rounded withdrawal calculation."""
from hashlib import sha256
from pathlib import Path
import sys

from neuron_workspace import HERE,require,verify


def setup(rs):
    require(verify(rs)==(27,"34ab09926ec9727da0d5f93da3ede6e151abe9168c48497d140c34ef4515330d"),
            "workspace")
    source = (HERE/"mentor_probe.rs").read_bytes()
    keep = (HERE/"memory.rs").read_bytes()
    require(sha256(source).hexdigest()=="b508e184019379a550abb197f3c80d0afe86a187510a173cb68a2a0d5c48c50b"
            and sha256(keep).hexdigest()=="804e177a3d88f9a931a56f7fa96fc8e72d4429bb8aff8a73d05a96fe32fc763d",
            "source")
    base = rs/"hepta-neuron/examples/qreplay"
    require(base.resolve().is_relative_to(rs.resolve()),"disposable copy")
    base.mkdir(parents=True,exist_ok=False)
    (base/"memory").mkdir()
    entry = source.decode().replace("fn main() -> ResultOf<()> {",'''mod memory;
fn main() -> ResultOf<()> {
    if std::env::args().nth(1).as_deref() == Some("stream") {
        return memory::integer::run();
    }
    if std::env::args().nth(1).as_deref() == Some("memory") {
        return memory::run();
    }''')
    (base/"main.rs").write_text(entry)
    (base/"memory.rs").write_bytes(keep+b"\npub(crate) mod integer;\n")
    (base/"memory/integer.rs").write_bytes((HERE/"integer.rs").read_bytes())


if __name__=="__main__":
    setup(Path(sys.argv[1]))

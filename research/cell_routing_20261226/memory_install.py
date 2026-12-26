"""Add a second example only to the disposable, pinned three-crate workspace."""
from hashlib import sha256
from pathlib import Path
import sys

from neuron_workspace import HERE,require,verify


def setup(rs):
    require(verify(rs)==(27,"34ab09926ec9727da0d5f93da3ede6e151abe9168c48497d140c34ef4515330d"),
            "isolated lock")
    source = (HERE/"mentor_probe.rs").read_bytes()
    require(sha256(source).hexdigest()=="b508e184019379a550abb197f3c80d0afe86a187510a173cb68a2a0d5c48c50b",
            "example source")
    location = rs/"hepta-neuron/examples/order_probe"
    require(location.resolve().is_relative_to(rs.resolve()),"path")
    location.mkdir(parents=True,exist_ok=False)
    marker = "fn main() -> ResultOf<()> {"
    require(source.decode().count(marker)==1,"entry")
    main = source.decode().replace(marker,'''mod memory;
fn main() -> ResultOf<()> {
    if std::env::args().nth(1).as_deref() == Some("memory") {
        return memory::run();
    }''')
    (location/"main.rs").write_text(main)
    (location/"memory.rs").write_bytes((HERE/"memory.rs").read_bytes())


if __name__=="__main__":
    setup(Path(sys.argv[1]))

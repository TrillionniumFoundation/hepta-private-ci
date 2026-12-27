"""Build the research controller outside the main Cargo workspace, with cached dependencies."""
from pathlib import Path
import json
import subprocess
import sys

here=Path(__file__).resolve().parent


def build(out):
    out=out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    conf=out/'Cargo.toml'
    conf.write_text(f"""[workspace]
[package]
name = "ndu-controller"
version = "0.1.0"
edition = "2024"
[dependencies]
sha2 = "=0.10.9"
[[bin]]
name = "ndu-controller"
path = {json.dumps(str(here/"main.rs"))}
""")
    subprocess.run(['cargo','build','--release','--offline','--manifest-path',str(conf),
                    '--target-dir',str(out/'target')],check=True)
    return out/'target/release/ndu-controller'


if __name__=='__main__':
    print(build(Path(sys.argv[1])))

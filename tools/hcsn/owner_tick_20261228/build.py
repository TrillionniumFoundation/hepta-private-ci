"""Compile the example against the three pinned original crates, offline."""
from hashlib import sha256
from pathlib import Path
import tempfile

if __package__:
    from ..rust_consume_20261228.crates import cargo,materialize


def build(out,roots,pins,provided,files):
    materialize(out,roots,pins,provided)
    folder=out/'hepta-neuron/examples'
    folder.mkdir()
    for filename,content in files.items():
        (folder/filename).write_text(content)
    args=['--release','--offline','-p','codex-hepta-neuron','--example','host','-j','2']
    tests=cargo(out,'test',*args)
    if '1 passed; 0 failed' not in tests:
        raise AssertionError(tests[-300:])
    cargo(out,'build',*args)
    print('compiled',sha256((out/'Cargo.lock').read_bytes()).hexdigest(),flush=True)
    return out/'target/release/examples/host'

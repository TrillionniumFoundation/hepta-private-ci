"""Run the authority-free Rust definitions on captured Q24 streams."""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import tempfile
import zlib
if __package__:
    from ..rust_consume_20261228.crates import materialize,cargo


def consume(out,pins,roots,provided,source,rows):
    materialize(out,roots,pins,provided)
    examples=out/'hepta-types/examples'
    examples.mkdir()
    (examples/'role.rs').write_text(source)
    cargo(out,'build','--release','--offline','-j','2','-p','codex-hepta-types','--example','role')
    exe=out/'target/release/examples/role'
    for row in rows:
        target=out/'input.bin'
        target.write_bytes(zlib.decompress(base64.b64decode(row['payload'],validate=True)))
        p=subprocess.run([str(exe),str(target),row['sha256']],text=True,capture_output=True,timeout=30)
        if p.returncode:
            raise RuntimeError(p.stderr[-800:])
        print(json.dumps(dict(size=row['size'],lines=p.stdout.splitlines())),flush=True)


if __package__ and __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('codex_rs',type=Path)
    p.add_argument('research',type=Path)
    args=p.parse_args()
    pins=json.loads((args.research/'hcsn_rust_consume_20261228/tree.json').read_bytes())
    rows=list(map(json.loads,(args.research/'hcsn_role_contract_20261228/inputs.jsonl').read_text().splitlines()))
    with tempfile.TemporaryDirectory() as tmp:
        consume(Path(tmp),pins,[args.codex_rs],{},Path(__file__).with_name('role.rs').read_text(),rows)

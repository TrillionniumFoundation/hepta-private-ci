"""Reproduce the Q24 evidence from a fresh complete forward pass, not cached logits."""
import argparse
import base64
import json
from pathlib import Path
import tempfile
import zlib
import numpy as np
from ..device_readout_20261228.emit import SIZES,dig
from ..device_readout_20261228.package import pins
from ..rust_consume_20261228.crates import materialize,cargo
from ..rust_consume_20261228.exercise import exercise


def extract(root,record):
    info=exercise(root/'target/release/examples/shared',root/record['size'],record)
    if not info['passed']:
        raise ValueError(info)
    rows=np.fromfile(root/record['size']/'results.i64',dtype='<i8').reshape(16,-1)
    payload=rows[:,-28:].copy()
    return dict(size=info['size'],weight=info['weight_sha256'],inputs=info['inputs'],
                output=info['output'],logit_sha256=dig(payload),
                raw=base64.b64encode(zlib.compress(payload.tobytes(),9)).decode())


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('codex_rs','models','drive','research'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    tree=json.loads((a.research/'hcsn_rust_consume_20261228/tree.json').read_bytes())
    parent=Path(__file__).resolve().parent.parent/'rust_consume_20261228'
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)
        materialize(out,[a.codex_rs],tree,{})
        examples=out/'hepta-neuron/examples'
        examples.mkdir()
        (examples/'shared.rs').write_bytes((parent/'main.rs').read_bytes())
        (examples/'model.rs').write_bytes((parent/'model.rs').read_bytes())
        cargo(out,'build','--release','--offline','-p','codex-hepta-neuron','--example','shared','-j','2')
        for size in SIZES:
            r=pins(a.models,a.drive,a.research/'hcsn_brier_guard_20261228/reserve/panel.json',size)
            print(json.dumps(extract(out,r),separators=(',',':')))

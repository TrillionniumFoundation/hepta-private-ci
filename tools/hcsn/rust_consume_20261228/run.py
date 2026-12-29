"""Build against the three original crates, then read the delivered factors. No GPU."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import tempfile
from .crates import materialize,smoke,cargo
from .exercise import exercise
from ..device_readout_20261228.package import pins


def main():
    parser=argparse.ArgumentParser()
    for arg in ['codex_rs','models','drive']:
        parser.add_argument(arg,type=Path)
    parser.add_argument('sizes',nargs='+',choices=('0.1B','0.5B','1B'))
    parser.add_argument('--tests',action='store_true')
    args=parser.parse_args()
    base=Path(__file__).resolve().parent
    research=base.parents[2]/'research'
    tree=json.loads((research/'hcsn_rust_consume_20261228/tree.json').read_bytes())
    panel=research/'hcsn_brier_guard_20261228/reserve/panel.json'
    with tempfile.TemporaryDirectory(prefix='hcsn-native-') as tmp:
        root=Path(tmp)
        materialize(root,[args.codex_rs],tree,{})
        if args.tests:
            smoke(root)
        folder=root/'hepta-neuron/examples'
        folder.mkdir()
        (folder/'shared.rs').write_bytes((base/'main.rs').read_bytes())
        (folder/'model.rs').write_bytes((base/'model.rs').read_bytes())
        cargo(root,'build','--release','--offline','-p','codex-hepta-neuron','--example','shared','-j','2')
        print('compiled',sha256((root/'Cargo.lock').read_bytes()).hexdigest(),flush=True)
        for size in args.sizes:
            record=pins(args.models,args.drive,panel,size)
            result=exercise(root/'target/release/examples/shared',root/size,record)
            print(json.dumps(result,allow_nan=False),flush=True)


if __name__=='__main__':
    main()

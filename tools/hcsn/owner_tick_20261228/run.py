"""Run this from the repository root with pinned source and the reconstructed weights."""
from pathlib import Path
import argparse
import json
import tempfile
from hashlib import sha256
from .build import build
from .trial import trial
from ..device_readout_20261228.package import pins

IDENTITY={
    'neuron_runtime.rs':'d97993fc823d4167a4d2f1b9e89187a0b8b33915008c857d98f3d66639ef4342',
    'neuron_runtime_tests.rs':'621a4079501ddb32216854e0055191e1b5c0e1c08dd6ef0bba2fa15be731f25f',
    'model.rs':'ddd9516fab87176e6e6d0999279870043476b8f11fcb2ddc51dd32f84e4b3178',
}
BASE=Path(__file__).resolve().parent
RESEARCH=BASE.parents[2]/'research'


def sources(codex_rs):
    files={p.name:p.read_text() for p in BASE.glob('*.rs')}
    for name,expected in IDENTITY.items():
        path=(BASE.parent/'rust_consume_20261228' if name=='model.rs' else
              codex_rs/'hepta-agentd/src')/name
        raw=path.read_bytes()
        if sha256(raw).hexdigest()!=expected:
            raise ValueError(name)
        files[name]=raw.decode()
    return files


def main():
    parser=argparse.ArgumentParser()
    for arg in ['codex_rs','models','drive']:
        parser.add_argument(arg,type=Path)
    parser.add_argument('sizes',nargs='+',choices=['0.1B','0.5B','1B'])
    parser.add_argument('--transfer',action='store_true')
    args=parser.parse_args()
    tree=json.loads((RESEARCH/'hcsn_rust_consume_20261228/tree.json').read_bytes())
    panel=RESEARCH/'hcsn_brier_guard_20261228/reserve/panel.json'
    ref=RESEARCH/'hcsn_role_contract_20261228/logits.jsonl'
    refs={r['size']:r for r in map(json.loads,ref.read_text().splitlines())}
    files=sources(args.codex_rs)
    if args.transfer:
        from .successor import customize,run_panel
        files=customize(files)
    with tempfile.TemporaryDirectory(prefix='hcsn-owner-') as tmp:
        root=Path(tmp)
        binary=build(root,[args.codex_rs],tree,{},files)
        for size in args.sizes:
            record=pins(args.models,args.drive,panel,size)
            if args.transfer:
                if size!='0.1B':
                    raise ValueError('only 0.1B was prespecified for admission')
                tasks=json.loads((RESEARCH/'hcsn_owner_tick_20261228/panel.json').read_bytes())
                run_panel(binary,root/size,record,tasks)
            else:
                result=trial(binary,root/size,record,refs[size],size=='0.1B')
                print(json.dumps(result,allow_nan=False))


if __name__=='__main__':
    main()

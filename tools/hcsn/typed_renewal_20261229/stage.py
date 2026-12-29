"""Stage an isolated three-crate build. Verify every pinned source first."""
from pathlib import Path
import json,hashlib,sys

def put(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:
        f.write(b)

def stage(src,out,overlay,base=False):
    spec=json.loads((overlay/'SOURCES.json').read_bytes())
    assert len(spec['files'])==237
    sources={}
    for k,h in spec['files'].items():
        p=src/k
        if p.resolve()!=p or not p.is_relative_to(src/'codex-rs'):
            raise ValueError('path')
        b=p.read_bytes()
        if hashlib.sha1(f'blob {len(b)}'.encode()+bytes(1)+b).hexdigest()!=h:
            raise ValueError(k)
        sources[k[9:]]=b
    if not base:
        for name in ['hcsn_event.rs','hcsn_weights.rs','cell_hcsn_event_journal_tests.rs']:
            k='hepta-neuron/src/'+name
            if k in sources:
                raise ValueError(k)
            sources[k]=(overlay/name).read_bytes()
        lib='hepta-neuron/src/lib.rs'
        sources[lib]+=b'\nmod hcsn_event;\npub use hcsn_event::HcsnEventConfigV1;\npub use hcsn_event::HcsnEventCheckpointV1;\n'
        tag='hepta-neuron/src/cell_temporal_journal_tests.rs'
        sources[tag]+=b'\n#[path = "cell_hcsn_event_journal_tests.rs"]\nmod event;\n'
    out.mkdir()
    for k,v in sources.items():
        put(out/k,v)
    for name in ('Cargo.lock','Cargo.toml'):
        put(out/name,(overlay/name).read_bytes())

if __name__=='__main__':
    stage(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),Path(__file__).resolve().parent,'--base' in sys.argv)

"""Compile the state projection against the already pinned, offline three-crate build."""
from pathlib import Path
from hashlib import sha256
import sys,json,subprocess as sp
HERE=Path(__file__).resolve().parent
def digest(b):return sha256(b).hexdigest()
def build(d,tgt):
    pins=(HERE/'rust_input_pins.json').read_bytes()
    if digest(pins)!='4213d046bac19d8542b61d4bab26703b7b99553b9aacd22ef8bcbcff1e4ce9df':
        raise ValueError('source manifest')
    if tgt.exists() or not all(digest((d/k).read_bytes())==v for k,v in json.loads(pins).items()):
        raise ValueError('destination or pinned inputs')
    deps=d/'target/debug/deps'
    src=HERE/'process_native.rs'
    args=['rustc','--edition=2024','-O','-L','dependency='+str(deps)]
    for name in ('codex_hepta_neuron','codex_hepta_types'):
        lib,=deps.glob('lib'+name+'-*.rlib')
        args+=['--extern',name+'='+str(lib)]
    sp.run([*args,str(src),'-o',str(tgt)],check=True)
    return dict(sources=len(json.loads(pins)),src=digest(src.read_bytes()),elf=digest(tgt.read_bytes()),
                version=sp.check_output(['rustc','-V'],text=True).strip())
if __name__=='__main__':print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))

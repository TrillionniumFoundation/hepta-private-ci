"""Recompute fixture and patch identity. Verify both directions without running Rust."""
import units
import candidate
import port
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import json
import sys
import subprocess

def run(roots):
    if not __debug__:raise ValueError('assertions required')
    runs={}
    for name,case in [('units',units.experiment),('linked',units.linked)]:
        cells=case(roots)
        sig=sha256(json.dumps(cells,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        log=(units.HERE/(name+'.log')).read_text()
        assert sig in log and '16 passed; 0 failed;' in log
        runs[name]=sig
    src=candidate.patch(candidate.load(roots))
    key=port.A+'prompt_runtime_registry.rs'
    env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1',GIT_ALLOW_PROTOCOL='file')
    delta=units.change(roots)
    with TemporaryDirectory() as directory:
        dst=Path(directory)
        p=dst/key
        p.parent.mkdir(parents=True)
        p.write_text(src[key])
        def apply(*args):
            subprocess.run(['git','apply',*args,'-'],cwd=directory,env=env,check=True,input=delta)
        apply('--check')
        apply()
        new=p.read_text()
        part=new[new.index('fn verify_item('):new.index('fn current_ms(')]
        assert part in units.linked(roots)['src/registered.rs']
        assert 'verify_token_price(selected,binding)?;' in part
        apply('--reverse')
        assert p.read_bytes()==src[key].encode()
    print(json.dumps(dict(sources=runs,guard_patch=sha256(delta).hexdigest(),round_trip=True),sort_keys=True))
if __name__=='__main__':
    run(dict(zip(port.REVISIONS,map(Path,sys.argv[1:4]))))

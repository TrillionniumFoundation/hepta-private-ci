"""Build a new workspace from the three pinned Rust crates and the fixed patch."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

HERE=Path(__file__).resolve().parent
PATCH='8d638dd526b8633b540be6f0662738cea0c0c57158e9386c560c75239fd0fca3'

def read(root,name,digest):
    path=root/name
    if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise ValueError('unexpected path')
    data=path.read_bytes()
    if sha256(data).hexdigest()!=digest:
        raise ValueError('source mismatch '+name)
    return data

def stage(base,target):
    if base.resolve()==target.resolve() or target.exists():
        raise ValueError('choose a new destination')
    pins=json.loads((HERE/'pure_pins.json').read_bytes())
    data={k:read(base,k,v) for k,v in pins['base'].items()}
    patch=read(HERE,'hepta_pure.patch',PATCH)
    for k,v in pins['overlay'].items():
        if k.endswith('.py'):
            data[k]=read(HERE,k,v)
    target.mkdir(mode=0o700)
    for k,b in data.items():
        path=target/k
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:
            f.write(b)
    for args in (['--check'],[]):
        subprocess.run(['git','apply','--whitespace=nowarn',*args,'-'],cwd=target,
                       input=patch,check=True)
    final={**pins['base'],**pins['overlay']}
    for k,v in final.items():
        read(target,k,v)
    print('staged',len(final),'source and test files')

if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('usage: python3 pure_stage.py BASE NEW_DIRECTORY')
    stage(Path(sys.argv[1]),Path(sys.argv[2]))

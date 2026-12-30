"""Verify the local source closure, or export its exact contents as a deterministic ZIP."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZipInfo
import sys,json,os

BASE=Path(__file__).resolve().parents[1]
HIA=('tools/hcsn/foundation_20261227/hia/q24_lerp.hepta',
     'tools/hcsn/foundation_20261227/hia/q24_lerp.core.json',
     'research/hcsn_foundation_20261227/hia/q24_lerp.so.base64')


def inputs():
    pin=BASE/'seed/LOCK.json'
    raw=pin.read_bytes()
    listing=json.loads(raw)
    if listing['schema']!='hepta.seed.1':raise ValueError('lock schema')
    root=os.environ.get('HEPTA_REPO_ROOT')
    repo=Path(root) if root else next(p for p in BASE.parents if (p/HIA[0]).is_file())
    files={'engine/seed/LOCK.json':raw}
    for name,digest in listing['sha256'].items():
        p=Path(name)
        if name in HIA:
            src=repo/p
        elif p.parts[0]=='engine' and '..' not in p.parts and str(p)==name:
            src=BASE.joinpath(*p.parts[1:])
        else:raise ValueError('file path')
        if src.is_symlink() or name in files:raise ValueError('noncanonical file')
        data=src.read_bytes()
        if sha256(data).hexdigest()!=digest:raise ValueError('identity mismatch for '+name)
        files[name]=data
    if not set(HIA)<=set(files):raise ValueError('missing HIA')
    return sha256(raw).hexdigest(),files


def export(dest):
    identity,files=inputs()
    with ZipFile(dest,'x') as z:
        for name,body in sorted(files.items()):
            f=ZipInfo(name,date_time=(1980,1,1,0,0,0))
            f.create_system=3
            f.external_attr=0o100644<<16
            z.writestr(f,body)
    return dict(lock=identity,entries=len(files),sha256=sha256(Path(dest).read_bytes()).hexdigest())


if __name__=='__main__':
    if len(sys.argv)==1:print(inputs()[0])
    elif len(sys.argv)==2:print(json.dumps(export(sys.argv[1]),sort_keys=True))
    else:raise SystemExit('bundle.py [new.zip]')

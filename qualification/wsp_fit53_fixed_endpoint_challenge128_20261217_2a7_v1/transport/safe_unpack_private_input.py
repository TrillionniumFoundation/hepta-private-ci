"""Prepared transport only; not invoked by this local scientific protocol.

The configured Kaggle guard supplies HEPTA_PRIVATE_INPUT_ROOT. This helper
cannot authorize a science launch or change the fixed local protocol/profile.
"""
from pathlib import Path,PurePosixPath
import hashlib,json,os,re,tarfile
def unpack(name,destination,expected_sha256,expected_bytes):
    if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,119}',name) is None:raise ValueError('guard-compatible filename')
    source_root=Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT']).resolve(strict=True)
    source=(source_root/name).resolve(strict=True)
    if source.parent!=source_root or not source.is_file():raise ValueError('fixed guarded root')
    if source.stat().st_size!=expected_bytes or not 0<expected_bytes<=64*1024**2:raise ValueError('compressed extent')
    raw=source.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:raise ValueError('complete private archive identity')
    dest=Path(destination).resolve()
    if dest.exists():raise ValueError('create-only destination')
    with tarfile.open(source,'r:xz') as archive:
        members=archive.getmembers();names=[]
        if len(members)>128 or sum(m.size for m in members)>8*1024**2:raise ValueError('expanded file/byte bound')
        for m in members:
            path=PurePosixPath(m.name)
            if (not m.isfile() or path.is_absolute() or '..' in path.parts or '.' in path.parts
                or str(path)!=m.name or not path.parts):raise ValueError('regular canonical relative files only')
            names.append(m.name)
        if len(set(names))!=len(names) or 'INPUT_MANIFEST.json' not in names:raise ValueError('unique complete manifest')
        manifest=json.loads(archive.extractfile('INPUT_MANIFEST.json').read())
        expected={x['path']:x for x in manifest['files']}
        if set(names)!=set(expected)|{'INPUT_MANIFEST.json'}:raise ValueError('archive exactly matches frozen input closure')
        bodies={}
        for m in members:
            b=archive.extractfile(m).read()
            if len(b)!=m.size:raise ValueError('complete archive member')
            if m.name in expected:
                row=expected[m.name]
                if len(b)!=row['bytes'] or hashlib.sha256(b).hexdigest()!=row['sha256']:raise ValueError('input member identity')
            bodies[m.name]=b
        dest.mkdir(parents=True,exist_ok=False)
        for name,b in bodies.items():
            path=dest/name
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as f:f.write(b)
            os.chmod(path,0o600)
    return {'files':len(bodies),'bytes':sum(map(len,bodies.values())),'scientific_launches':0}

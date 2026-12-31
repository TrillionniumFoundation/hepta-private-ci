"""Byte verification only. No scientific imports, subprocesses, or output writes."""
from pathlib import Path, PurePosixPath
import hashlib, json, stat
root=Path(__file__).resolve().parent
manifest=json.loads((root/'PUBLICATION_MANIFEST_V1.json').read_bytes())
seen=set()
for row in manifest['files']:
    name=PurePosixPath(row['path'])
    if name.is_absolute() or '..' in name.parts or row['path'] in seen:
        raise RuntimeError('unsafe or duplicate member')
    seen.add(row['path'])
    path=root/name
    if not stat.S_ISREG(path.lstat().st_mode) or path.is_symlink():
        raise RuntimeError('regular file required')
    raw=path.read_bytes()
    if len(raw)!=row['bytes'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:
        raise RuntimeError('member identity mismatch: '+row['path'])
actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
if actual != seen | {'PUBLICATION_MANIFEST_V1.json'}:
    raise RuntimeError('file closure mismatch')
print(json.dumps({'verified_files':len(seen),'candidate_imports':0,'reference_imports':0,'scientific_runs':0}))

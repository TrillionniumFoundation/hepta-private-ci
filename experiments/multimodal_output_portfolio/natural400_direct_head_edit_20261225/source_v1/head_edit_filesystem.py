"""Read-only member checks and create-only manifests; no numerical imports."""
import hashlib
import json
from pathlib import Path
from checked_io import write_bytes

def file_sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as stream:
        while block:=stream.read(1<<20):h.update(block)
    return h.hexdigest()

def encode(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def write(path,raw):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    write_bytes(path,raw)

def manifest(root):
    result={}
    for path in sorted(Path(root).rglob("*")):
        if path.is_symlink():raise ValueError("Symlink in original output")
        if path.is_file():
            result[path.relative_to(root).as_posix()]={"bytes":path.stat().st_size,
                                                     "sha256":file_sha(path)}
    return result

def checked_manifest(root,expected=None):
    root=Path(root)
    raw=(root/"FILE_MANIFEST.json").read_bytes()
    if expected is not None and hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("Full original manifest differs")
    obj=json.loads(raw)
    if obj.get("finalization_errors",obj.get("errors")):
        raise ValueError("Manifest records finalization errors")
    expected_files=set(obj["files"])|{"FILE_MANIFEST.json"}
    if {x.relative_to(root).as_posix() for x in root.rglob("*") if x.is_file()}!=expected_files:
        raise ValueError("Complete original member set differs")
    for name,item in obj["files"].items():
        rel=Path(name);p=root/rel
        if (rel.is_absolute() or ".." in rel.parts or rel.as_posix()!=name or p.is_symlink()
                or not p.resolve(strict=True).is_relative_to(root.resolve(strict=True))
                or p.stat().st_size!=item["bytes"] or file_sha(p)!=item["sha256"]):
            raise ValueError("Original member identity differs: "+name)
    return obj

#!/usr/bin/env python3
"""Verify and reconstruct four unchanged original evidence archives."""
from pathlib import Path
import hashlib,json,os,stat
root=Path(__file__).resolve().parent
spec=json.loads((root/"TRANSPORT_PARTS.json").read_bytes())
def safe(name):
    if not isinstance(name,str) or Path(name).name!=name or name in (".",".."):
        raise ValueError("single archive/part basename required")
    return root/name
for archive in spec["archives"]:
    target=safe(archive["filename"])
    if target.exists(): raise FileExistsError("refuse to overwrite "+str(target))
    partial=safe(archive["filename"]+".unverified-partial")
    total=0;whole=hashlib.sha256()
    with partial.open("xb") as out:
        for part in archive["parts"]:
            source=safe(part["name"]);before=source.stat()
            if source.is_symlink() or not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:
                raise ValueError("regular single-link part required")
            if part["offset"]!=total: raise ValueError("noncontiguous original part")
            raw=source.read_bytes();after=source.stat()
            fields=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
            if fields(before)!=fields(after) or len(raw)!=part["bytes"] or hashlib.sha256(raw).hexdigest()!=part["sha256"]:
                raise ValueError("part identity differs")
            out.write(raw);whole.update(raw);total+=len(raw)
        out.flush();os.fsync(out.fileno())
    if total!=archive["bytes"] or whole.hexdigest()!=archive["sha256"]:
        raise ValueError("whole archive identity differs; unverified original kept")
    os.link(partial,target);partial.unlink()
    print(json.dumps({"filename":target.name,"bytes":total,"sha256":whole.hexdigest()}),flush=True)

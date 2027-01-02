#!/usr/bin/env python3
"""Read-only custody of produced files; never changes a failing run to success."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

root=Path(sys.argv[1]).resolve(strict=True)
rows=[]
errors=[]
total=0
try:
    for base,dirs,names in os.walk(root,followlinks=False):
        for name in dirs:
            if Path(base,name).is_symlink():
                raise RuntimeError("symlink directory in retained output")
        for name in sorted(names):
            p=Path(base,name)
            s=p.lstat()
            if not stat.S_ISREG(s.st_mode):
                raise RuntimeError("nonregular retained file")
            if s.st_size>64*(1<<20):
                raise RuntimeError("retained file cap")
            h=hashlib.sha256()
            with p.open("rb") as f:
                a=os.fstat(f.fileno())
                for b in iter(lambda:f.read(1<<20),b""):
                    h.update(b)
                z=os.fstat(f.fileno())
            if (a.st_ino,a.st_size,a.st_mtime_ns)!=(z.st_ino,z.st_size,z.st_mtime_ns):
                raise RuntimeError("changed retained file")
            total+=s.st_size
            rows.append({"path":str(p.relative_to(root)),"bytes":s.st_size,"sha256":h.hexdigest()})
            if len(rows)>512 or total>512*(1<<20):
                raise RuntimeError("retained roster/total cap")
except BaseException as exc:
    errors.append(repr(exc))
result={"schema":"hepta.direct-ssh-observer.delivery.v1","files":rows,
        "bytes":total,"inventory_complete":not errors,"errors":errors,
        "compiled_target_directory_retained":False,
        "target_scope":"source identities, selected binary hashes, logs and results; not multi-GiB compilation cache"}
raw=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
with (root/"DELIVERY_MANIFEST.json").open("xb") as f:
    f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps({"inventory_complete":not errors,"files":len(rows),"bytes":total}))
raise SystemExit(1 if errors else 0)

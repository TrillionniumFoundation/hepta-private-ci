"""Paired metadata probes in two private directories on the same volume."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile

from cache_tasks import require
from version_counts import observe

NAMES = ("statx","readlink","openat","newfstatat","fdatasync","fsync")


def one(binary,source,native,root):
    os.environ["TMPDIR"] = os.environ["HEPTA_TEST_SOCKET_TMPDIR"] = str(root)
    tempfile.tempdir = None
    require(Path(tempfile.gettempdir())==root,"root")
    record,data = observe(binary,source,native,["-c","-e","trace="+",".join(NAMES)])
    counts = {}
    for line in data.decode(errors="replace").splitlines():
        cols = line.split()
        if len(cols)>=5 and cols[-1] in NAMES:
            counts[cols[-1]] = int(cols[3])
    require(all(counts.get(k,0)>0 for k in NAMES if k!="newfstatat"),"calls")
    return dict(record,calls=counts,length=len(os.fsencode(root)),depth=len(root.parts))


def compare(binary,source,native,a,b):
    require(a.stat().st_dev==b.stat().st_dev and len(a.parts)>len(b.parts),"device")
    for p in (a,b):
        require(p==p.resolve() and p.stat().st_uid==os.geteuid() and p.stat().st_mode&0o077==0,"private")
    os.environ["LC_ALL"] = "C"
    rows = [one(binary,source,native,x) for x in (a,b,b,a)]
    require(len({r["transcript"] for r in rows})==len({r["receipt"] for r in rows})==1,"replay")
    return dict(binary=sha256(binary.read_bytes()).hexdigest(),series=rows)


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(compare(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))

"""Pinned own-directory bootstrap for python -I -S -B; no scientific evaluation here."""
import hashlib
import json
import os
import runpy
import stat
import sys
from pathlib import Path

def read(path,limit):
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    primary = None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > limit:
            raise ValueError("bootstrap bounded regular source")
        pieces = []
        size = 0
        while True:
            chunk = os.read(fd,min(65536,limit+1-size))
            if not chunk:
                break
            size += len(chunk)
            if size > limit:
                raise ValueError("bootstrap source byte bound")
            pieces.append(chunk)
        return b"".join(pieces)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("bootstrap close failure: "+repr(error))

def prepare():
    if not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode:
        raise RuntimeError("required invocation is python -I -S -B BOOTSTRAP.py")
    root = Path(__file__).resolve().parent
    freeze = json.loads(read(root/"SOURCE_FREEZE.json",128<<10))
    if freeze.get("schema") != "ndu.dynamic.simplex.upper.source-freeze.v1":
        raise ValueError("bootstrap freeze schema")
    required = {"BOOTSTRAP.py","fixed_spec.py","exact_work.py","saved_inputs.py",
                "sparse_moments.py","bernstein_bounds.py","independent_moments.py",
                "independent_checker.py","qualification_io.py","qualify_saved_upper.py"}
    records = freeze.get("members")
    if type(records) is not list or not len(required) <= len(records) <= 24:
        raise ValueError("bootstrap source count")
    names = [r.get("name") for r in records]
    if len(set(names)) != len(names) or not required <= set(names):
        raise ValueError("bootstrap complete own runtime source")
    for row in records:
        name = row["name"]
        if type(name) is not str or "/" in name or "\\" in name or name in (".",".."):
            raise ValueError("bootstrap source path")
        raw = read(root/name,256<<10)
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("bootstrap source mismatch: "+name)
    sys.path.insert(0,str(root))
    return root

if __name__ == "__main__":
    try:
        source_root = prepare()
    except BaseException as error:
        print(json.dumps({"schema":"ndu.dynamic.simplex.upper.bootstrap.v1",
                          "status":"BOOTSTRAP_REJECTED","error_type":type(error).__name__,
                          "error":str(error)[:4096],"new_science_started":False},sort_keys=True))
        raise SystemExit(1)
    runpy.run_path(str(source_root/"qualify_saved_upper.py"),run_name="__main__")

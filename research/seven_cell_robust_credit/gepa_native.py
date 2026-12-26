"""Pinned official GEPA and two independent integer HIA decisions."""
import hashlib
import importlib
import os
from pathlib import Path
import subprocess
import sys

from quarter_bare import mapped
from sense_prepare import HERE,check,digest

LOCK = "30f4ba4638e4fbaf38ee4ee37bb509196372427e674628f5753ba974c8591235"
ORIGIN = "a1c0d0339aaac1b547448c3b7f0aa7eab63ecc47"
TREE = "9aef46960a38558753211cb2471b9712109e2f74"
PLAN = "e7e713c7b50a728cb161ef3bf4f6e45d53d448ed14154a5b254d25abd7fa3dea"
BAD = (1<<64)-1


def verify_gepa(root):
    root = root.resolve(strict=True)
    git = ["git","-C",str(root),"--no-lazy-fetch"]
    tree = subprocess.check_output(git+["rev-parse",ORIGIN+":src/gepa"]).decode().strip()
    check(tree==TREE and digest(HERE/"GEPA_PLAN.md")==PLAN,"pinned upstream")
    lines = subprocess.check_output(git+["ls-tree","-r",TREE]).decode().splitlines()
    base = root/"src"/"gepa"
    expected = {}
    for line in lines:
        record,name = line.split("\t")
        if not name.endswith(".py"):
            continue
        path = base/name
        check(not path.is_symlink() and path.resolve()==path,"source")
        data = path.read_bytes()
        oid = hashlib.sha1(b"blob %d\0"%len(data)+data).hexdigest()
        check(oid==record.split()[2],"origin mismatch")
        expected[name] = oid
    check(set(expected)=={p.relative_to(base).as_posix() for p in base.rglob("*.py")},"module set")
    check(not list(base.rglob("*.pyc")),"source only")
    sys.path.insert(0,str(root/"src"))
    mod = importlib.import_module("gepa")
    check(Path(mod.__file__).resolve()==base/"__init__.py","GEPA package")
    return mod,len(expected)


class Machine:
    def __init__(self,root):
        self.owned = []
        try:
            ops = mapped(root,LOCK,"gepa",self.owned)
            self.key = ops["gepa_parent_key"]
            self.choose = ops["gepa_choose"]
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.owned:
            os.close(self.owned.pop())

    def rank(self,s,n,g):
        code = self.key(s,n,128+g)
        check(code!=BAD and divmod(code,1<<21)==(s*n+(g+128)*10000,s),"merit")
        return code

    def accept(self,x,y,n,h,k):
        out = self.choose(x,y,n,h,k)
        check(out==int(y-x>=n*100 and h>=k),"external B")
        return out

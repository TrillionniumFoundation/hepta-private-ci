"""Build a checked read-cost update and test its scalar contract."""
import ctypes as ct
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys

from share_core import BAD, COMPILER, HERE, W, digest, encode, require, save

LIMIT = 64*(W+7)


def reference(w,b,s):
    if 1 <= w <= W and b in (32,63,64) and w*b <= s <= LIMIT:
        return -(-(w*b*W)//s)
    return BAD


def load(out):
    lib = out/"share_action.so"
    meta = json.loads((out/"receipt.json").read_bytes())
    require(meta["input"] == digest(HERE/"share_action.hepta") and not lib.is_symlink()
            and meta["library"] == digest(lib), "kernel")
    fn = ct.CDLL(str(lib.resolve())).share_action
    fn.restype = ct.c_uint64
    fn.argtypes = [ct.c_uint64]*3
    return fn


def build(compiler,out):
    require(subprocess.check_output(["git","rev-parse","HEAD"], cwd=compiler,
            text=True).strip() == COMPILER, "pinned revision")
    out.mkdir()
    src = HERE/"share_action.hepta"
    obj,lib = out/"share_action.o",out/"share_action.so"
    receipt = json.loads(subprocess.check_output([sys.executable,"-B","-m","hepta","build",
             "--backend","native","--kind","object",src,"-o",obj], cwd=compiler,
             env={**os.environ,"PYTHONPATH":str(compiler)}))
    require(receipt["ok"] and receipt["artifact_sha256"] == digest(obj),"object identity")
    subprocess.run(["ld","-shared","-z","noexecstack","-o",lib,obj], check=True)
    meta = dict(compiler=COMPILER,input=digest(src),object=digest(obj),library=digest(lib),
                size=receipt["machine_text_bytes"],machine=receipt["machine_text_sha256"])
    save(out/"receipt.json",encode(meta))
    fn = load(out)
    positive,negative = 0,0
    for z in itertools.product([0,1,2,W//8,W-1,W,W+1,BAD],[0,31,32,33,62,63,64,65,BAD],
                               [0,1,32,63,64,W,32*W,64*W,LIMIT,LIMIT+1,BAD]):
        actual = fn(*z)
        require(actual==reference(*z),"domain")
        positive += int(actual!=BAD)
        negative += int(actual==BAD)
    return dict(kernel=meta,positive=positive,negative=negative)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(build(*[Path(z).resolve() for z in sys.argv[1:]])))

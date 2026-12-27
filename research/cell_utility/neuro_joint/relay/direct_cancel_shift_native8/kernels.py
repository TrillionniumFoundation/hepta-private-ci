"""Separate native builds with a shared seven-word result interface."""
import ctypes as C
from hashlib import sha256
from pathlib import Path
import os,subprocess
from time import perf_counter_ns as now
from .generate import source


HERE = Path(__file__).resolve().parent
MODES = ("direct","gradient")
FLAGS = ["-std=c11","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared","-Wl,--build-id=none"]


def build(folder):
    import hia_residual_probe as compiler
    t = now()
    _,binary,pin = compiler.pinned_source(*(Path(os.environ[k]).resolve()
                                          for k in ("CHAIN","TOOL","CCHIA")))
    stages = dict(pin=now()-t)
    receipts = dict(binding=pin,flags=FLAGS,driver=sha256(Path(compiler.__file__).read_bytes()).hexdigest(),
                    gcc=subprocess.check_output(["gcc","--version"]).decode().splitlines()[0])
    paths = {}
    for mode in MODES:
        key = "hia_"+mode
        dest = folder/key
        dest.mkdir()
        t = now()
        code = source(mode=="gradient")
        stages[key+"_generate"] = now()-t
        t = now()
        paths[key],meta = compiler.build_kernel(code,binary,dest)
        stages[key+"_build"] = now()-t
        receipts[key] = dict(source=sha256(code).hexdigest(),compile=meta)
        key = "c_"+mode
        src = HERE/"request.c"
        dst = folder/(key+".so")
        opt = ["-DGRADIENT"] if mode=="gradient" else []
        t = now()
        subprocess.run(["gcc",*FLAGS,*opt,str(src),"-o",str(dst)],timeout=30,check=True)
        stages[key+"_build"] = now()-t
        paths[key] = dst
        receipts[key] = dict(source=sha256(src.read_bytes()).hexdigest(),define=opt)
    functions = {}
    for name,p in paths.items():
        receipts[name]["binary"] = sha256(Path(p).read_bytes()).hexdigest()
        t = now()
        f = C.CDLL(str(p)).f0
        f.argtypes = [C.c_void_p,C.c_uint64]*3
        f.restype = C.c_uint64
        functions[name] = f
        stages[name+"_load"] = now()-t
    return functions,receipts,stages

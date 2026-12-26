"""Pin the Q30 and sequential binary64 programs in a fresh research directory."""
import json
import os
from pathlib import Path
import subprocess as sp
import sys
from share_core import COMPILER,HERE,digest,encode,require,save


def build(compiler,out):
    require(sp.check_output(["git","rev-parse","HEAD"],cwd=compiler,
                             text=True).strip()==COMPILER, "revision")
    out.mkdir()
    src = HERE/"terminal_q30.hepta"
    obj,lib = out/"terminal.o",out/"terminal.so"
    r = json.loads(sp.check_output([sys.executable,"-B","-m","hepta","build",
        "--backend","native","--kind","object",src,"-o",obj],cwd=compiler,
        env={**os.environ,"PYTHONPATH":str(compiler)}))
    require(r["ok"] and r["artifact_sha256"]==digest(obj), "receipt")
    sp.run(["ld","-shared","-z","noexecstack","-o",lib,obj],check=True)
    csrc,clib = HERE/"terminal_f64.c",out/"terminal_f64.so"
    flags = ["-std=c11","-O2","-fPIC","-shared","-fno-fast-math","-frounding-math",
             "-fexcess-precision=standard","-ffp-contract=off","-Wall","-Wextra","-Werror",
             "-Wl,-z,noexecstack","-Wl,--build-id=none"]
    sp.run(["gcc",*flags,csrc,"-lm","-o",clib],check=True)
    record = dict(compiler=COMPILER,source=digest(src),object=digest(obj),hia=digest(lib),
                  text=r["machine_text_sha256"],bytes=r["machine_text_bytes"],
                  gcc=sp.check_output(["gcc","-dumpfullversion"],text=True).strip(),
                  args=flags,c_source=digest(csrc),c=digest(clib))
    save(out/"build.json",encode(record))
    return record


if __name__=="__main__":
    sys.stdout.buffer.write(encode(build(*[Path(p).resolve() for p in sys.argv[1:]])))

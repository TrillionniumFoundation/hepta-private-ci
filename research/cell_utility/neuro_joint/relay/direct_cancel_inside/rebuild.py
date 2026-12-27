"""Recreate the pinned HIA command-line executable in a fresh local directory."""
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory


TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
EXPECTED = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"


def main():
    tool,out = (Path(v).resolve() for v in sys.argv[1:])
    if out.exists():
        raise FileExistsError(out)
    os.chdir(tool)
    if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=TOOLCHAIN:
        raise ValueError("unexpected checkout")
    if subprocess.check_output(["git","status","--porcelain","--untracked-files=no"]):
        raise ValueError("modified tool sources")
    sys.path.insert(0,str(tool))
    from tools.qualify_hia_selfhost import build_seed,compile_stage,SOURCE
    src = SOURCE.read_bytes()
    header = b"v8 selfhost\n"
    if src.count(header)!=1:
        raise ValueError("seed source")
    with TemporaryDirectory(dir=out.parent) as tmp:
        root = Path(tmp)
        b0,_ = build_seed(root,src)
        b1,_ = compile_stage(root,"B1",b0,src,image_format="seed-shared")
        command = src.replace(header,b"v8 selfhost_exec\n",1)
        e1,_ = compile_stage(root,"releaseE1",b1,command,output_extension=".elf")
        raw = e1.read_bytes()
    if sha256(raw).hexdigest()!=EXPECTED:
        raise ValueError("unexpected E1")
    with out.open("xb") as stream:
        stream.write(raw)
    print(EXPECTED)


if __name__=="__main__":
    main()
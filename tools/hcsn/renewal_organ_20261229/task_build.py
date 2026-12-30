"""Reproducible offline release from a pinned role kit and source files."""
from hashlib import sha256
from pathlib import Path
import argparse
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED

ROOT=Path(__file__).resolve().parent
KIT="78665453829defb9a959235524dd8cccd77cbfe1d54ab11475225af31833af72"
MODULES=("argument_head","argument_field","argument_state","confirm_read","task_frames","task_organ")

def build(kit,out,extras=()):
    if sha256(kit.read_bytes()).hexdigest()!=KIT:
        raise ValueError("role package not identical")
    with ZipFile(kit) as f:
        files={n:f.read(n) for n in f.namelist() if n!="SHA256SUMS"}
    for name in MODULES:
        files[name+".py"]=(ROOT/(name+".py")).read_bytes()
    for name in extras:
        if Path(name).name!=name or name in files or name=="SHA256SUMS":
            raise ValueError("extra artifact name")
        files[name]=(ROOT/name).read_bytes()
    files["SHA256SUMS"]="".join(sha256(files[k]).hexdigest()+"  "+k+"\n" for k in sorted(files)).encode()
    with ZipFile(out,"x") as z:
        for n in sorted(files):
            z.writestr(ZipInfo(n,(2026,12,30,0,0,0)),files[n],compress_type=ZIP_DEFLATED,compresslevel=9)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("role",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("extras",nargs="*")
    a=p.parse_args()
    build(a.role,a.out,a.extras)

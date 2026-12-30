"""Create the fixture-only test setup. Not required to operate the text workbench."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import argparse
from role_build import parts

ROOT=Path(__file__).resolve().parent
def build(src,dest):
    if sha256(src.read_bytes()).hexdigest()!="db21f905b35be5e346c22a486d359fd011ed5d80c71c64efd62754a6de23704c":
        raise ValueError("fixture release")
    with ZipFile(src) as z:
        files={n:z.read(n) for n in z.namelist() if n!="SHA256SUMS"}
    files["task_lab.py"]=(ROOT/"task_lab.py").read_bytes()
    text="""import tempfile
from pathlib import Path
import subprocess
import shutil
import sqlite3
"""+parts("edge_sql.py","require","run_local","android_process")
    files["task_sql.py"]=text.encode()
    files["SHA256SUMS"]="".join(sha256(files[k]).hexdigest()+"  "+k+"\n" for k in sorted(files)).encode()
    with ZipFile(dest,"x") as z:
        for n in sorted(files):
            z.writestr(ZipInfo(n,(2026,12,30,0,0,0)),files[n],compress_type=ZIP_DEFLATED,compresslevel=9)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("src",type=Path)
    p.add_argument("dest",type=Path)
    a=p.parse_args()
    build(a.src,a.dest)

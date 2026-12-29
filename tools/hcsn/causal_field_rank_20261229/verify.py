"""Re-execute CPU experiments and require byte-identical reports and weight files."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def verify(script,output,*args):
    actual = subprocess.check_output([sys.executable,"-B",str(HERE/script),*args],cwd=HERE)
    if actual != (HERE/output).read_bytes():
        raise ValueError("changed numerical report: "+output)
    print("identical",output,flush=True)


if __name__=="__main__":
    for key in ("MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[key] = "1"
    if "--aux-only" not in sys.argv:
        verify("physical.py","PHYSICAL.json")
        verify("tangent.py","TANGENT.json")
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        folder = str(Path(tmp)/"arrays")
        verify("make_aux.py","AUXILIARY.json","--out",folder)
        verify("increment.py","INCREMENT.json","--check","--weights",folder)
        verify("delay.py","DELAY.json","--weights",folder)
        verify("single.py","SINGLE.json",folder)

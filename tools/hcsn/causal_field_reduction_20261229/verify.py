"""Reproduce all weights and deterministic reports in an empty temporary folder."""
import os
import sys
import json
from pathlib import Path
import tempfile
import subprocess

HERE = Path(__file__).resolve().parent


def replay(folder):
    for script,pin,args in (("realization","WEIGHTS",[folder]),("capture","SYNTHETIC",[folder]),
                            ("experiment","REDUCTION",[folder]),("quadratic","QUADRATIC",[folder]),
                            ("counter","COUNTEREXAMPLE",[])):
        output = subprocess.check_output([sys.executable,"-B",str(HERE/(script+".py")),*args],cwd=HERE)
        if output!=(HERE/(pin+".json")).read_bytes():
            raise ArithmeticError("report changed: "+pin)
        print(pin,"identical",flush=True)
    for key in ("build","physical","eval","quadratic"):
        print(key,json.loads((folder/(key+"_times.json")).read_bytes()),flush=True)


if __name__=="__main__":
    for k in ("MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[k]="1"
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        replay(Path(tmp)/"weights")

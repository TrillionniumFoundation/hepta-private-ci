"""Recompute deterministic digital evidence. The release timed three interleaved calls."""
import argparse
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import json

HERE = Path(__file__).resolve().parent


def verify(script,pin,*args):
    received = subprocess.check_output([sys.executable,"-B",str(HERE/script),*args],cwd=HERE)
    if received != (HERE/pin).read_bytes():
        raise ArithmeticError("changed: "+pin)
    print("identical",pin,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats",type=int,default=1,choices=(1,3))
    args = parser.parse_args()
    for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[key]="1"
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        d = Path(temp)/"timing"
        verify("benchmark.py","BENCHMARK.json",str(d),str(args.repeats))
        verify("operator_check.py","OPERATORS.json",str(d/"cached.json"))
        verify("edge.py","EDGE.json")
        print(json.dumps({f.name:json.loads(f.read_bytes()) for f in d.glob("*.json")},sort_keys=True))

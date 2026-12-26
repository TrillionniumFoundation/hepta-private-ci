"""Paired wall-clock comparison of two Rust reset laws, identical synthetic data."""
from pathlib import Path
import sys
import tempfile
from time import perf_counter
import numpy as np

from runtime.memory import result, ROW
from implicit.cell import TABLE


def measure(exe,folder,planned):
    file=folder/"table"
    file.write_bytes(TABLE.astype("<f8").tobytes())
    sample=np.empty(4096,dtype=ROW)
    rng=np.random.default_rng(25217)
    high=rng.integers(2,size=len(sample))==1
    sample["u"]=np.where(high,-.5,0)+rng.uniform(-3e-7,3e-7,len(sample))
    sample["lag"]=rng.integers(34,39,len(sample))
    data=sample.tobytes()
    options=("--fast-memory","--planned-memory") if planned else ("--memory","--fast-memory")
    launch=[[exe,opt,str(file)] for opt in options]
    for cmd in launch:
        result(cmd,data[:128*9],5)
    modes="observer_ms,planned_ms" if planned else "proportional_ms,observer_ms"
    print(f"run,first,rows,high,{modes},ratio")
    for i in range(10):
        elapsed=[0,0]
        for j in (i%2,1-i%2):
            start=perf_counter()
            y=result(launch[j],data,5)
            elapsed[j]=1000*(perf_counter()-start)
            assert np.all(abs(y[:,2]+.5*high)<=5e-7)
        a,b=elapsed
        print(f"{i+1},{i%2},{len(sample)},{high.sum()},{a:.4f},{b:.4f},{a/b:.6f}")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        measure(str(Path(sys.argv[1]).resolve()),Path(folder),"--planned" in sys.argv)

"""Give each cold full-training pair its common CPU and opposite first-arm ordering."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("out",type=Path);p.add_argument("seed",type=int);a=p.parse_args()
    here=Path(__file__).resolve().parent
    order=("fused","physical") if a.seed==41 else ("physical","fused")
    for tag in order:
        out=a.out/f"{tag}-{a.seed}.json"
        subprocess.run([sys.executable,str(here/"fused_train.py"),str(a.data),str(here/"receiver.json"),tag,str(a.seed),str(out)],
                       env={**os.environ,"HCSN_LAUNCH_TIME":str(time.perf_counter())},check=True)
        print(tag,a.seed,flush=True)

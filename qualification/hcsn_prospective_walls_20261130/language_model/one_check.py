"""Run the fixed 72-update single-validation transfer, twice on each PTB seed."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("raw",type=Path);p.add_argument("ptb",type=Path)
    p.add_argument("root",type=Path);p.add_argument("seed",type=int);a=p.parse_args()
    script=Path(__file__).resolve().parent
    for rep in range(2):
        out=a.root/"quality"/f"ptb-{a.seed}-{rep}-BP72.json"
        subprocess.run([sys.executable,str(script/"quality_clock.py"),"ptb",str(a.raw),str(a.ptb),str(script/"receiver.json"),
                        str(a.root/"ptb"/f"written-{a.seed}.json"),"BP72",str(a.seed),str(out)],
            env={**os.environ,"HCSN_PARENT_START":str(time.perf_counter())},check=True)

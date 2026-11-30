import argparse
import os
from pathlib import Path
import subprocess
import sys
import time


def main():
    p=argparse.ArgumentParser();p.add_argument("raw",type=Path);p.add_argument("ptb",type=Path)
    p.add_argument("results",type=Path);p.add_argument("seed",type=int);a=p.parse_args()
    here=Path(__file__).resolve().parent;root=a.results;dest=root/"quality";dest.mkdir(exist_ok=True)
    for dataset in ("shakespeare","ptb"):
        target=root/("ptb" if dataset=="ptb" else "layer_write")/f"written-{a.seed}.json"
        for rep in range(2):
            seq=("written","BP") if (rep+(17,41,73).index(a.seed))%2==0 else ("BP","written")
            for arm in seq:
                out=dest/f"{dataset}-{a.seed}-{rep}-{arm}.json"
                start=time.perf_counter()
                subprocess.run([sys.executable,str(here/"quality_clock.py"),dataset,str(a.raw),str(a.ptb),
                    str(here/"receiver.json"),str(target),arm,str(a.seed),str(out)],
                    env={**os.environ,"HCSN_PARENT_START":str(start)},check=True)
                print(dataset,a.seed,rep,arm,flush=True)

if __name__=="__main__":main()

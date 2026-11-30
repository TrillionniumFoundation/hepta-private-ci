"""One isolated CPU per seed, balanced arm order, fresh process per fit."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

def main():
    p=argparse.ArgumentParser()
    p.add_argument("raw",type=Path);p.add_argument("out",type=Path)
    p.add_argument("seed",type=int); args=p.parse_args()
    here=Path(__file__).resolve().parent
    arms=["hepta","lif","transformer","direct"]
    rank=(17,41,73).index(args.seed)
    for arm in arms[rank:]+arms[:rank]:
        dest=args.out/f"{arm}-{args.seed}.json"
        cmd=[sys.executable,str(here/"lm.py"),str(args.raw),str(here/"receiver.json"),arm,str(args.seed),str(dest)]
        print("starting",arm,args.seed,flush=True)
        subprocess.run(cmd,check=True)
        print("complete",arm,args.seed,flush=True)

if __name__=="__main__": main()

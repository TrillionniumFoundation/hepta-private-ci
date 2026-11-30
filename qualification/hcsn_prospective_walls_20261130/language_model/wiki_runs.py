"""Run five balanced independent CPU lanes, with fresh processes for each registered fit."""
import argparse
from pathlib import Path
import subprocess
import sys

LANES=[
    (("physical",17),("transformer",41),("reference",73)),
    (("reference",17),("lif",41),("hybrid",73)),
    (("lif",17),("hybrid",41),("physical",73)),
    (("hybrid",17),("physical",41),("transformer",73)),
    (("transformer",17),("reference",41),("lif",73)),
]

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("directory",type=Path);p.add_argument("out",type=Path)
    p.add_argument("lane",type=int);a=p.parse_args();here=Path(__file__).resolve().parent
    for arm,seed in LANES[a.lane]:
        path=a.out/f"{arm}-{seed}.json"
        if path.is_file():continue
        subprocess.run([sys.executable,str(here/"wiki_train.py"),str(a.directory),str(here/"receiver.json"),arm,str(seed),str(path)],check=True)

"""Launch one fresh process per fit and retain all endpoints and cold clocks."""
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import time

def main():
    folder=Path(__file__).resolve().parent
    data=Path(sys.argv[1]).resolve()
    arms=("frozen","direct","reducedBP","BP")
    tasks=list(itertools.product(("BasicMotions","ItalyPowerDemand","JapaneseVowels","ArrowHead"),arms,(17,41,73)))
    random.Random(20261130).shuffle(tasks)
    rows=[]
    for dataset,arm,seed in tasks:
        t=time.perf_counter()
        execution=subprocess.run(["node",str(folder/"fit.cjs"),str(data),dataset,arm,str(seed)],
                                 capture_output=True,check=True,env={**os.environ,"NODE_OPTIONS":""})
        cold=time.perf_counter()-t
        row=json.loads(execution.stdout)
        row.update(dataset=dataset,cold_seconds=cold)
        rows.append(row)
    Path(sys.argv[2]).write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":
    main()
